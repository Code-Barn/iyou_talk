import hashlib

from django.conf import settings
from django.contrib.auth import login as auth_login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.views.generic import DetailView, ListView, TemplateView, View


def custom_permission_denied(request, exception):
    return render(request, "403.html", status=403)


def custom_page_not_found(request, exception):
    return render(request, "404.html", status=404)


def custom_server_error(request):
    return render(request, "500.html", status=500)

from apps.core.models import ProfessionalProvider, SupportGroup
from apps.core.utils import (
    derive_xmpp_jid,
    generate_jitsi_room_url,
    generate_pois_jitsi_room_url,
    verify_professional_credential,
)


class TalkDashboardView(TemplateView):
    template_name = "core/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        scope = getattr(self.request, "geographic_scope", None)

        if scope:
            ctx["local_groups"] = SupportGroup.objects.filter(
                classification=SupportGroup.Classification.COGS,
                geographic_scope=scope,
            )
        else:
            ctx["local_groups"] = SupportGroup.objects.none()

        ctx["global_groups"] = SupportGroup.objects.filter(
            classification=SupportGroup.Classification.POGS,
        )
        return ctx


class SupportGroupRoomView(DetailView):
    model = SupportGroup
    slug_field = "slug"
    slug_url_kwarg = "slug"
    template_name = "core/room_detail.html"
    context_object_name = "group"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["jitsi_room_url"] = generate_jitsi_room_url(self.object)
        if self.request.user.is_authenticated:
            masked = self.request.session.get("use_support_persona", False)
            ctx["xmpp_jid"] = derive_xmpp_jid(self.request.user.sub, masked=masked)
            ctx["xmpp_password"] = hashlib.sha256(
                f"{self.request.user.sub}:{self.object.slug}".encode()
            ).hexdigest()[:16]
        return ctx


class POISDirectoryView(ListView):
    model = ProfessionalProvider
    template_name = "core/professionalprovider_list.html"
    context_object_name = "providers"

    def get_queryset(self):
        verified = ProfessionalProvider.objects.filter(is_verified_professional=True)
        return [
            p for p in verified
            if verify_professional_credential(p)[0]
        ]


class POISIntakeGateView(LoginRequiredMixin, DetailView):
    model = ProfessionalProvider
    template_name = "core/pois_intake_gate.html"
    context_object_name = "provider"
    pk_url_kwarg = "pk"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        is_valid, status_msg = verify_professional_credential(self.object)
        ctx["credential_valid"] = is_valid
        ctx["credential_status"] = status_msg
        return ctx

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        is_valid, status_msg = verify_professional_credential(self.object)
        if not is_valid:
            context = self.get_context_data(**kwargs)
            context["credential_valid"] = False
            context["credential_status"] = status_msg
            return render(request, self.template_name, context, status=403)
        request.session["pois_gate_passed"] = self.object.pk
        return redirect("pois-connect", pk=self.object.pk)


class POISConnectView(LoginRequiredMixin, DetailView):
    model = ProfessionalProvider
    template_name = "core/pois_connect.html"
    context_object_name = "provider"
    pk_url_kwarg = "pk"

    def dispatch(self, request, *args, **kwargs):
        if request.session.get("pois_gate_passed") != self.get_object().pk:
            return redirect("pois-gate", pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["jitsi_room_url"] = generate_pois_jitsi_room_url(
            self.request.user.sub,
            self.object.pk,
        )
        return ctx


class TogglePersonaMaskView(LoginRequiredMixin, View):
    def post(self, request):
        current = request.session.get("use_support_persona", False)
        request.session["use_support_persona"] = not current
        return HttpResponseRedirect(request.META.get("HTTP_REFERER", "/"))


class MockDevelopmentLoginView(View):
    MOCK_SUB = "did:key:z6MkuTestingPeerLocalNode"
    MOCK_USERNAME = "dev-test-peer"

    def dispatch(self, request, *args, **kwargs):
        if not settings.DEBUG:
            from django.http import Http404
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        return self._login(request)

    def post(self, request):
        return self._login(request)

    def _login(self, request):
        user, _ = self._get_or_create_mock_user()
        auth_login(request, user, backend="apps.core.auth_backends.IYouOIDCBackend")
        return redirect("dashboard")

    def _get_or_create_mock_user(self):
        from apps.core.models import User
        user, created = User.objects.get_or_create(
            sub=self.MOCK_SUB,
            defaults={
                "username": self.MOCK_USERNAME,
            },
        )
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        return user, created
