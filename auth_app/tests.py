"""Tests for registration, login, logout, token refresh and cookie auth."""

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from auth_app.api.cookies import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME

User = get_user_model()

REGISTER_URL = '/api/register/'
LOGIN_URL = '/api/login/'
LOGOUT_URL = '/api/logout/'
REFRESH_URL = '/api/token/refresh/'
QUIZ_LIST_URL = '/api/quizzes/'
PASSWORD = 'StrongPass123!'


def registration_data(**overrides):
    """Return valid registration data, optionally with overrides."""
    data = {
        'username': 'alice',
        'email': 'alice@example.com',
        'password': PASSWORD,
        'confirmed_password': PASSWORD,
    }
    data.update(overrides)
    return data


class RegisterTests(APITestCase):
    """Covers the registration endpoint."""

    def test_register_creates_user(self):
        """A valid registration returns 201 and stores the user."""
        response = self.client.post(REGISTER_URL, registration_data())
        self.assertEqual(response.status_code, 201)
        self.assertTrue(User.objects.filter(username='alice').exists())

    def test_duplicate_email_is_rejected(self):
        """A second account with the same email returns 400."""
        User.objects.create_user('bob', 'alice@example.com', PASSWORD)
        response = self.client.post(REGISTER_URL, registration_data())
        self.assertEqual(response.status_code, 400)

    def test_mismatching_passwords_are_rejected(self):
        """Different password confirmation returns 400."""
        data = registration_data(confirmed_password='Other12345!')
        response = self.client.post(REGISTER_URL, data)
        self.assertEqual(response.status_code, 400)


class LoginLogoutTests(APITestCase):
    """Covers login, logout and the cookie based token refresh."""

    def setUp(self):
        """Create a user that can log in."""
        self.user = User.objects.create_user(
            'alice', 'a@example.com', PASSWORD
        )

    def login(self, password=PASSWORD):
        """Post the login form and return the response."""
        return self.client.post(
            LOGIN_URL, {'username': 'alice', 'password': password}
        )

    def test_browsable_api_shows_login_form(self):
        """The browsable API page offers username and password fields."""
        response = self.client.get(LOGIN_URL, HTTP_ACCEPT='text/html')
        self.assertContains(
            response, 'name="username"', status_code=405
        )
        self.assertContains(
            response, 'name="password"', status_code=405
        )

    def test_browsable_api_header_links_to_session_login(self):
        """The browsable API header offers a Log in link for superusers."""
        response = self.client.get(LOGIN_URL, HTTP_ACCEPT='text/html')
        self.assertContains(
            response, "href='/api-auth/login/", status_code=405
        )

    def test_browsable_api_header_shows_superuser_name(self):
        """After a session login the header shows the superuser's name."""
        get_user_model().objects.create_superuser(
            username='admin_user', email='a@example.com', password='pw-123'
        )
        self.client.login(username='admin_user', password='pw-123')
        response = self.client.get(LOGIN_URL, HTTP_ACCEPT='text/html')
        self.assertContains(
            response, 'admin_user', status_code=405
        )

    def test_browsable_api_header_logout_ends_session(self):
        """The header's logout form ends the superuser session."""
        get_user_model().objects.create_superuser(
            username='admin_user', email='a@example.com', password='pw-123'
        )
        self.client.login(username='admin_user', password='pw-123')
        self.client.post('/api-auth/logout/', HTTP_ACCEPT='text/html')
        response = self.client.get(LOGIN_URL, HTTP_ACCEPT='text/html')
        self.assertNotContains(
            response, 'admin_user', status_code=405
        )

    def test_browsable_logout_clears_jwt_cookies(self):
        """Header logout removes the JWT cookies and blacklists the refresh."""
        self.login()
        response = self.client.post(
            '/api-auth/logout/', HTTP_ACCEPT='text/html'
        )
        self.assertEqual(response.cookies[ACCESS_COOKIE_NAME].value, '')
        self.assertEqual(response.cookies[REFRESH_COOKIE_NAME].value, '')
        self.assertEqual(BlacklistedToken.objects.count(), 1)

    def test_login_sets_http_only_cookies(self):
        """A valid login sets the access and refresh cookies."""
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cookies[ACCESS_COOKIE_NAME]['httponly'])
        self.assertTrue(response.cookies[REFRESH_COOKIE_NAME]['httponly'])

    def test_wrong_password_returns_generic_error(self):
        """A wrong password returns 401 with a generic message."""
        response = self.login(password='wrong')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data['detail'], 'Ungültige Anmeldedaten.')

    def test_cookie_authenticates_api_requests(self):
        """The access cookie is enough to call protected endpoints."""
        self.login()
        self.assertEqual(self.client.get(QUIZ_LIST_URL).status_code, 200)

    def test_refresh_issues_new_access_cookie(self):
        """A valid refresh cookie returns a new access cookie."""
        self.login()
        response = self.client.post(REFRESH_URL)
        self.assertEqual(response.status_code, 200)
        self.assertIn(ACCESS_COOKIE_NAME, response.cookies)

    def test_refresh_without_cookie_returns_401(self):
        """Refreshing without a refresh cookie returns 401."""
        response = self.client.post(REFRESH_URL)
        self.assertEqual(response.status_code, 401)

    def test_refresh_with_invalid_cookie_returns_401(self):
        """An invalid refresh cookie returns 401."""
        self.client.cookies[REFRESH_COOKIE_NAME] = 'not-a-token'
        response = self.client.post(REFRESH_URL)
        self.assertEqual(response.status_code, 401)

    def test_logout_blacklists_refresh_token(self):
        """After logout the old refresh token can no longer be used."""
        self.login()
        refresh_token = self.client.cookies[REFRESH_COOKIE_NAME].value
        self.assertEqual(self.client.post(LOGOUT_URL).status_code, 200)
        self.client.cookies[REFRESH_COOKIE_NAME] = refresh_token
        self.assertEqual(self.client.post(REFRESH_URL).status_code, 401)

    def test_logout_requires_authentication(self):
        """Logout without a session returns 401 or 403."""
        response = self.client.post(LOGOUT_URL)
        self.assertIn(response.status_code, (401, 403))

    def test_cookie_auth_ignores_unknown_tokens(self):
        """A forged access cookie does not authenticate the request."""
        self.client.cookies[ACCESS_COOKIE_NAME] = 'forged'
        self.assertEqual(self.client.get(QUIZ_LIST_URL).status_code, 401)
