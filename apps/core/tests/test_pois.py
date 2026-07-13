from datetime import datetime, timedelta, timezone

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.core.models import ProfessionalProvider, User
from apps.core.utils import generate_pois_jitsi_room_url, verify_professional_credential


# ---------------------------------------------------------------------------
# Mock credential helpers
# ---------------------------------------------------------------------------

def _valid_mock_credential(expiry_dt=None):
    """Return a well-formed mock W3C Verifiable Credential payload."""
    if expiry_dt is None:
        expiry_dt = datetime.now(timezone.utc) + timedelta(days=365)
    return {
        "@context": ["https://www.w3.org/2018/credentials/v1"],
        "type": ["VerifiableCredential", "MedicalLicensureCredential"],
        "issuer": "did:web:iyou.idp",
        "issuanceDate": datetime.now(timezone.utc).isoformat(),
        "expirationDate": expiry_dt.isoformat(),
        "credentialSubject": {
            "id": "did:key:z6Mkprovider",
            "licenseNumber": "LIC-12345",
            "jurisdiction": "IL",
            "profession": "Licensed Clinical Social Worker",
        },
        "proof": {
            "type": "Ed25519Signature2020",
            "created": datetime.now(timezone.utc).isoformat(),
            "verificationMethod": "did:web:iyou.idp#key-1",
            "proofPurpose": "assertionMethod",
            "proofValue": "z58DAdFfa9SkqZMVPxAQpic7ndTn21DgAyE2MCWCL",
        },
    }


def _expired_mock_credential():
    """Return a well-formed but expired mock credential."""
    return _valid_mock_credential(
        expiry_dt=datetime.now(timezone.utc) - timedelta(days=1)
    )


def _malformed_json_credential():
    return "not-valid-json{{{{"


def _empty_type_credential():
    payload = _valid_mock_credential()
    payload["type"] = ["VerifiableCredential"]
    return payload


def _missing_proof_credential():
    payload = _valid_mock_credential()
    del payload["proof"]
    return payload


# ---------------------------------------------------------------------------
# Unit tests: verify_professional_credential()
# ---------------------------------------------------------------------------

class VerifyProfessionalCredentialTests(TestCase):
    def _make_provider(self, **overrides):
        user = User.objects.create_user(
            username=f"vc_user_{VerifyProfessionalCredentialTests._counter}",
            sub=f"did:key:vcuser{VerifyProfessionalCredentialTests._counter}",
        )
        VerifyProfessionalCredentialTests._counter += 1
        defaults = {
            "user": user,
            "license_number": "LIC-VC-TEST",
            "jurisdiction": "IL",
            "is_verified_professional": True,
        }
        defaults.update(overrides)
        return ProfessionalProvider.objects.create(**defaults)

    _counter = 0

    def test_valid_unexpired_credential_passes(self):
        provider = self._make_provider(verifiable_credentials=_valid_mock_credential())
        is_valid, msg = verify_professional_credential(provider)
        self.assertTrue(is_valid)
        self.assertTrue(msg.startswith("VALID"))

    def test_empty_credentials_fails(self):
        provider = self._make_provider(verifiable_credentials={})
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("EMPTY_CREDENTIALS", msg)

    def test_malformed_json_string_fails(self):
        provider = self._make_provider(verifiable_credentials=_malformed_json_credential())
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("MALFORMED_JSON", msg)

    def test_missing_type_property_fails(self):
        payload = _valid_mock_credential()
        del payload["type"]
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("type", msg)

    def test_missing_issuer_property_fails(self):
        payload = _valid_mock_credential()
        del payload["issuer"]
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("issuer", msg)

    def test_missing_credential_subject_fails(self):
        payload = _valid_mock_credential()
        del payload["credentialSubject"]
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("credentialSubject", msg)

    def test_missing_proof_fails(self):
        provider = self._make_provider(verifiable_credentials=_missing_proof_credential())
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("proof", msg)

    def test_unsupported_credential_type_fails(self):
        provider = self._make_provider(verifiable_credentials=_empty_type_credential())
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("UNSUPPORTED_TYPE", msg)

    def test_expired_credential_fails(self):
        provider = self._make_provider(verifiable_credentials=_expired_mock_credential())
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("EXPIRED_CREDENTIAL", msg)

    def test_string_type_in_payload_accepted(self):
        payload = _valid_mock_credential()
        payload["type"] = "MedicalLicensureCredential"
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertTrue(is_valid)

    def test_professional_support_credential_type_accepted(self):
        payload = _valid_mock_credential()
        payload["type"] = ["VerifiableCredential", "ProfessionalSupportCredential"]
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertTrue(is_valid)

    def test_empty_issuer_fails(self):
        payload = _valid_mock_credential()
        payload["issuer"] = ""
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("INVALID_ISSUER", msg)

    def test_non_dict_credential_subject_fails(self):
        payload = _valid_mock_credential()
        payload["credentialSubject"] = "not-a-dict"
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("INVALID_SUBJECT", msg)

    def test_non_dict_proof_fails(self):
        payload = _valid_mock_credential()
        payload["proof"] = "not-a-dict"
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("INVALID_PROOF", msg)

    @override_settings(DEBUG=True)
    def test_debug_mode_logs_signature_tracking(self):
        provider = self._make_provider(verifiable_credentials=_valid_mock_credential())
        with self.assertLogs("apps.core.utils", level="INFO") as cm:
            is_valid, _ = verify_professional_credential(provider)
        self.assertTrue(is_valid)
        self.assertTrue(any("VC-VERIFY-DEBUG" in msg for msg in cm.output))

    def test_integer_expiration_timestamp_rejected_if_expired(self):
        payload = _valid_mock_credential()
        payload["expirationDate"] = int(
            (datetime.now(timezone.utc) - timedelta(days=10)).timestamp()
        )
        provider = self._make_provider(verifiable_credentials=payload)
        is_valid, msg = verify_professional_credential(provider)
        self.assertFalse(is_valid)
        self.assertIn("EXPIRED_CREDENTIAL", msg)


