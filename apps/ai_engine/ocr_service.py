"""
AI Engine — OCR Service
Расмро бо EasyOCR текст мегардонад.
"""

import base64
import logging
import tempfile
import os
from typing import Optional

logger = logging.getLogger(__name__)


class OCRService:
    _ocr_instance = None

    @classmethod
    def _get_ocr(cls):
        if cls._ocr_instance is None:
            try:
                import easyocr
                logger.info("[OCR] EasyOCR initialize мешавад...")

                # Initialize with English language, CPU only
                cls._ocr_instance = easyocr.Reader(['en'], gpu=False)
                logger.info("[OCR] EasyOCR омода аст.")
            except ImportError:
                logger.error("[OCR] easyocr насб нашудааст! pip install easyocr")
                return None
            except Exception as exc:
                logger.error(f"[OCR] Initialize хато: {exc}")
                return None
        return cls._ocr_instance

    @classmethod
    def extract_text_from_base64(cls, image_b64: str, file_name: str = "") -> Optional[str]:
        ocr = cls._get_ocr()
        if ocr is None:
            return None

        tmp_path = None
        try:
            image_bytes = base64.b64decode(image_b64)
            ext = cls._detect_extension(image_bytes)

            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(image_bytes)
                tmp_path = tmp.name

            logger.info(f"[OCR] Расм таҳлил мешавад: {file_name or 'unnamed'} ({ext})")
            result = ocr.readtext(tmp_path)
            text = cls._parse_ocr_result(result)

            if text.strip():
                logger.info(f"[OCR] Матн ёфта шуд: {len(text)} ҳарф")
            else:
                logger.warning("[OCR] Матне ёфт нашуд")

            return text if text.strip() else None

        except Exception as exc:
            logger.error(f"[OCR] Хато ҳангоми таҳлил: {exc}")
            return None

        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass

    @staticmethod
    def _detect_extension(image_bytes: bytes) -> str:
        if image_bytes[:8] == b'\x89PNG\r\n\x1a\n':
            return ".png"
        elif image_bytes[:3] == b'\xff\xd8\xff':
            return ".jpg"
        elif image_bytes[:4] == b'RIFF':
            return ".webp"
        else:
            return ".jpg"

    @staticmethod
    def _parse_ocr_result(result) -> str:
        """
        Parse EasyOCR result.
        result format: [([[x1, y1], [x2, y2], [x3, y3], [x4, y4]], text, confidence), ...]
        """
        if not result:
            return ""

        lines = []
        for detection in result:
            if not detection or len(detection) < 2:
                continue
            
            text = detection[1]
            confidence = detection[2] if len(detection) > 2 else 0
            
            if confidence >= 0.5 and text.strip():
                lines.append(text.strip())

        return "\n".join(lines)

    @classmethod
    def is_available(cls) -> bool:
        try:
            import easyocr  # noqa
            return True
        except ImportError:
            return False