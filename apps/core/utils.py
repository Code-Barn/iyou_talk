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
