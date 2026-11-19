from __future__ import annotations
from typing import Any
from urllib.parse import urlencode
from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse
from mozilla_django_oidc.views import OIDCLogoutView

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

class PKCEOIDCAuthenticationRequestView(OIDCAuthenticationRequestView):
    def get_extra_params(self, request):
        """Attach ``prompt=none`` only to a one-shot silent SSO attempt.

        Interactive clicks on the Layer 1 ``Authenticate`` link never carry
        ``prompt=none`` because the inflight flag is only latched by
        ``SilentSSOMiddleware``.
        """
        parent_method = getattr(super(), "get_extra_params", None)
        params = dict(parent_method(request) or {}) if parent_method else {}
        if request.session.pop(SESSION_KEY_SSO_SILENT_INFLIGHT, False):
            params["prompt"] = "none"
        return params

class PKCEOIDCAuthenticationCallbackView(OIDCAuthenticationCallbackView):
    def login_success(self):
        if hasattr(self, 'request') and self.request and hasattr(self.request, 'session'):
            self.request.session.pop(SESSION_KEY_SSO_SILENT_ATTEMPTED, None)
            self.request.session.pop(SESSION_KEY_SSO_SILENT_INFLIGHT, None)
        return super().login_success()

    def login_failure(self):
        """Recover cleanly from a silent ``prompt=none`` probe.

        iyou_idp answers ``login_required`` / ``interaction_required`` when no
        master session exists. For a silent attempt this is not an error: latch
        the session, return to the originally requested URL, and show no error
        banner. Interactive failures keep the library's normal behavior.
        """
        request = getattr(self, "request", None)
        if (
            request is not None
            and hasattr(request, "session")
            and request.GET.get("error") in SILENT_SSO_ERRORS
            and (
                request.session.pop(SESSION_KEY_SSO_SILENT_INFLIGHT, False)
                or request.COOKIES.get(SSO_HINT_COOKIE) == "1"
            )
        ):
            request.session[SESSION_KEY_SSO_SILENT_ATTEMPTED] = True
            next_url = request.session.pop(SESSION_KEY_OIDC_LOGIN_NEXT, None)
            return HttpResponseRedirect(
                next_url or getattr(settings, "LOGIN_REDIRECT_URL", "/")
            )
        return super().login_failure()

# Loop-safe silent SSO state (canonical SSOT: docs/ecosystem_shared/auth_pkce.py).
SESSION_KEY_SSO_SILENT_ATTEMPTED = "sso_silent_attempted"
SESSION_KEY_SSO_SILENT_INFLIGHT = "sso_silent_inflight"
SESSION_KEY_OIDC_LOGIN_NEXT = "oidc_login_next"
SSO_HINT_COOKIE = "iyou_sso_hint"
SILENT_SSO_ERRORS = {
    "login_required",
    "interaction_required",
    "consent_required",
    "account_selection_required",
}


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


class PKCEOIDCLogoutView(OIDCLogoutView):
    """Seamless GET and POST logout with federated IdP session termination.

    Flushes the local Django session, then chains to the master IdP's
    ``/auth/logout/?next=...`` so the central OIDC session is destroyed too —
    preventing a "false logout" where another satellite silently restores the
    user from the still-authenticated IdP. The ``iyou_sso_hint`` cookie is
    removed in the same response so silent SSO cannot reverse the logout.
    """

    def get(self, request, *args, **kwargs):
        return self.post(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        logout(request)
        idp_base = getattr(settings, "IDP_BASE_PUBLIC_URL", "https://iyou.me").rstrip("/")
        next_url = getattr(settings, "IDP_LOGOUT_RETURN_URL", "/")
        response = redirect(f"{idp_base}/auth/logout/?{urlencode({'next': next_url})}")
        response.delete_cookie(
            SSO_HINT_COOKIE,
            domain=None if getattr(settings, "DEBUG", False) else ".iyou.me",
        )
        return response


class SilentSSOMiddleware:
    """One-shot, loop-safe ``prompt=none`` probe for anonymous GET requests.

    Must run after ``SessionMiddleware`` and ``AuthenticationMiddleware`` so
    ``request.session`` and ``request.user`` are available. A returning
    visitor whose browser still carries ``iyou_sso_hint=1`` gets exactly one
    silent chance to re-authenticate from the master IdP session. Both the
    in-flight redirect and its eventual outcome are latched in the session,
    so neither successful nor failed probes can recur in this session.

    OIDC endpoints, admin, static assets and health checks are exempt. The
    interactive Layer 1 ``Authenticate`` link remains the user-facing fallback
    and never receives ``prompt=none``.
    """

    EXEMPT_PREFIXES = (
        "/oidc/authenticate/",
        "/oidc/callback/",
        "/oidc/logout/",
        "/auth/logout/",
        "/admin/",
        "/static/",
        "/health",
    )

    def __init__(self, get_response: Any) -> None:
        self.get_response = get_response
        self.enabled = getattr(settings, "SSO_SILENT_ENABLED", True)

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if self.enabled and self._should_probe(request):
            session = request.session
            session[SESSION_KEY_SSO_SILENT_INFLIGHT] = True
            session[SESSION_KEY_OIDC_LOGIN_NEXT] = request.get_full_path()
            session.save()
            return HttpResponseRedirect(reverse("oidc_authentication_init"))
        return self.get_response(request)

    def _should_probe(self, request: HttpRequest) -> bool:
        if getattr(request, "method", None) != "GET":
            return False
        path = str(getattr(request, "path", "") or "")
        if any(path.startswith(prefix) for prefix in self.EXEMPT_PREFIXES):
            return False
        if "error" in getattr(request, "GET", {}):
            return False

        user = getattr(request, "user", None)
        if user is None or getattr(user, "is_authenticated", False):
            return False
        if getattr(request, "COOKIES", {}).get(SSO_HINT_COOKIE) != "1":
            return False

        session = getattr(request, "session", None)
        if session is None:
            return False
        if session.get(SESSION_KEY_SSO_SILENT_ATTEMPTED):
            return False
        if session.get(SESSION_KEY_SSO_SILENT_INFLIGHT):
            return False
        return True
