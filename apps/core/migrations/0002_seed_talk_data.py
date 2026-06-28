from django.contrib.auth.hashers import make_password
from django.db import migrations


def seed_data(apps, schema_editor):
    User = apps.get_model("core", "User")
    SupportGroup = apps.get_model("core", "SupportGroup")
    ProfessionalProvider = apps.get_model("core", "ProfessionalProvider")

    # ── COGS: Localized Peer Support ──────────────────────────────────

    cogs_data = [
        {
            "name": "Substance Abuse Peer Sanctuary",
            "slug": "substance-abuse-dkc",
            "classification": "COGS",
            "topic_tag": "substance-abuse",
            "geographic_scope": "dkc.il.us",
            "xmpp_room_jid": "substance-abuse-dkc@chat.iyou.me",
        },
        {
            "name": "Parental Burnout & Isolation Circle",
            "slug": "parental-burnout-dkc",
            "classification": "COGS",
            "topic_tag": "parental-burnout",
            "geographic_scope": "dkc.il.us",
            "xmpp_room_jid": "parental-burnout-dkc@chat.iyou.me",
        },
        {
            "name": "Urban Anxiety & Overwhelm Circle",
            "slug": "urban-anxiety-cook",
            "classification": "COGS",
            "topic_tag": "anxiety",
            "geographic_scope": "cook.il.us",
            "xmpp_room_jid": "urban-anxiety-cook@chat.iyou.me",
        },
        {
            "name": "Grief & Loss Support Circle",
            "slug": "grief-loss-cook",
            "classification": "COGS",
            "topic_tag": "grief-loss",
            "geographic_scope": "cook.il.us",
            "xmpp_room_jid": "grief-loss-cook@chat.iyou.me",
        },
    ]

    for entry in cogs_data:
        SupportGroup.objects.get_or_create(
            slug=entry["slug"],
            defaults=entry,
        )

    # ── POGS: Global Specialized Peer Support ──────────────────────────

    pogs_data = [
        {
            "name": "The Flaming Hot Cheeto Addict Support Group",
            "slug": "flaming-hot-cheeto",
            "classification": "POGS",
            "topic_tag": "impulse-control",
            "geographic_scope": "",
            "xmpp_room_jid": "flaming-hot-cheeto@chat.iyou.me",
        },
        {
            "name": "Rare Neurological Conditions Network",
            "slug": "rare-neurological",
            "classification": "POGS",
            "topic_tag": "neurological",
            "geographic_scope": "",
            "xmpp_room_jid": "rare-neurological@chat.iyou.me",
        },
        {
            "name": "Tech Founder & Solopreneur Loneliness Anchor",
            "slug": "tech-founder-loneliness",
            "classification": "POGS",
            "topic_tag": "founder-loneliness",
            "geographic_scope": "",
            "xmpp_room_jid": "tech-founder-loneliness@chat.iyou.me",
        },
    ]

    for entry in pogs_data:
        SupportGroup.objects.get_or_create(
            slug=entry["slug"],
            defaults=entry,
        )

    # ── POIS: Professional Providers ────────────────────────────────────

    practitioners = [
        {
            "username": "dr-elena-vasquez",
            "sub": "did:key:z6MkuVuKTR7YMjBmBmBbBkHk9XbN7K9XbN7K9XbN7K9XbN7K9XbN",
            "first_name": "Elena",
            "last_name": "Vasquez",
            "license_number": "IL-MD-84291",
            "jurisdiction": "IL.US",
            "verifiable_credentials": {
                "@context": "https://www.w3.org/2018/credentials/v1",
                "type": ["VerifiableCredential", "MedicalLicenseCredential"],
                "issuer": "did:web:id.state.il.us",
                "issuanceDate": "2024-01-15T00:00:00Z",
                "credentialSubject": {
                    "licenseType": "Physician — Psychiatry",
                    "licenseNumber": "IL-MD-84291",
                    "jurisdiction": "IL.US",
                    "status": "active",
                },
            },
        },
        {
            "username": "dr-marcus-thorne",
            "sub": "did:key:z6MkpHq8X3FdR2sT9vWmY5cA1dE4fG7hJ0kL2nP4rS6uW8yZ0aB",
            "first_name": "Marcus",
            "last_name": "Thorne",
            "license_number": "IL-LCPC-56023",
            "jurisdiction": "IL.US",
            "verifiable_credentials": {
                "@context": "https://www.w3.org/2018/credentials/v1",
                "type": ["VerifiableCredential", "CounselingLicenseCredential"],
                "issuer": "did:web:id.state.il.us",
                "issuanceDate": "2023-09-01T00:00:00Z",
                "credentialSubject": {
                    "licenseType": "LCPC — Clinical Counseling",
                    "licenseNumber": "IL-LCPC-56023",
                    "jurisdiction": "IL.US",
                    "status": "active",
                },
            },
        },
    ]

    for p in practitioners:
        user, _ = User.objects.get_or_create(
            username=p["username"],
            defaults={
                "sub": p["sub"],
                "first_name": p["first_name"],
                "last_name": p["last_name"],
                "is_active": True,
            },
        )
        user.password = make_password(None)
        user.save(update_fields=["password"])

        ProfessionalProvider.objects.get_or_create(
            user=user,
            defaults={
                "license_number": p["license_number"],
                "jurisdiction": p["jurisdiction"],
                "is_verified_professional": True,
                "verifiable_credentials": p["verifiable_credentials"],
            },
        )


def reverse_seed(apps, schema_editor):
    User = apps.get_model("core", "User")
    SupportGroup = apps.get_model("core", "SupportGroup")
    ProfessionalProvider = apps.get_model("core", "ProfessionalProvider")

    seed_slugs = [
        "substance-abuse-dkc",
        "parental-burnout-dkc",
        "urban-anxiety-cook",
        "grief-loss-cook",
        "flaming-hot-cheeto",
        "rare-neurological",
        "tech-founder-loneliness",
    ]
    SupportGroup.objects.filter(slug__in=seed_slugs).delete()

    seed_usernames = ["dr-elena-vasquez", "dr-marcus-thorne"]
    ProfessionalProvider.objects.filter(
        user__username__in=seed_usernames
    ).delete()
    User.objects.filter(username__in=seed_usernames).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_data, reverse_seed),
    ]
