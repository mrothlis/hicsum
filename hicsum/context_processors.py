from django.conf import settings

from .access import is_admin


def site_settings(request):
    user = getattr(request, "user", None)
    return {
        "SITE_NAME": settings.SITE_NAME,
        "INSTITUTION_NAME": settings.INSTITUTION_NAME,
        "LMS_NAME": settings.LMS_NAME,
        "SSO_ENABLED": settings.SSO_ENABLED,
        "SSO_PROTOCOL": settings.SSO_PROTOCOL,
        "SSO_BUTTON_LABEL": settings.SSO_BUTTON_LABEL,
        "LOCAL_LOGIN": settings.LOCAL_LOGIN,
        "STUDENT_SELF_VIEW": settings.STUDENT_SELF_VIEW,
        "is_attendance_admin": bool(user and is_admin(user)),
    }
