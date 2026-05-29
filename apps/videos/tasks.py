import os
import logging
import tempfile
from pathlib import Path
from celery import shared_task
from celery.utils.log import get_task_logger

logger = get_task_logger(__name__)



def process_video_pipeline(job_id: str):
    """
    Orchestrates the full video processing pipeline for a VideoJob.
    """
    from apps.videos.models import VideoJob
    from apps.ai_engine.router import AIRouter

    try:
        job = VideoJob.objects.get(id=job_id)
    except VideoJob.DoesNotExist:
        logger.error(f"VideoJob {job_id} not found — aborting.")
        return

    logger.info(f"[{job_id}] Pipeline started — platform={job.platform}, user={job.user.email}")

    job.set_status(VideoJob.Status.DOWNLOADING)
    video_path, video_title, duration = _download_video(job)
    if not video_path:
        return  # error already recorded in job

    job.video_title = video_title
    job.video_duration_seconds = duration
    job.temp_video_path = video_path
    job.save(update_fields=["video_title", "video_duration_seconds", "temp_video_path", "updated_at"])

    # ── Stage 2: PROCESSING (audio extraction) ──
    job.set_status(VideoJob.Status.PROCESSING)
    audio_path = _extract_audio(job, video_path)
    if not audio_path:
        return

    job.temp_audio_path = audio_path
    job.save(update_fields=["temp_audio_path", "updated_at"])

    # ── Stage 3: TRANSCRIBING ────────────────
    job.set_status(VideoJob.Status.TRANSCRIBING)
    transcript, detected_lang = _transcribe_audio(job, audio_path)
    if transcript is None:
        return

    job.transcript = transcript
    job.transcript_language = detected_lang
    job.save(update_fields=["transcript", "transcript_language", "updated_at"])

    # ── Stage 4: ANALYZING ───────────────────
    job.set_status(VideoJob.Status.ANALYZING)
    router = AIRouter()
    ai_result = router.analyze(
        transcript=transcript,
        language=job.language,
        video_title=video_title,
        platform=job.platform,
    )

    if ai_result is None:
        job.mark_failed("All AI providers failed to process the transcript.")
        return

    # ── Stage 5: COMPLETED ───────────────────
    job.mark_completed(
        ai_response=ai_result["response"],
        provider=ai_result["provider"],
        model=ai_result["model"],
    )

    # Update user stats
    _update_user_stats(job.user)

    # Clean up temp files
    _cleanup_temp_files(video_path, audio_path)

    logger.info(
        f"[{job_id}] Pipeline COMPLETED — provider={ai_result['provider']}, "
        f"model={ai_result['model']}"
    )


# ─────────────────────────────────────────────
# STAGE HELPERS
# ─────────────────────────────────────────────

def _download_video(job):
    """Download video using yt-dlp. Returns (path, title, duration) or (None, None, None)."""
    from django.conf import settings

    output_dir = Path(settings.VIDEO_TEMP_DIR)
    output_template = str(output_dir / f"{job.id}_%(title).50s.%(ext)s")

    ydl_opts = {
    "outtmpl": output_template,
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "max_filesize": settings.MAX_VIDEO_SIZE_MB * 1024 * 1024,
    "postprocessors": [],  # ffmpeg бе
    "prefer_ffmpeg": False,
}

    try:
        import yt_dlp

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(job.url, download=True)
            title = info.get("title", "Untitled")
            duration = info.get("duration", 0)

            # Find the downloaded file
            downloaded = ydl.prepare_filename(info)
            # yt-dlp may change extension after postprocessing
            if not os.path.exists(downloaded):
                # Search for file with job id prefix
                candidates = list(output_dir.glob(f"{job.id}_*"))
                downloaded = str(candidates[0]) if candidates else None

            if not downloaded or not os.path.exists(downloaded):
                job.mark_failed("Downloaded file not found on disk.")
                return None, None, None

            logger.info(f"[{job.id}] Downloaded: {title} ({duration}s) → {downloaded}")
            return downloaded, title, duration

    except Exception as exc:
        logger.error(f"[{job.id}] Download failed: {exc}")
        job.mark_failed(f"Video download failed: {str(exc)[:200]}")
        return None, None, None

