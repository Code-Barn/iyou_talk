from mozilla_django_oidc.auth import OIDCAuthenticationBackend


class IYouOIDCBackend(OIDCAuthenticationBackend):
    def create_user(self, claims):
        user = self.UserModel.objects.create_user(
            username=claims.get("preferred_username", claims["sub"]),
            sub=claims["sub"],
        )
        user.set_unusable_password()
        user.save()
        return user

    def update_user(self, user, claims):
        user.sub = claims.get("sub", user.sub)
        user.first_name = claims.get("given_name", "")
        user.last_name = claims.get("family_name", "")
        user.email = claims.get("email", "")
        user.save()
        return user

    def filter_users_by_claims(self, claims):
        sub = claims.get("sub")
        if not sub:
            return self.UserModel.objects.none()
        return self.UserModel.objects.filter(sub=sub)
