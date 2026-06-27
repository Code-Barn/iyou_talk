from django.contrib import admin

from apps.core.models import ProfessionalProvider, SupportGroup, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "sub", "email", "is_staff")
    search_fields = ("username", "sub", "email")


@admin.register(SupportGroup)
class SupportGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "classification", "topic_tag", "geographic_scope")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(ProfessionalProvider)
class ProfessionalProviderAdmin(admin.ModelAdmin):
    list_display = ("user", "license_number", "jurisdiction", "is_verified_professional")
