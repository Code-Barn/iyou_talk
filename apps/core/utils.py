import hashlib

from django.conf import settings


def generate_jitsi_room_url(group_instance) -> str:
    raw = f"{group_instance.classification}:{group_instance.slug}:{group_instance.topic_tag}"
    digest = hashlib.sha256(raw.encode()).hexdigest()
    room_name = digest[:32]
    return f"{settings.JITSI_DOMAIN.rstrip('/')}/{room_name}"
