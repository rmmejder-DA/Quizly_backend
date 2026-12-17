"""API views for registration, login, logout and token refresh.

Registration, login and token refresh are open by design: a visitor has no
session yet, so these endpoints must be reachable without authentication.
"""

from django.contrib.auth.views import LogoutView as DjangoLogoutView
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from auth_app.api.cookies import (
    REFRESH_COOKIE_NAME,
    delete_auth_cookies,
    set_access_cookie,
    set_auth_cookies,
)
from auth_app.api.serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
)
from auth_app.api.tokens import (
    authenticate_user,
    blacklist_user_tokens,
    issue_access_token,
)


class BrowsableLogoutView(DjangoLogoutView):
    """Logout for the browsable API header.

    Ends the Django session and also blacklists the refresh token and
    clears the JWT cookies, so the header user really disappears.
    """

    def post(self, request, *args, **kwargs):
        """Blacklist the refresh cookie, end the session, clear cookies."""
        _blacklist_refresh_cookie(request)
        response = super().post(request, *args, **kwargs)
        return delete_auth_cookies(response)


def _blacklist_refresh_cookie(request):
    """Blacklist the refresh token from the cookie, if it is still valid."""
    raw_token = request.COOKIES.get(REFRESH_COOKIE_NAME)
    if not raw_token:
        return
    try:
        RefreshToken(raw_token).blacklist()
    except TokenError:
        pass


class RegisterView(GenericAPIView):
    """Create a new user account."""

    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer

    def post(self, request):
        """Validate the registration data and store the new user."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {'detail': 'User created successfully!'},
            status=status.HTTP_201_CREATED,
        )


class LoginView(GenericAPIView):
    """Authenticate a user and store the JWT tokens in HTTP-only cookies."""

    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    def post(self, request):
        """Return the user data and set the access and refresh cookies."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(request, serializer.validated_data)
        if user is None:
            return Response(
                {'detail': 'Ungültige Anmeldedaten.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        response = Response(
            {
                'detail': 'Login successfully!',
                'user': UserSerializer(user).data,
            }
        )
        return set_auth_cookies(response, RefreshToken.for_user(user))


class LogoutView(APIView):
    """Blacklist the user's tokens and remove the auth cookies."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Invalidate all refresh tokens of the user and clear the cookies."""
        blacklist_user_tokens(request.user)
        response = Response(
            {
                'detail': (
                    'Log-Out successfully! All Tokens will be deleted. '
                    'Refresh token is now invalid.'
                ),
            }
        )
        return delete_auth_cookies(response)


class CookieTokenRefreshView(APIView):
    """Issue a new access token based on the refresh token cookie."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        """Set a new access cookie if the refresh cookie is still valid."""
        try:
            access_token = issue_access_token(
                request.COOKIES.get(REFRESH_COOKIE_NAME)
            )
        except TokenError:
            return Response(
                {'detail': 'Refresh token ist ungültig oder fehlt.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        response = Response({'detail': 'Token refreshed'})
        return set_access_cookie(response, access_token)
