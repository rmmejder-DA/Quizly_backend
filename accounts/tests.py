"""Tests for registration, cookie based login, logout and token refresh."""

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()

REGISTER_URL = '/api/register/'
LOGIN_URL = '/api/login/'
LOGOUT_URL = '/api/logout/'
REFRESH_URL = '/api/token/refresh/'


class AuthenticationTests(APITestCase):
    """Covers the cookie based authentication flow."""

    def setUp(self):
        """Create an existing user that can log in."""
        self.password = 'Sicheres-Pass-123'
        self.user = User.objects.create_user(
            username='quizzer',
            email='quizzer@example.com',
            password=self.password,
        )

    def test_register_creates_user(self):
        """A valid registration returns 201 and stores the user."""
        response = self.client.post(
            REGISTER_URL,
            {
                'username': 'newbie',
                'email': 'newbie@example.com',
                'password': self.password,
                'confirmed_password': self.password,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(User.objects.filter(username='newbie').exists())

    def test_login_sets_http_only_token_cookies(self):
        """A login stores access and refresh tokens in HTTP-only cookies."""
        response = self.client.post(
            LOGIN_URL,
            {
                'username': 'quizzer',
                'password': self.password,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cookies['access_token']['httponly'])
        self.assertTrue(response.cookies['refresh_token']['httponly'])

    def test_login_with_wrong_password_returns_generic_error(self):
        """Wrong credentials return 401 with a generic detail message."""
        response = self.client.post(
            LOGIN_URL,
            {
                'username': 'quizzer',
                'password': 'falsch',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 401)
        self.assertIn('detail', response.data)

    def log_in(self):
        """Log in as the test user and return the response."""
        return self.client.post(
            LOGIN_URL,
            {'username': 'quizzer', 'password': self.password},
            format='json',
        )

    def test_refresh_token_is_unusable_after_logout(self):
        """Logout blacklists the refresh token so it cannot be used again."""
        self.client.cookies = self.log_in().cookies
        logout_response = self.client.post(LOGOUT_URL, format='json')
        self.assertEqual(logout_response.status_code, 200)

        refresh_response = self.client.post(REFRESH_URL, format='json')
        self.assertEqual(refresh_response.status_code, 401)
