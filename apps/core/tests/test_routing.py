from django.test import RequestFactory, TestCase, override_settings

from apps.core.middleware import GeographicRoutingMiddleware
from apps.core.models import SupportGroup
from apps.core.views import TalkDashboardView


@override_settings(ALLOWED_HOSTS=["*"])
class GeographicRoutingMiddlewareTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.get_response = lambda req: None
        self.middleware = GeographicRoutingMiddleware(self.get_response)

    def _process(self, host: str):
        request = self.factory.get("/", HTTP_HOST=host)
        self.middleware(request)
        return request

    def test_global_scope_for_talk_dot_iyou_me(self):
        request = self._process("talk.iyou.me")
        self.assertIsNone(request.geographic_scope)

    def test_global_scope_for_localhost_ip(self):
        request = self._process("127.0.0.1")
        self.assertIsNone(request.geographic_scope)

    def test_global_scope_for_localhost_ip_with_port(self):
        request = self._process("127.0.0.1:8008")
        self.assertIsNone(request.geographic_scope)

    def test_global_scope_for_localhost_name(self):
        request = self._process("localhost:8008")
        self.assertIsNone(request.geographic_scope)

    def test_global_scope_for_private_192_168(self):
        request = self._process("192.168.1.100")
        self.assertIsNone(request.geographic_scope)

    def test_extracts_scope_from_subdomain(self):
        request = self._process("dkc.il.us.talk.iyou.me")
        self.assertEqual(request.geographic_scope, "dkc.il.us")

    def test_strips_www_prefix_from_subdomain(self):
        request = self._process("www.talk.iyou.me")
        self.assertIsNone(request.geographic_scope)

    def test_strips_api_prefix_from_subdomain(self):
        request = self._process("api.talk.iyou.me")
        self.assertIsNone(request.geographic_scope)

    def test_strips_admin_prefix_from_subdomain(self):
        request = self._process("admin.talk.iyou.me")
        self.assertIsNone(request.geographic_scope)

    def test_single_level_scope(self):
        request = self._process("chicago.il.us.talk.iyou.me")
        self.assertEqual(request.geographic_scope, "chicago.il.us")

    def test_unrecognized_host_returns_none(self):
        request = self._process("evil.com")
        self.assertIsNone(request.geographic_scope)

    @override_settings(TALK_BASE_DOMAIN="custom.iyou.me")
    def test_respects_custom_talk_base_domain(self):
        request = self._process("nyc.custom.iyou.me")
        self.assertEqual(request.geographic_scope, "nyc")


class TalkDashboardViewScopeFilteringTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        SupportGroup.objects.create(
            name="Denver COGS",
            slug="denver-cogs",
            classification=SupportGroup.Classification.COGS,
            geographic_scope="dkc.il.us",
            topic_tag="denver-support",
        )
        SupportGroup.objects.create(
            name="Chicago COGS",
            slug="chicago-cogs",
            classification=SupportGroup.Classification.COGS,
            geographic_scope="cook.il.us",
            topic_tag="chicago-support",
        )
        SupportGroup.objects.create(
            name="Global Mental Health",
            slug="global-mh",
            classification=SupportGroup.Classification.POGS,
            topic_tag="mental-health",
        )
        SupportGroup.objects.create(
            name="Global Tech Support",
            slug="global-tech",
            classification=SupportGroup.Classification.POGS,
            topic_tag="tech-support",
        )

    def _context_for_scope(self, scope):
        request = self.factory.get("/")
        request.geographic_scope = scope
        view = TalkDashboardView()
        view.setup(request)
        return view.get_context_data()

    def test_local_cogs_filtered_by_matching_scope(self):
        ctx = self._context_for_scope("dkc.il.us")
        local_slugs = [g.slug for g in ctx["local_groups"]]
        self.assertIn("denver-cogs", local_slugs)
        self.assertNotIn("chicago-cogs", local_slugs)

    def test_different_scope_shows_different_cogs(self):
        ctx = self._context_for_scope("cook.il.us")
        local_slugs = [g.slug for g in ctx["local_groups"]]
        self.assertIn("chicago-cogs", local_slugs)
        self.assertNotIn("denver-cogs", local_slugs)

    def test_no_local_cogs_when_scope_is_none(self):
        ctx = self._context_for_scope(None)
        self.assertQuerySetEqual(ctx["local_groups"], SupportGroup.objects.none())

    def test_global_pogs_always_returned(self):
        ctx = self._context_for_scope("dkc.il.us")
        global_slugs = [g.slug for g in ctx["global_groups"]]
        self.assertIn("global-mh", global_slugs)
        self.assertIn("global-tech", global_slugs)

    def test_global_pogs_returned_even_when_no_scope(self):
        ctx = self._context_for_scope(None)
        global_slugs = [g.slug for g in ctx["global_groups"]]
        self.assertIn("global-mh", global_slugs)
        self.assertIn("global-tech", global_slugs)
