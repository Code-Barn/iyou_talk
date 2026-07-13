from django.test import Client, TestCase, RequestFactory

from apps.core.models import User
from apps.core.utils import derive_xmpp_jid, get_display_identity
from apps.core.views import TogglePersonaMaskView


TEST_SUB = "did:key:z6MkpeachPeachPeachPeach"


class DeriveXmppJidTests(TestCase):
    def test_unmasked_returns_sub_hash_without_anon_prefix(self):
        jid = derive_xmpp_jid(TEST_SUB, masked=False)
        self.assertNotIn("anon_", jid)
        self.assertTrue(jid.endswith("@chat.iyou.me"))
        self.assertEqual(len(jid.split("@")[0]), 16)

    def test_masked_returns_anon_prefix(self):
        jid = derive_xmpp_jid(TEST_SUB, masked=True)
        self.assertTrue(jid.startswith("anon_"))
        self.assertTrue(jid.endswith("@chat.iyou.me"))

    def test_different_subs_produce_different_jids(self):
        jid_a = derive_xmpp_jid("did:key:subA")
        jid_b = derive_xmpp_jid("did:key:subB")
        self.assertNotEqual(jid_a, jid_b)

    def test_masked_vs_unmasked_for_same_sub_differ(self):
        masked = derive_xmpp_jid(TEST_SUB, masked=True)
        unmasked = derive_xmpp_jid(TEST_SUB, masked=False)
        self.assertNotEqual(masked, unmasked)

    def test_local_part_length_constraints(self):
        masked = derive_xmpp_jid(TEST_SUB, masked=True)
        local = masked.split("@")[0]
        # "anon_" + 8 hex chars = 13 chars
        self.assertEqual(len(local), 13)

        unmasked = derive_xmpp_jid(TEST_SUB, masked=False)
        local_u = unmasked.split("@")[0]
        # 16 hex chars
        self.assertEqual(len(local_u), 16)


class GetDisplayIdentityTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(
            username="testuser",
            sub=TEST_SUB,
        )

    def _request(self, persona_active: bool):
        request = self.factory.get("/")
        request.user = self.user
        request.session = {"use_support_persona": persona_active}
        return request

    def test_unmasked_returns_peer_format(self):
        result = get_display_identity(self._request(False))
        self.assertIn("Peer [", result)
        self.assertIn(TEST_SUB[-8:], result)

    def test_masked_returns_anonymous_peer_format(self):
        result = get_display_identity(self._request(True))
        self.assertIn("Anonymous Peer [", result)
        self.assertIn(TEST_SUB[-8:], result)

    def test_falls_back_to_unknown_when_sub_is_none(self):
        self.user.sub = None
        self.user.save()
        result = get_display_identity(self._request(False))
        self.assertIn("unknown", result)


class TogglePersonaMaskViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="masktest",
            sub="did:key:maskToggleUser",
        )
        self.client.force_login(self.user)

    def test_toggle_inverts_false_to_true(self):
        session = self.client.session
        session["use_support_persona"] = False
        session.save()
        self.client.post("/identity/toggle-mask/", HTTP_REFERER="/")
        self.assertTrue(self.client.session["use_support_persona"])

    def test_toggle_inverts_true_to_false(self):
        session = self.client.session
        session["use_support_persona"] = True
        session.save()
        self.client.post("/identity/toggle-mask/", HTTP_REFERER="/")
        self.assertFalse(self.client.session["use_support_persona"])

    def test_toggle_defaults_to_false_when_key_absent(self):
        if "use_support_persona" in self.client.session:
            del self.client.session["use_support_persona"]
            self.client.session.save()
        self.client.post("/identity/toggle-mask/", HTTP_REFERER="/")
        self.assertTrue(self.client.session["use_support_persona"])

    def test_redirects_to_referrer(self):
        response = self.client.post(
            "/identity/toggle-mask/", HTTP_REFERER="/rooms/some-room/"
        )
        self.assertRedirects(
            response, "/rooms/some-room/", fetch_redirect_response=False
        )

    def test_redirects_to_root_when_no_referrer(self):
        response = self.client.post("/identity/toggle-mask/")
        self.assertRedirects(response, "/")

    def test_unauthenticated_user_is_blocked(self):
        self.client.logout()
        response = self.client.post("/identity/toggle-mask/")
        self.assertRedirects(
            response,
            "/oidc/authenticate/?next=/identity/toggle-mask/",
            fetch_redirect_response=False,
        )

    def test_returns_405_on_get_request(self):
        response = self.client.get("/identity/toggle-mask/")
        self.assertEqual(response.status_code, 405)
