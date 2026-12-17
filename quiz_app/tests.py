"""Tests for the quiz pipeline, quiz API, owner access and admin form."""

from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from google.genai import errors as genai_errors
from rest_framework.test import APITestCase

from quiz_app.forms import QuizQuestionForm
from quiz_app.models import Quiz, QuizQuestion
from quiz_app.services import gemini, quiz_service, youtube
from quiz_app.services.errors import InvalidVideoError, QuizGenerationError
from quiz_app.services.transcription import transcribe_audio, whisper_options

User = get_user_model()

QUIZ_LIST_URL = '/api/quizzes/'
VIDEO_URL = 'https://www.youtube.com/watch?v=abc123'


def build_question(number):
    """Return valid quiz question data for the given number."""
    options = [f'Option {number}.{letter}' for letter in 'ABCD']
    return {
        'question_title': f'Frage {number}',
        'question_options': options,
        'answer': options[0],
    }


def build_quiz_data():
    """Return a complete, valid quiz payload from Gemini."""
    return {
        'title': 'Titel',
        'description': 'Beschreibung',
        'questions': [build_question(number) for number in range(10)],
    }


class YoutubeHelperTests(SimpleTestCase):
    """Covers URL detection, canonical URLs and the download options."""

    def test_youtube_hosts_are_detected(self):
        """Watch and short links are accepted, other hosts are rejected."""
        self.assertTrue(youtube.is_youtube_url(VIDEO_URL))
        self.assertTrue(youtube.is_youtube_url('https://youtu.be/abc123'))
        self.assertFalse(youtube.is_youtube_url('https://vimeo.com/1'))

    def test_video_id_from_all_url_shapes(self):
        """Video ids are read from watch, short, embed and youtu.be URLs."""
        self.assertEqual(youtube.youtube_video_id(VIDEO_URL), 'abc123')
        self.assertEqual(
            youtube.youtube_video_id('https://youtu.be/abc123'), 'abc123'
        )
        self.assertEqual(
            youtube.youtube_video_id('https://www.youtube.com/shorts/x1'),
            'x1',
        )
        self.assertEqual(
            youtube.youtube_video_id('https://www.youtube.com/embed/x2'),
            'x2',
        )
        self.assertIsNone(youtube.youtube_video_id('https://youtube.com/'))

    def test_canonical_url_falls_back_to_input(self):
        """A URL without a video id is returned unchanged."""
        self.assertEqual(
            youtube.canonical_youtube_url('https://youtu.be/abc123'), VIDEO_URL
        )
        self.assertEqual(
            youtube.canonical_youtube_url('https://youtube.com/'),
            'https://youtube.com/',
        )

    def test_download_options_limit_audio_and_convert_to_mp3(self):
        """Downloads are clipped, converted to MP3 and saved in the folder."""
        options = youtube.build_download_options('C:/tmp')
        self.assertTrue(options['force_keyframes_at_cuts'])
        self.assertEqual(options['postprocessors'][0]['preferredcodec'], 'mp3')
        self.assertIn('download_ranges', options)


class DownloadAudioTests(SimpleTestCase):
    """Covers download failures and the MP3 lookup."""

    def test_download_error_becomes_invalid_video_error(self):
        """A yt-dlp download error is reported as InvalidVideoError."""
        downloader = MagicMock()
        downloader.download.side_effect = youtube.yt_dlp.utils.DownloadError(
            'boom'
        )
        with patch.object(youtube.yt_dlp, 'YoutubeDL') as youtube_dl:
            youtube_dl.return_value.__enter__.return_value = downloader
            with self.assertRaises(InvalidVideoError):
                youtube.download_audio(VIDEO_URL, 'C:/tmp')

    def test_missing_mp3_raises_invalid_video_error(self):
        """A download without any MP3 output raises InvalidVideoError."""
        with patch.object(youtube, 'Path') as path_class:
            path_class.return_value.glob.return_value = []
            with self.assertRaises(InvalidVideoError):
                youtube.find_mp3_file('C:/tmp')


class TranscriptionTests(SimpleTestCase):
    """Covers the Whisper options and the transcription result."""

    def test_whisper_uses_fast_cpu_options(self):
        """Whisper decodes greedily on the CPU without fp16."""
        self.assertFalse(whisper_options()['fp16'])
        self.assertEqual(whisper_options()['beam_size'], 1)

    @patch('quiz_app.services.transcription.load_whisper_model')
    def test_transcript_is_stripped(self, load_model):
        """The Whisper text is returned without surrounding whitespace."""
        load_model.return_value.transcribe.return_value = {'text': ' Hallo '}
        self.assertEqual(transcribe_audio('a.mp3'), 'Hallo')