# ---------------------------------------------------------------------------
# Directory view tests
# ---------------------------------------------------------------------------

class POISDirectoryAuthTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="pro_user",
            sub="did:key:providertestsub",
        )
        self.provider = ProfessionalProvider.objects.create(
            user=self.user,
            license_number="LIC-12345",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_valid_mock_credential(),
        )
        self.unverified_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="unverified", sub="did:key:unver"),
            license_number="LIC-99999",
            jurisdiction="IL",
            is_verified_professional=False,
        )

    def test_directory_accessible_by_unauthenticated_user(self):
        response = self.client.get(reverse("pois-directory"))
        self.assertEqual(response.status_code, 200)

    def test_directory_accessible_by_authenticated_user(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("pois-directory"))
        self.assertEqual(response.status_code, 200)

    def test_directory_only_shows_verified_providers(self):
        response = self.client.get(reverse("pois-directory"))
        self.assertContains(response, "LIC-12345")
        self.assertNotContains(response, "LIC-99999")

    def test_directory_excludes_expired_credential_providers(self):
        expired_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="expired_pro", sub="did:key:expired"),
            license_number="LIC-EXPIRED",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_expired_mock_credential(),
        )
        response = self.client.get(reverse("pois-directory"))
        self.assertNotContains(response, "LIC-EXPIRED")
        self.assertContains(response, "LIC-12345")

    def test_directory_excludes_malformed_credential_providers(self):
        bad_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="bad_pro", sub="did:key:badcred"),
            license_number="LIC-BAD",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_malformed_json_credential(),
        )
        response = self.client.get(reverse("pois-directory"))
        self.assertNotContains(response, "LIC-BAD")

    def test_directory_excludes_empty_credential_providers(self):
        empty_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="empty_pro", sub="did:key:emptycred"),
            license_number="LIC-EMPTY",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials={},
        )
        response = self.client.get(reverse("pois-directory"))
        self.assertNotContains(response, "LIC-EMPTY")


# ---------------------------------------------------------------------------
# Gate view tests
# ---------------------------------------------------------------------------

class POISGateAuthTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="gate_user",
            sub="did:key:gatetest",
        )
        self.provider = ProfessionalProvider.objects.create(
            user=self.user,
            license_number="LIC-GATE",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_valid_mock_credential(),
        )
        self.gate_url = reverse("pois-gate", kwargs={"pk": self.provider.pk})
        self.connect_url = reverse("pois-connect", kwargs={"pk": self.provider.pk})

    def test_unauthenticated_user_redirected_to_login(self):
        response = self.client.get(self.gate_url)
        expected = reverse("oidc_authentication_init") + f"?next={self.gate_url}"
        self.assertRedirects(response, expected, fetch_redirect_response=False)

    def test_authenticated_user_can_access_gate(self):
        self.client.force_login(self.user)
        response = self.client.get(self.gate_url)
        self.assertEqual(response.status_code, 200)

    def test_passing_gate_sets_session_and_redirects(self):
        self.client.force_login(self.user)
        response = self.client.post(self.gate_url)
        self.assertEqual(
            self.client.session.get("pois_gate_passed"), self.provider.pk
        )
        self.assertRedirects(response, self.connect_url)

    def test_gate_renders_credential_valid_context(self):
        self.client.force_login(self.user)
        response = self.client.get(self.gate_url)
        self.assertTrue(response.context["credential_valid"])

    def test_gate_blocks_post_with_expired_credential(self):
        expired_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="expired_gate", sub="did:key:exp"),
            license_number="LIC-EXP-GATE",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_expired_mock_credential(),
        )
        expired_gate_url = reverse("pois-gate", kwargs={"pk": expired_provider.pk})
        self.client.force_login(self.user)
        response = self.client.post(expired_gate_url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "CRITICAL INFRASTRUCTURE ALARM", status_code=403)
        self.assertFalse(
            self.client.session.get("pois_gate_passed") == expired_provider.pk
        )

    def test_gate_blocks_post_with_malformed_credential(self):
        bad_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="bad_gate", sub="did:key:bad"),
            license_number="LIC-BAD-GATE",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_malformed_json_credential(),
        )
        bad_gate_url = reverse("pois-gate", kwargs={"pk": bad_provider.pk})
        self.client.force_login(self.user)
        response = self.client.post(bad_gate_url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "CRITICAL INFRASTRUCTURE ALARM", status_code=403)

    def test_gate_renders_error_badge_on_invalid_credential(self):
        bad_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="bad_gate2", sub="did:key:bad2"),
            license_number="LIC-BAD-GATE2",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_missing_proof_credential(),
        )
        bad_gate_url = reverse("pois-gate", kwargs={"pk": bad_provider.pk})
        self.client.force_login(self.user)
        response = self.client.get(bad_gate_url)
        self.assertContains(response, "CRITICAL INFRASTRUCTURE ALARM")
        self.assertContains(response, "Access Aborted")

    def test_gate_disables_submit_button_on_invalid_credential(self):
        bad_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="bad_gate3", sub="did:key:bad3"),
            license_number="LIC-BAD-GATE3",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_empty_type_credential(),
        )
        bad_gate_url = reverse("pois-gate", kwargs={"pk": bad_provider.pk})
        self.client.force_login(self.user)
        response = self.client.get(bad_gate_url)
        self.assertContains(response, 'pointer-events: none')