def _extract_audio(job, video_path: str):
    import subprocess
    audio_path = str(video_path).rsplit(".", 1)[0] + "_audio.wav"

    try:
        result = subprocess.run(
            [
                "ffmpeg", "-i", video_path,
                "-vn",
                "-acodec", "pcm_s16le",
                "-ar", "16000",
                "-ac", "1",
                "-y",
                audio_path,
            ],
            capture_output=True,
            timeout=300,
        )

        if result.returncode != 0:
            error = result.stderr.decode("utf-8", errors="ignore")[:300]
            logger.error(f"[{job.id}] ffmpeg хато: {error}")
            job.mark_failed(f"Audio extraction failed: {error}")
            return None

        logger.info(f"[{job.id}] Audio extracted → {audio_path}")
        return audio_path

    except FileNotFoundError:
        job.mark_failed("ffmpeg not found.")
        return None
    except Exception as exc:
        logger.error(f"[{job.id}] Audio extraction error: {exc}")
        job.mark_failed(str(exc))
        return None

def _transcribe_audio(job, audio_path: str):
    from django.conf import settings

    try:
        import whisper

        model_name = settings.WHISPER_MODEL
        logger.info(f"[{job.id}] Loading Whisper model: {model_name}")
        model = whisper.load_model(model_name)

        result = model.transcribe(audio_path, verbose=False)
        transcript = result.get("text", "").strip()
        detected_lang = result.get("language", "unknown")

        if not transcript:
            job.mark_failed("Transcription produced empty output.")
            return None, None

        logger.info(
            f"[{job.id}] Transcription complete — "
            f"lang={detected_lang}, chars={len(transcript)}"
        )
        return transcript, detected_lang

    except Exception as exc:
        logger.error(f"[{job.id}] Transcription error: {exc}")
        job.mark_failed(f"Transcription failed: {str(exc)[:200]}")
        return None, None


def _update_user_stats(user):
    try:
        from apps.users.models import Profile
        from django.db.models import F

        Profile.objects.filter(user=user).update(
            total_videos_processed=F("total_videos_processed") + 1,
            total_ai_requests=F("total_ai_requests") + 1,
        )
    except Exception as exc:
        logger.warning(f"Failed to update user stats: {exc}")


def _cleanup_temp_files(*paths):
    for path in paths:
        if path and os.path.exists(path):
            try:
                os.remove(path)
                logger.debug(f"Cleaned up temp file: {path}")
            except Exception as exc:
                logger.warning(f"Failed to remove temp file {path}: {exc}")

@shared_task(name="apps.videos.tasks.cleanup_temp_files")
def cleanup_temp_files():
    from django.conf import settings
    import time

    temp_dir = Path(settings.VIDEO_TEMP_DIR)
    cutoff = time.time() - 3600  # 1 hour
    removed = 0

    for f in temp_dir.iterdir():
        if f.is_file() and f.stat().st_mtime < cutoff:
            try:
                f.unlink()
                removed += 1
            except Exception:
                pass

    logger.info(f"Temp file cleanup: removed {removed} files")
    return {"removed": removed}


def process_document_pipeline(job_id: str):
    """
    Word ҳуҷҷатро коркард мекунад:
    PENDING → PROCESSING → ANALYZING → COMPLETED
    """
    from apps.videos.models import DocumentJob
    from apps.ai_engine.router import AIRouter

    try:
        job = DocumentJob.objects.get(id=job_id)
    except DocumentJob.DoesNotExist:
        logger.error(f"DocumentJob {job_id} not found")
        return

    logger.info(f"[{job_id}] Document pipeline started: {job.file_name}")

    # ── Матн ҷудо кунед ──────────────────────
    job.status = DocumentJob.Status.PROCESSING
    job.save(update_fields=["status"])

    text = _extract_text_from_docx(job)
    if not text:
        return

    job.extracted_text = text
    job.save(update_fields=["extracted_text"])

    # ── AI таҳлил ────────────────────────────
    job.status = DocumentJob.Status.ANALYZING
    job.save(update_fields=["status"])

    router = AIRouter()
    ai_result = router.analyze_document(
        text=text,
        language=job.language,
        file_name=job.file_name,
    )

    if ai_result is None:
        job.mark_failed("AI тафсир дода натавонист.")
        return

    job.mark_completed(
        ai_response=ai_result["response"],
        provider=ai_result["provider"],
        model=ai_result["model"],
    )
    logger.info(f"[{job_id}] Document COMPLETED — provider={ai_result['provider']}")


