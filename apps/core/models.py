import hashlib

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    sub = models.CharField(
        max_length=255,
        unique=True,
        blank=True,
        null=True,
        db_index=True,
        verbose_name="W3C DID / OIDC sub",
        help_text="The 'sub' claim from the OIDC provider — a W3C Decentralized Identifier (DID) string.",
    )

    def set_unusable_password(self):
        super().set_unusable_password()

    class Meta:
        db_table = "auth_user"
        verbose_name = "user"
        verbose_name_plural = "users"


class SupportGroup(models.Model):
    class Classification(models.TextChoices):
        COGS = "COGS", "Community Oriented Group Support"
        POGS = "POGS", "Public Oriented Group Support"

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    classification = models.CharField(
        max_length=4,
        choices=Classification.choices,
        default=Classification.COGS,
    )
    topic_tag = models.CharField(max_length=100, blank=True, default="")
    geographic_scope = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="FIPS / ISO code for county or state-level routing context.",
    )
    xmpp_room_jid = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="XMPP Multi-User Chat room JID for this group.",
    )

    class Meta:
        db_table = "core_support_group"
        verbose_name = "support group"
        verbose_name_plural = "support groups"

    def __str__(self):
        return self.name


class ProfessionalProvider(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="professional_profile",
    )
    license_number = models.CharField(max_length=128)
    jurisdiction = models.CharField(
        max_length=100,
        help_text="Licensing jurisdiction (e.g. state or country code).",
    )
    is_verified_professional = models.BooleanField(default=False)
    verifiable_credentials = models.JSONField(
        blank=True,
        default=dict,
        help_text="Verifiable Credentials payloads (W3C VC format).",
    )

    class Meta:
        db_table = "core_professional_provider"
        verbose_name = "professional provider"
        verbose_name_plural = "professional providers"

    def __str__(self):
        return f"{self.user.get_full_name()} — {self.jurisdiction}"
