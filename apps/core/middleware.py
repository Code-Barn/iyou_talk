from django.utils.deprecation import MiddlewareMixin


class OIDCSubMiddleware(MiddlewareMixin):
    def process_request(self, request):
        pass
