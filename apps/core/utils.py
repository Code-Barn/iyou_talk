import hashlib
import json
import logging
from datetime import timezone, datetime

from django.conf import settings

logger = logging.getLogger(__name__)

# W3C Verifiable Credential type tokens that qualify a provider for POIS access.
ACCEPTED_CREDENTIAL_TYPES = frozenset({
    "MedicalLicensureCredential",
    "ProfessionalSupportCredential",
})

MANDATORY_VC_PROPERTIES = ("type", "issuer", "credentialSubject", "proof")


def verify_professional_credential(provider_instance):
    """
    Validate a ProfessionalProvider's W3C Verifiable Credential payload.

    Returns (is_valid: bool, status_message: str).
    """
    raw = provider_instance.verifiable_credentials
    if not raw:
        return False, "EMPTY_CREDENTIALS: No verifiable credential payload stored."

    if isinstance(raw, str):
        try:
            payload = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return False, "MALFORMED_JSON: Credential payload is not valid JSON."
    elif isinstance(raw, dict):
        payload = raw
    else:
        return False, "INVALID_FORMAT: Credential payload must be a JSON object."

    for prop in MANDATORY_VC_PROPERTIES:
        if prop not in payload or payload[prop] is None:
            return False, f"MISSING_PROPERTY: Required W3C VC property '{prop}' absent."

    vc_types = payload["type"]
    if isinstance(vc_types, str):
        vc_types = [vc_types]
    if not any(t in ACCEPTED_CREDENTIAL_TYPES for t in vc_types):
        return (
            False,
            "UNSUPPORTED_TYPE: Credential type does not match accepted licensure "
            "attestations (MedicalLicensureCredential | ProfessionalSupportCredential).",
        )

    issuer = payload["issuer"]
    if not isinstance(issuer, str) or len(issuer.strip()) == 0:
        return False, "INVALID_ISSUER: Issuer must be a non-empty string DID or URI."

    credential_subject = payload["credentialSubject"]
    if not isinstance(credential_subject, dict):
        return False, "INVALID_SUBJECT: credentialSubject must be a JSON object."

    proof = payload["proof"]
    if not isinstance(proof, dict):
        return False, "INVALID_PROOF: proof must be a JSON object with signature data."

    expiration_raw = payload.get("expirationDate")
    if expiration_raw:
        try:
            if isinstance(expiration_raw, str):
                exp_date = datetime.fromisoformat(expiration_raw.replace("Z", "+00:00"))
            elif isinstance(expiration_raw, (int, float)):
                exp_date = datetime.fromtimestamp(expiration_raw, tz=timezone.utc)
            else:
                return False, "INVALID_EXPIRATION: expirationDate format unrecognized."
            now = datetime.now(timezone.utc)
            if now >= exp_date:
                return (
                    False,
                    f"EXPIRED_CREDENTIAL: Credential expired at {exp_date.isoformat()}.",
                )
        except (ValueError, OSError):
            return False, "INVALID_EXPIRATION: Could not parse expirationDate value."

    if settings.DEBUG:
        logger.info(
            "[VC-VERIFY-DEBUG] provider_id=%s signature_present=%s "
            "credential_types=%s issuer=%s — structural validation passed "
            "(signature cryptographic verification deferred to production OP).",
            provider_instance.pk,
            bool(proof.get("proofValue") or proof.get("jws")),
            vc_types,
            issuer,
        )

    return True, "VALID: Credential structure and temporal validity confirmed."


def generate_jitsi_room_url(group_instance) -> str:
    raw = f"{group_instance.classification}:{group_instance.slug}:{group_instance.topic_tag}"
    digest = hashlib.sha256(raw.encode()).hexdigest()
    room_name = digest[:32]
    return f"{settings.JITSI_DOMAIN.rstrip('/')}/{room_name}"


def generate_pois_jitsi_room_url(user_sub: str, provider_id: int) -> str:
    raw = f"pois:{user_sub}:{provider_id}"
    digest = hashlib.sha256(raw.encode()).hexdigest()
    room_name = digest[:32]
    return f"{settings.JITSI_DOMAIN.rstrip('/')}/{room_name}"


def derive_xmpp_jid(user_sub: str, masked: bool = False) -> str:
    digest = hashlib.sha256(user_sub.encode()).hexdigest()
    if masked:
        local = f"anon_{digest[:8]}"
    else:
        local = digest[:16]
    return f"{local}@chat.iyou.me"


def get_display_identity(request) -> str:
    sub = request.user.sub or "unknown"
    if request.session.get("use_support_persona"):
        return f"Anonymous Peer [{sub[-8:]}]"
    return f"Peer [{sub[-8:]}]"
