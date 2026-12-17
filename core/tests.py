"""Tests for serving the static frontend from Django."""

import tempfile
from pathlib import Path

from django.http import Http404
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import resolve

from core.frontend import serve_frontend


class FrontendServingTests(SimpleTestCase):
    """The site root and HTML pages come from FRONTEND_DIR, not the API."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'index.html').write_text(
            '<title>Quizly</title>', encoding='utf-8'
        )
        pages = self.root / 'pages'
        pages.mkdir()
        (pages / 'login.html').write_text('login-page', encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def test_root_serves_index(self):
        with override_settings(FRONTEND_DIR=self.root):
            response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Quizly')

    def test_referrer_policy_allows_youtube_embeds(self):
        with override_settings(FRONTEND_DIR=self.root):
            response = self.client.get('/')
        policy = response['Referrer-Policy']
        response.close()
        self.assertEqual(policy, 'strict-origin-when-cross-origin')

    def test_nested_html_is_served(self):
        with override_settings(FRONTEND_DIR=self.root):
            response = self.client.get('/pages/login.html')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'login-page')

    def test_missing_file_is_not_found(self):
        with override_settings(FRONTEND_DIR=self.root):
            response = self.client.get('/missing.html')
        self.assertEqual(response.status_code, 404)

    def test_path_traversal_is_rejected(self):
        request = RequestFactory().get('/')
        with override_settings(FRONTEND_DIR=self.root):
            with self.assertRaises(Http404):
                serve_frontend(request, '../manage.py')

    def test_api_routes_stay_in_front_of_the_frontend(self):
        self.assertEqual(resolve('/api/register/').url_name, 'register')
        self.assertEqual(resolve('/').url_name, 'frontend')
        self.assertEqual(resolve('/pages/login.html').url_name, 'frontend')
