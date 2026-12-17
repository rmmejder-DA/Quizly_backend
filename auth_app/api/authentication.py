"""JWT authentication that reads the access token from an HTTP-only cookie."""

from rest_framework_simplejwt.authentication import JWTAuthentication

from auth_app.api.cookies import ACCESS_COOKIE_NAME


class CookieJWTAuthentication(JWTAuthentication):
    """Authenticates requests with the access token stored in a cookie."""

    def authenticate(self, request):
        """Return (user, token) for a valid access cookie, otherwise None."""
        raw_token = request.COOKIES.get(ACCESS_COOKIE_NAME)
        if raw_token is None:
            return None
        validated_token = self.get_validated_token(raw_token)
        return self.get_user(validated_token), validated_token
