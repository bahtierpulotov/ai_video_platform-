"""
Authentication App — Tasks
Email sending: OTP verification, welcome emails.
Celery/Redis бе — мустақим фиристода мешавад.
"""

import logging
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


# ─── Email content per language ─────────────

OTP_EMAIL_SUBJECTS = {
    "en": "Your Verification Code",
    "ru": "Ваш код подтверждения",
    "tj": "Рамзи тасдиқии шумо",
    "ar": "رمز التحقق الخاص بك",
    "tr": "Doğrulama Kodunuz",
}

OTP_EMAIL_BODIES = {
    "en": "Your verification code is: {code}\n\nThis code expires in {minutes} minutes.",
    "ru": "Ваш код подтверждения: {code}\n\nКод действителен {minutes} минут.",
    "tj": "Рамзи тасдиқии шумо: {code}\n\nИн рамз {minutes} дақиқа эътибор дорад.",
    "ar": "رمز التحقق الخاص بك هو: {code}\n\nينتهي هذا الرمز خلال {minutes} دقيقة.",
    "tr": "Doğrulama kodunuz: {code}\n\nBu kod {minutes} dakika içinde sona erer.",
}

WELCOME_EMAIL_SUBJECTS = {
    "en": "Welcome to AI Video Platform!",
    "ru": "Добро пожаловать в AI Video Platform!",
    "tj": "Хуш омадед ба AI Video Platform!",
    "ar": "مرحباً بك في AI Video Platform!",
    "tr": "AI Video Platform'a Hoş Geldiniz!",
}

WELCOME_EMAIL_BODIES = {
    "en": (
        "Hi there!\n\n"
        "Welcome to AI Video Platform. You can now submit YouTube, TikTok, "
        "and Instagram video links to get AI-powered explanations in your language.\n\n"
        "The AI Video Platform Team"
    ),
    "ru": (
        "Привет!\n\n"
        "Добро пожаловать в AI Video Platform. Теперь вы можете отправлять ссылки "
        "на видео YouTube, TikTok и Instagram для получения объяснений с помощью ИИ.\n\n"
        "Команда AI Video Platform"
    ),
    "tj": (
        "Салом!\n\n"
        "Хуш омадед ба AI Video Platform. Акнун шумо метавонед пайвандҳои видеои "
        "YouTube, TikTok ва Instagram-ро барои гирифтани тафсири AI ирсол кунед.\n\n"
        "Дастаи AI Video Platform"
    ),
    "ar": (
        "مرحباً!\n\n"
        "مرحباً بك في AI Video Platform. يمكنك الآن إرسال روابط فيديوهات YouTube "
        "وTikTok وInstagram للحصول على شرح مدعوم بالذكاء الاصطناعي بلغتك.\n\n"
        "فريق AI Video Platform"
    ),
    "tr": (
        "Merhaba!\n\n"
        "AI Video Platform'a hoş geldiniz. Artık YouTube, TikTok ve Instagram video "
        "bağlantıları göndererek dilinizde yapay zeka destekli açıklamalar alabilirsiniz.\n\n"
        "AI Video Platform Ekibi"
    ),
}


def send_otp_email_task(user_id, email, otp_code, language, otp_type="email_verify"):
    """
    Email тавассути OTP фиристодан.
    Мустақим — бе Celery/Redis.
    """
    lang = language if language in OTP_EMAIL_SUBJECTS else "en"
    minutes = settings.OTP_EXPIRY_MINUTES

    subject = OTP_EMAIL_SUBJECTS[lang]
    body = OTP_EMAIL_BODIES[lang].format(code=otp_code, minutes=minutes)

    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        logger.info(f"OTP email sent to {email} (type={otp_type})")
    except Exception as exc:
        logger.error(f"Failed to send OTP email to {email}: {exc}")


def send_welcome_email_task(user_id, email, language):
    """
    Хушомадгӯии email фиристодан.
    Мустақим — бе Celery/Redis.
    """
    lang = language if language in WELCOME_EMAIL_SUBJECTS else "en"

    try:
        send_mail(
            subject=WELCOME_EMAIL_SUBJECTS[lang],
            message=WELCOME_EMAIL_BODIES[lang],
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        logger.info(f"Welcome email sent to {email}")
    except Exception as exc:
        logger.error(f"Failed to send welcome email to {email}: {exc}")


def cleanup_expired_otps():
    """
    Муддати гузаштаи OTP-ҳоро тоза мекунад.
    """
    from apps.authentication.models import OTP

    cutoff = timezone.now()
    deleted_count, _ = OTP.objects.filter(expires_at__lt=cutoff).delete()
    logger.info(f"Cleaned up {deleted_count} expired OTPs")
    return {"deleted": deleted_count}