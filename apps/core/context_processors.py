from django.conf import settings

from apps.core.utils import get_display_identity


def geographic_context(request):
    ctx = {
        "geographic_scope": getattr(request, "geographic_scope", None),
        "debug": settings.DEBUG,
    }
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        ctx["use_support_persona"] = request.session.get("use_support_persona", False)
        ctx["display_identity"] = get_display_identity(request)
    else:
        ctx["use_support_persona"] = False
        ctx["display_identity"] = None
    return ctx