@override_settings(GEMINI_API_KEY='key', GEMINI_MODEL='gemini-3.5-flash')
class GeminiTests(SimpleTestCase):
    """Covers prompt building, model fallbacks and error handling."""

    def test_prompt_contains_transcript(self):
        """The prompt includes the transcript and the question count."""
        prompt = gemini.build_quiz_prompt('Transkript-Text')
        self.assertIn('Transkript-Text', prompt)
        self.assertIn('10 Fragen', prompt)

    def test_invalid_json_raises_quiz_error(self):
        """Non-JSON output from Gemini raises QuizGenerationError."""
        with self.assertRaises(QuizGenerationError):
            gemini.parse_quiz_json('kein json')

    def test_models_are_unique(self):
        """The configured model is not repeated in the fallback list."""
        models = gemini.gemini_models()
        self.assertEqual(models[0], 'gemini-3.5-flash')
        self.assertEqual(len(models), len(set(models)))

    @override_settings(GEMINI_API_KEY='')
    def test_missing_api_key_raises(self):
        """Without an API key the request is not sent."""
        with self.assertRaises(QuizGenerationError):
            gemini.request_quiz_data('text')

    @patch('quiz_app.services.gemini.genai.Client')
    def test_retryable_error_falls_back_to_next_model(self, client_class):
        """A 503 on the first model tries the next fallback model."""
        error = genai_errors.APIError(503, {'error': {'message': 'busy'}})
        response = MagicMock(text='{"title": "ok"}')
        client_class.return_value.models.generate_content.side_effect = [
            error,
            response,
        ]
        result = gemini.request_quiz_data('text')
        self.assertEqual(result, {'title': 'ok'})

    @patch('quiz_app.services.gemini.genai.Client')
    def test_non_retryable_error_stops_immediately(self, client_class):
        """A 400 error raises without trying the other models."""
        error = genai_errors.APIError(400, {'error': {'message': 'bad'}})
        generate = client_class.return_value.models.generate_content
        generate.side_effect = error
        with self.assertRaises(QuizGenerationError):
            gemini.request_quiz_data('text')
        self.assertEqual(generate.call_count, 1)

    @patch('quiz_app.services.gemini.genai.Client')
    def test_all_models_failing_raises(self, client_class):
        """If every model is busy the pipeline raises QuizGenerationError."""
        error = genai_errors.APIError(429, {'error': {'message': 'quota'}})
        client_class.return_value.models.generate_content.side_effect = error
        with self.assertRaises(QuizGenerationError):
            gemini.request_quiz_data('text')


class QuizValidationTests(SimpleTestCase):
    """Covers validation of the AI quiz result."""

    def test_valid_quiz_passes(self):
        """A complete quiz with ten questions is accepted."""
        quiz_service.validate_quiz_data(build_quiz_data())

    def test_wrong_question_count_is_rejected(self):
        """A quiz with fewer than ten questions raises an error."""
        data = build_quiz_data()
        data['questions'] = data['questions'][:9]
        with self.assertRaises(QuizGenerationError):
            quiz_service.validate_quiz_data(data)

    def test_answer_outside_options_is_rejected(self):
        """A question whose answer is not an option raises an error."""
        data = build_quiz_data()
        data['questions'][0]['answer'] = 'nicht vorhanden'
        with self.assertRaises(QuizGenerationError):
            quiz_service.validate_quiz_data(data)

    def test_non_dict_payload_is_rejected(self):
        """A payload that is not an object raises an error."""
        with self.assertRaises(QuizGenerationError):
            quiz_service.validate_quiz_data(['nope'])


class QuizPipelineTests(TestCase):
    """Covers the full pipeline with mocked download, Whisper and Gemini."""

    def setUp(self):
        """Create the owner of the generated quiz."""
        self.user = User.objects.create_user('alice', 'a@example.com', 'pw12')

    @patch('quiz_app.services.quiz_service.request_quiz_data')
    @patch('quiz_app.services.quiz_service.transcribe_audio')
    @patch('quiz_app.services.quiz_service.download_audio')
    def test_pipeline_stores_quiz_and_questions(
        self, download, transcribe, request_data
    ):
        """A successful run stores the quiz and its ten questions."""
        download.return_value = 'a.mp3'
        transcribe.return_value = 'Text'
        request_data.return_value = build_quiz_data()
        quiz = quiz_service.create_quiz_from_url(
            'https://youtu.be/abc123', self.user
        )
        self.assertEqual(quiz.video_url, VIDEO_URL)
        self.assertEqual(quiz.questions.count(), 10)

    def test_long_title_is_truncated(self):
        """Titles longer than the model field are shortened."""
        data = build_quiz_data()
        data['title'] = 'x' * 300
        quiz = quiz_service.save_quiz(self.user, VIDEO_URL, data)
        self.assertEqual(len(quiz.title), 255)

    def test_missing_title_gets_default(self):
        """A quiz without a title receives the default title."""
        data = build_quiz_data()
        data['title'] = ''
        quiz = quiz_service.save_quiz(self.user, VIDEO_URL, data)
        self.assertEqual(quiz.title, 'Neues Quiz')


