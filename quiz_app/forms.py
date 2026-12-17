"""Admin forms for quizzes and their questions."""

from django import forms

from quiz_app.models import QuizQuestion


class QuizQuestionForm(forms.ModelForm):
    """Ensures the correct answer is one of the offered options."""

    class Meta:
        model = QuizQuestion
        fields = ['quiz', 'question_title', 'question_options', 'answer']

    def clean(self):
        """Reject an answer that is not one of the question options."""
        cleaned_data = super().clean()
        options = cleaned_data.get('question_options') or []
        answer = cleaned_data.get('answer')
        if answer and answer not in options:
            self.add_error(
                'answer', 'Die Antwort muss eine der Optionen sein.'
            )
        return cleaned_data
