import hashlib

from django.conf import settings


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