def _extract_text_from_docx(job):
    """Файл навъи асосида матн ҷудо мекунад."""
    try:
        file_type = job.file_type

        # DOCX
        if file_type == "docx":
            from docx import Document
            doc = Document(job.file.path)
            text = "\n".join([
                para.text for para in doc.paragraphs
                if para.text.strip()
            ])

        # PDF
        elif file_type == "pdf":
            import fitz
            doc = fitz.open(job.file.path)
            text = ""
            for page in doc:
                text += page.get_text()
            doc.close()

        # PPTX (PowerPoint)
        elif file_type == "pptx":
            from pptx import Presentation
            prs = Presentation(job.file.path)
            slides_text = []
            for i, slide in enumerate(prs.slides, 1):
                slide_lines = []
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_lines.append(shape.text.strip())
                if slide_lines:
                    slides_text.append(f"[Слайд {i}]\n" + "\n".join(slide_lines))
            text = "\n\n".join(slides_text)

        # Расм — PIL тавассути маълумот гирем
        elif file_type == "image":
            from PIL import Image
            import os

            img = Image.open(job.file.path)

            # Маълумоти расм
            width, height = img.size
            mode = img.mode
            format_name = img.format or os.path.splitext(job.file_name)[1].upper().replace(".", "")

            # Рангларни таҳлил кунем
            img_rgb = img.convert("RGB")
            img_small = img_rgb.resize((50, 50))
            pixels = list(img_small.getdata())

            # Миёнаи ранг
            r_avg = sum(p[0] for p in pixels) // len(pixels)
            g_avg = sum(p[1] for p in pixels) // len(pixels)
            b_avg = sum(p[2] for p in pixels) // len(pixels)

            # Ранги асосӣ муайян кунем
            if r_avg > g_avg and r_avg > b_avg:
                dominant_color = "қирмизӣ/гарм"
            elif g_avg > r_avg and g_avg > b_avg:
                dominant_color = "сабз/табиӣ"
            elif b_avg > r_avg and b_avg > g_avg:
                dominant_color = "кабуд/салқин"
            else:
                dominant_color = "омехта/хокистарӣ"

            # Равшанӣ
            brightness = (r_avg + g_avg + b_avg) // 3
            if brightness > 200:
                brightness_desc = "хеле равшан"
            elif brightness > 128:
                brightness_desc = "равшан"
            elif brightness > 64:
                brightness_desc = "торик"
            else:
                brightness_desc = "хеле торик"

            # Нисбати андоза
            if width > height * 1.5:
                orientation = "уфуқӣ (landscape)"
            elif height > width * 1.5:
                orientation = "амудӣ (portrait)"
            else:
                orientation = "мурабаъ (square)"

            # Файл номи аз маълумот гирем
            file_base = os.path.splitext(job.file_name)[0]
            file_base_clean = file_base.replace("-", " ").replace("_", " ")

            # Матн сохтем
            text = f"""
        Расм маълумоти техникӣ:
        - Файл номи: {job.file_name}
        - Мавзӯи эҳтимолӣ: {file_base_clean}
        - Андоза: {width} x {height} пиксел
        - Формат: {format_name}
        - Йӯналиш: {orientation}
        - Ранги асосӣ: {dominant_color}
        - Равшанӣ: {brightness_desc}
        - RGB миёна: ({r_avg}, {g_avg}, {b_avg})
        """.strip()
        
        else:
            job.mark_failed("Номаълум навъи файл.")
            return None

        if not text or not text.strip():
            job.mark_failed("Файл холӣ аст ё матн надорад.")
            return None

        logger.info(f"[{job.id}] Text extracted: {len(text)} chars — type={file_type}")
        return text.strip()

    except Exception as exc:
        logger.error(f"[{job.id}] extraction error: {exc}")
        job.mark_failed(f"Файлро хонда натавонист: {str(exc)[:200]}")
        return None