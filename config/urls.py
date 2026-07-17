from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from mozilla_django_oidc.views import OIDCLogoutView

from apps.core.auth_pkce import (
    PKCEOIDCAuthenticationCallbackView,
    PKCEOIDCAuthenticationRequestView,
)
from apps.core.views import (
    POISConnectView,
    POISDirectoryView,
    POISIntakeGateView,
    SupportGroupRoomView,
    TalkDashboardView,
    TogglePersonaMaskView,
    custom_page_not_found,
    custom_permission_denied,
    custom_server_error,
)


handler403 = custom_permission_denied
handler404 = custom_page_not_found
handler500 = custom_server_error

urlpatterns = [
    path("admin/", admin.site.urls),
    path("oidc/authenticate/", PKCEOIDCAuthenticationRequestView.as_view(), name="oidc_authentication_init"),
    path("oidc/callback/", PKCEOIDCAuthenticationCallbackView.as_view(), name="oidc_authentication_callback"),
    path("oidc/logout/", OIDCLogoutView.as_view(), name="oidc_logout"),
    path("oidc/", include("mozilla_django_oidc.urls")),
    path("rooms/<slug:slug>/", SupportGroupRoomView.as_view(), name="room-detail"),
    path("pois/", POISDirectoryView.as_view(), name="pois-directory"),
    path("pois/gate/<int:pk>/", POISIntakeGateView.as_view(), name="pois-gate"),
    path("pois/connect/<int:pk>/", POISConnectView.as_view(), name="pois-connect"),
    path("identity/toggle-mask/", TogglePersonaMaskView.as_view(), name="toggle-mask"),
    path("", TalkDashboardView.as_view(), name="dashboard"),
]

if settings.DEBUG:
    from apps.core.views import MockDevelopmentLoginView
    urlpatterns += [
        path("auth/mock-local-login/", MockDevelopmentLoginView.as_view(), name="mock-login"),
    ]
