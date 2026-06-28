from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.core.views import (
    POISConnectView,
    POISDirectoryView,
    POISIntakeGateView,
    SupportGroupRoomView,
    TalkDashboardView,
    TogglePersonaMaskView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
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