# ---------------------------------------------------------------------------
# Connect view tests
# ---------------------------------------------------------------------------

class POISConnectAuthTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="connect_user",
            sub="did:key:connecttestsub",
        )
        self.provider = ProfessionalProvider.objects.create(
            user=self.user,
            license_number="LIC-CONNECT",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_valid_mock_credential(),
        )
        self.gate_url = reverse("pois-gate", kwargs={"pk": self.provider.pk})
        self.connect_url = reverse("pois-connect", kwargs={"pk": self.provider.pk})

    def test_unauthenticated_user_redirected_to_gate_not_login(self):
        response = self.client.get(self.connect_url)
        self.assertRedirects(
            response, self.gate_url, fetch_redirect_response=False
        )

    def test_authenticated_user_without_gate_redirected_to_gate(self):
        self.client.force_login(self.user)
        response = self.client.get(self.connect_url)
        self.assertRedirects(response, self.gate_url)

    def test_authenticated_user_with_gate_can_access_connect(self):
        self.client.force_login(self.user)
        session = self.client.session
        session["pois_gate_passed"] = self.provider.pk
        session.save()
        response = self.client.get(self.connect_url)
        self.assertEqual(response.status_code, 200)

    def test_gate_for_different_provider_redirects_to_own_gate(self):
        other_provider = ProfessionalProvider.objects.create(
            user=User.objects.create_user(username="other_pro", sub="did:key:other"),
            license_number="LIC-OTHER",
            jurisdiction="IL",
            is_verified_professional=True,
            verifiable_credentials=_valid_mock_credential(),
        )
        other_connect_url = reverse("pois-connect", kwargs={"pk": other_provider.pk})
        other_gate_url = reverse("pois-gate", kwargs={"pk": other_provider.pk})
        self.client.force_login(self.user)
        session = self.client.session
        session["pois_gate_passed"] = self.provider.pk
        session.save()
        response = self.client.get(other_connect_url)
        self.assertRedirects(response, other_gate_url)

    def test_connect_page_includes_jitsi_url(self):
        self.client.force_login(self.user)
        session = self.client.session
        session["pois_gate_passed"] = self.provider.pk
        session.save()
        response = self.client.get(self.connect_url)
        expected_url = generate_pois_jitsi_room_url(
            self.user.sub, self.provider.pk
        )
        self.assertContains(response, expected_url)


# ---------------------------------------------------------------------------
# Jitsi URL derivation tests
# ---------------------------------------------------------------------------

class POISJitsiUrlDerivationTests(TestCase):
    def test_pois_room_uses_pois_salt(self):
        url = generate_pois_jitsi_room_url("did:key:alice", 42)
        self.assertIn("https://meet.iyou.me/", url)
        room_name = url.split("/")[-1]
        self.assertEqual(len(room_name), 32)

    def test_different_user_sub_produces_different_url(self):
        url_a = generate_pois_jitsi_room_url("did:key:alice", 42)
        url_b = generate_pois_jitsi_room_url("did:key:bob", 42)
        self.assertNotEqual(url_a, url_b)

    def test_different_provider_id_produces_different_url(self):
        url_a = generate_pois_jitsi_room_url("did:key:alice", 1)
        url_b = generate_pois_jitsi_room_url("did:key:alice", 2)
        self.assertNotEqual(url_a, url_b)

    def test_same_inputs_produce_deterministic_url(self):
        url_a = generate_pois_jitsi_room_url("did:key:alice", 42)
        url_b = generate_pois_jitsi_room_url("did:key:alice", 42)
        self.assertEqual(url_a, url_b)

    def test_url_format(self):
        url = generate_pois_jitsi_room_url("did:key:test", 7)
        self.assertTrue(url.startswith("https://meet.iyou.me/"))
