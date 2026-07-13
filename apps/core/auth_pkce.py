import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin
from django.views import View

from mozilla_django_oidc.utils import import_from_settings
from mozilla_django_oidc.views import OIDCAuthenticationCallbackView


PKCE_SESSION_KEY = "_pkce_cv"
PKCE_TTL = 300


def _compute_code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


class PKCEOIDCAuthenticationRequestView(View):
    def get(self, request):
        verifier = secrets.token_urlsafe(64)
        challenge = _compute_code_challenge(verifier)
        request.session[PKCE_SESSION_KEY] = {
            "verifier": verifier,
            "ts": time.time(),
        }
        params = {
            "response_type": "code",
            "client_id": import_from_settings("OIDC_RP_CLIENT_ID"),
            "redirect_uri": import_from_settings("OIDC_RP_CALLBACK_URL"),
            "scope": import_from_settings("OIDC_RP_SCOPES", "openid profile email"),
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        auth_url = (
            import_from_settings("OIDC_OP_AUTHORIZATION_ENDPOINT")
            + "?"
            + urlencode(params)
        )
        return HttpResponseRedirect(auth_url)


class PKCEOIDCAuthenticationCallbackView(OIDCAuthenticationCallbackView):
    def get_token(self, payload):
        pkce_data = self.request.session.pop(PKCE_SESSION_KEY, None)
        if pkce_data:
            payload["code_verifier"] = pkce_data["verifier"]
        payload.pop("client_secret", None)
        response = requests.post(
            import_from_settings("OIDC_OP_TOKEN_ENDPOINT"),
            data=payload,
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        return response.json()


class PKCEVerifierCleanupMiddleware(MiddlewareMixin):
    def process_request(self, request):
        pkce_data = request.session.get(PKCE_SESSION_KEY)
        if pkce_data and time.time() - pkce_data.get("ts", 0) > PKCE_TTL:
            del request.session[PKCE_SESSION_KEY]
