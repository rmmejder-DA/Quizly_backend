"""Tests for quiz creation validation, owner access and partial updates."""

import json
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, override_settings
from google.genai import errors as genai_errors
from rest_framework.test import APITestCase

from quizzes.models import Quiz, QuizQuestion
from quizzes.utils import (
    QuizGenerationError,
    build_download_options,
    canonical_youtube_url,
    is_youtube_url,
    request_quiz_data,
    validate_quiz_data,
    whisper_options,
)

User = get_user_model()

QUIZ_LIST_URL = '/api/quizzes/'


def build_question(number):
    """Return valid quiz question data for the given number."""
    options = [f'Option {number}.{letter}' for letter in 'ABCD']
    return {
        'question_title': f'Frage {number}',
        'question_options': options,
        'answer': options[0],
    }


class QuizUrlTests(SimpleTestCase):
    """Covers the YouTube URL check and the AI result validation."""

    def test_download_uses_a_short_audio_clip(self):
        """Generation downloads a short clip and uses fast Whisper decoding."""
        options = build_download_options('C:/temp')
        self.assertIn('download_ranges', options)
        self.assertTrue(options['force_keyframes_at_cuts'])
        self.assertEqual(whisper_options()['beam_size'], 1)
        self.assertFalse(whisper_options()['fp16'])

    def test_only_youtube_hosts_are_accepted(self):
        """YouTube watch and short links pass, other hosts are rejected."""
        self.assertTrue(
            is_youtube_url('https://www.youtube.com/watch?v=example')
        )
        self.assertTrue(is_youtube_url('https://youtu.be/example'))
        self.assertEqual(
            canonical_youtube_url('https://youtu.be/example'),
            'https://www.youtube.com/watch?v=example',
        )
        self.assertFalse(is_youtube_url('https://vimeo.com/123'))

    def test_quiz_with_wrong_question_count_is_rejected(self):
        """The AI result must contain exactly 10 questions."""
        quiz_data = {
            'questions': [build_question(number) for number in range(9)]
        }
        with self.assertRaises(QuizGenerationError):
            validate_quiz_data(quiz_data)

    def test_question_with_answer_outside_options_is_rejected(self):
        """The answer must be one of the four offered options."""
        questions = [build_question(number) for number in range(10)]
        questions[0]['answer'] = 'Nicht vorhanden'
        with self.assertRaises(QuizGenerationError):
            validate_quiz_data({'questions': questions})

    @override_settings(GEMINI_API_KEY='test-key')
    @patch('quizzes.utils.genai.Client')
    def test_rejected_gemini_request_raises_quiz_generation_error(
        self, client_class
    ):
        """A failing Gemini call raises QuizGenerationError."""
        not_found = genai_errors.ClientError(
            404, {'error': {'code': 404, 'message': 'NOT_FOUND'}}
        )
        client_class.return_value.models.generate_content.side_effect = (
            not_found
        )
        with self.assertRaises(QuizGenerationError):
            request_quiz_data('Transkript')

    @override_settings(
        GEMINI_API_KEY='test-key', GEMINI_MODEL='gemini-3.5-flash-lite'
    )
    @patch('quizzes.utils.genai.Client')
    def test_unavailable_model_falls_back_to_next_model(self, client_class):
        """A 503 from the first model is retried with the next model."""
        unavailable = genai_errors.ServerError(
            503, {'error': {'code': 503, 'message': 'UNAVAILABLE'}}
        )
        success = MagicMock()
        success.text = json.dumps({'title': 'Fallback'})
        generate_content = client_class.return_value.models.generate_content
        generate_content.side_effect = [unavailable, success]

        quiz_data = request_quiz_data('Transkript')

        self.assertEqual(quiz_data['title'], 'Fallback')
        self.assertEqual(generate_content.call_count, 2)
        self.assertEqual(
            generate_content.call_args_list[1].kwargs['model'],
            'gemini-3.5-flash',
        )


class QuizApiTests(APITestCase):
    """Covers owner scoped access to quizzes."""

    def setUp(self):
        """Create two users and a quiz with one question owned by the first."""
        self.owner = User.objects.create_user('owner', password='pw-12345-abc')
        self.other_user = User.objects.create_user(
            'other', password='pw-12345-abc'
        )
        self.quiz = self.create_quiz()
        self.create_question(self.quiz)
        self.detail_url = f'/api/quizzes/{self.quiz.id}/'

    def create_quiz(self):
        """Create a quiz owned by the owner user."""
        return Quiz.objects.create(
            owner=self.owner,
            video_url='https://www.youtube.com/watch?v=example',
            title='Original',
            description='Beschreibung',
        )

    def create_question(self, quiz):
        """Add a single question with four options to the quiz."""
        return QuizQuestion.objects.create(
            quiz=quiz,
            question_title='Frage 1',
            question_options=['A', 'B', 'C', 'D'],
            answer='A',
        )

    def test_owner_can_partially_update_title(self):
        """PATCH updates only the given fields and returns the full quiz."""
        self.client.force_authenticate(self.owner)
        response = self.client.patch(
            self.detail_url, {'title': 'Neu'}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['title'], 'Neu')
        self.assertEqual(response.data['description'], 'Beschreibung')
        self.assertEqual(len(response.data['questions']), 1)

    def test_other_user_gets_forbidden_for_quiz(self):
        """A user cannot read a quiz that belongs to someone else."""
        self.client.force_authenticate(self.other_user)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 403)

    def test_list_only_contains_own_quizzes(self):
        """The quiz list is limited to the requesting user's quizzes."""
        self.client.force_authenticate(self.other_user)
        response = self.client.get(QUIZ_LIST_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])
