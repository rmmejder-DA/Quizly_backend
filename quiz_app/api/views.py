"""API views for listing, generating, reading and editing quizzes."""

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from quiz_app.api.permissions import IsQuizOwner
from quiz_app.api.serializers import QuizCreateSerializer, QuizSerializer
from quiz_app.models import Quiz
from quiz_app.services.errors import InvalidVideoError, QuizGenerationError
from quiz_app.services.quiz_service import create_quiz_from_url


class QuizListCreateView(generics.ListCreateAPIView):
    """List the user's quizzes or generate a new quiz from a YouTube URL."""

    serializer_class = QuizSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return only the quizzes that belong to the requesting user."""
        return Quiz.objects.filter(owner=self.request.user).prefetch_related(
            'questions'
        )

    def create(self, request, *args, **kwargs):
        """Run the AI pipeline for the given URL and return the stored quiz."""
        input_serializer = QuizCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        try:
            quiz = create_quiz_from_url(
                input_serializer.validated_data['url'], request.user
            )
        except InvalidVideoError as error:
            return Response(
                {'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST
            )
        except QuizGenerationError as error:
            return Response(
                {'detail': str(error)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return Response(
            QuizSerializer(quiz).data, status=status.HTTP_201_CREATED
        )


class QuizDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Read, partially update or delete one of the user's quizzes."""

    serializer_class = QuizSerializer
    queryset = Quiz.objects.prefetch_related('questions')
    permission_classes = [IsAuthenticated, IsQuizOwner]
    # The API documents PATCH for partial updates, so PUT is not allowed.
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']
