import hashlib

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.views.generic import DetailView, ListView, TemplateView, View

from apps.core.models import ProfessionalProvider, SupportGroup
from apps.core.utils import (
    derive_xmpp_jid,
    generate_jitsi_room_url,
    generate_pois_jitsi_room_url,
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
    queryset = ProfessionalProvider.objects.filter(is_verified_professional=True)


class POISIntakeGateView(LoginRequiredMixin, DetailView):
    model = ProfessionalProvider
    template_name = "core/pois_intake_gate.html"
    context_object_name = "provider"
    pk_url_kwarg = "pk"

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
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
