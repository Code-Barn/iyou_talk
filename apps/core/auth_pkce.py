from __future__ import annotations

import logging
import time

from django.utils.deprecation import MiddlewareMixin

from mozilla_django_oidc.views import (
    OIDCAuthenticationCallbackView,
    OIDCAuthenticationRequestView,
)

logger = logging.getLogger(__name__)

SESSION_KEY_CODE_VERIFIER = "pkce_code_verifier"
PKCE_TTL = 300

PKCEOIDCAuthenticationRequestView = OIDCAuthenticationRequestView
PKCEOIDCAuthenticationCallbackView = OIDCAuthenticationCallbackView


class PKCEVerifierCleanupMiddleware(MiddlewareMixin):
    def process_request(self, request):
        oidc_states = request.session.get("oidc_states")
        if not oidc_states or not isinstance(oidc_states, dict):
            return
        now = time.time()
        expired = [
            state for state, data in oidc_states.items()
            if isinstance(data, dict) and now - data.get("added_on", 0) > PKCE_TTL
        ]
        for state in expired:
            del oidc_states[state]
