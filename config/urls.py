from django.contrib import admin
from django.urls import include, path

from apps.core.views import (
    POISConnectView,
    POISDirectoryView,
    POISIntakeGateView,
    SupportGroupRoomView,
    TalkDashboardView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("oidc/", include("mozilla_django_oidc.urls")),
    path("rooms/<slug:slug>/", SupportGroupRoomView.as_view(), name="room-detail"),
    path("pois/", POISDirectoryView.as_view(), name="pois-directory"),
    path("pois/gate/<int:pk>/", POISIntakeGateView.as_view(), name="pois-gate"),
    path("pois/connect/<int:pk>/", POISConnectView.as_view(), name="pois-connect"),
    path("", TalkDashboardView.as_view(), name="dashboard"),
]
