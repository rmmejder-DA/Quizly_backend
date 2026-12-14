"""API views for registration, login, logout and token refresh."""

from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
)
from accounts.utils import (
    REFRESH_COOKIE_NAME,
    authenticate_user,
    blacklist_user_tokens,
    delete_auth_cookies,
    issue_access_token,
    set_access_cookie,
    set_auth_cookies,
)


class RegisterView(APIView):
    """Create a new user account."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        """Validate the registration data and store the new user."""
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        serializer.save()
        return Response({'detail': 'User created successfully!'}, status=201)


class LoginView(APIView):
    """Authenticate a user and store the JWT tokens in HTTP-only cookies."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        """Return the user data and set the access and refresh cookies."""
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(request, serializer.validated_data)
        if user is None:
            return Response({'detail': 'Ungültige Anmeldedaten.'}, status=401)
        user_data = UserSerializer(user).data
        response = Response(
            {'detail': 'Login successfully!', 'user': user_data}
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
            },
            status=200,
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
                status=401,
            )
        response = Response({'detail': 'Token refreshed'}, status=200)
        return set_access_cookie(response, access_token)
