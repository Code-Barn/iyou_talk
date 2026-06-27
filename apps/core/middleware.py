from django.conf import settings


class GeographicRoutingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(":")[0]
        base = getattr(settings, "TALK_BASE_DOMAIN", "talk.iyou.me")

        if host == base or host.startswith(("127.", "192.168.", "10.")) or host == "localhost":
            request.geographic_scope = None
        elif host.endswith("." + base):
            prefix = host.removesuffix("." + base)
            parts = [p for p in prefix.split(".") if p not in ("www", "api", "admin", "m")]
            request.geographic_scope = ".".join(parts) if parts else None
        else:
            request.geographic_scope = None

        return self.get_response(request)