class QuizApiTests(APITestCase):
    """Covers the quiz endpoints, owner access and partial updates."""

    def setUp(self):
        """Create two users with one quiz for the first user."""
        self.owner = User.objects.create_user('alice', 'a@example.com', 'pw12')
        self.other = User.objects.create_user('bob', 'b@example.com', 'pw12')
        self.quiz = Quiz.objects.create(
            owner=self.owner, video_url=VIDEO_URL, title='Alt'
        )
        QuizQuestion.objects.create(
            quiz=self.quiz,
            question_title='Frage',
            question_options=['A', 'B', 'C', 'D'],
            answer='A',
        )
        self.detail_url = f'/api/quizzes/{self.quiz.id}/'

    def test_anonymous_list_is_rejected(self):
        """Quiz endpoints require an authenticated user."""
        self.assertEqual(self.client.get(QUIZ_LIST_URL).status_code, 401)

    def test_list_only_contains_own_quizzes(self):
        """The list contains only quizzes of the requesting user."""
        self.client.force_authenticate(self.other)
        response = self.client.get(QUIZ_LIST_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_owner_can_read_detail_with_questions(self):
        """The owner sees the quiz with its questions and watch URL."""
        self.client.force_authenticate(self.owner)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['questions']), 1)
        self.assertEqual(response.data['video_url'], VIDEO_URL)

    def test_other_user_cannot_read_detail(self):
        """Another user receives 403 for someone else's quiz."""
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.detail_url).status_code, 403)

    def test_owner_can_patch_title(self):
        """PATCH updates the title and description of the quiz."""
        self.client.force_authenticate(self.owner)
        response = self.client.patch(self.detail_url, {'title': 'Neu'})
        self.assertEqual(response.status_code, 200)
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.title, 'Neu')

    def test_put_is_not_allowed(self):
        """PUT is not offered because the API uses PATCH for updates."""
        self.client.force_authenticate(self.owner)
        response = self.client.put(self.detail_url, {'title': 'x'})
        self.assertEqual(response.status_code, 405)

    def test_owner_can_delete_quiz(self):
        """The owner can delete the quiz and receives 204."""
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.delete(self.detail_url).status_code, 204)

    def test_non_youtube_url_is_rejected(self):
        """Creating a quiz from a non-YouTube URL returns 400."""
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            QUIZ_LIST_URL, {'url': 'https://vimeo.com/1'}
        )
        self.assertEqual(response.status_code, 400)

    @patch('quiz_app.api.views.create_quiz_from_url')
    def test_invalid_video_returns_400(self, create):
        """An InvalidVideoError from the pipeline returns 400."""
        create.side_effect = InvalidVideoError('kaputt')
        self.client.force_authenticate(self.owner)
        response = self.client.post(QUIZ_LIST_URL, {'url': VIDEO_URL})
        self.assertEqual(response.status_code, 400)

    @patch('quiz_app.api.views.create_quiz_from_url')
    def test_generation_error_returns_500(self, create):
        """A QuizGenerationError from the pipeline returns 500."""
        create.side_effect = QuizGenerationError('ki')
        self.client.force_authenticate(self.owner)
        response = self.client.post(QUIZ_LIST_URL, {'url': VIDEO_URL})
        self.assertEqual(response.status_code, 500)

    @patch('quiz_app.api.views.create_quiz_from_url')
    def test_successful_generation_returns_201(self, create):
        """A successful pipeline run returns 201 with the new quiz."""
        create.return_value = self.quiz
        self.client.force_authenticate(self.owner)
        response = self.client.post(QUIZ_LIST_URL, {'url': VIDEO_URL})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['id'], self.quiz.id)


class QuizAdminFormTests(TestCase):
    """Covers the admin validation that keeps the answer in the options."""

    def setUp(self):
        """Create a quiz to attach questions to."""
        owner = User.objects.create_user('alice', 'a@example.com', 'pw12')
        self.quiz = Quiz.objects.create(
            owner=owner, video_url=VIDEO_URL, title='Quiz'
        )

    def build_form(self, answer):
        """Return a question form with the given answer."""
        return QuizQuestionForm(
            data={
                'quiz': self.quiz.id,
                'question_title': 'Frage',
                'question_options': '["A", "B", "C", "D"]',
                'answer': answer,
            }
        )

    def test_answer_must_be_an_option(self):
        """A valid answer saves, an answer outside the options does not."""
        self.assertTrue(self.build_form('A').is_valid())
        form = self.build_form('Z')
        self.assertFalse(form.is_valid())
        self.assertIn('answer', form.errors)
