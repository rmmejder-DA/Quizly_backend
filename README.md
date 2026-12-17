# Quizly Backend

Quizly is a Django REST API that turns a YouTube video into a 10-question quiz.
The pipeline downloads the audio with **yt-dlp**, transcribes it locally with
**OpenAI Whisper**, and generates the questions with **Google Gemini Flash**.
Authentication uses JWT tokens stored in HTTP-only cookies.

The Django project also serves the frontend, so the whole application runs from one server.

## Requirements

- Python 3.11 or newer
- **FFmpeg installed globally** and available on the `PATH`. Whisper needs it to read audio files.
  - Windows: `winget install Gyan.FFmpeg`, then restart the terminal.
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`
- A Gemini API key from Google AI Studio (the Flash model is free to use)

## Setup

### 1. Clone the repository

```powershell
git clone https://github.com/rmmejder-DA/Quizly_backend.git
cd Quizly_backend
```

### 2. Install FFmpeg

FFmpeg is a system tool and is not installed by `pip`. Install it first (see Requirements) and check it:

```powershell
ffmpeg -version
```

### 3. Create a virtual environment and install the Python packages

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

The packages include `openai-whisper`, which downloads its model on first use, and `yt-dlp`.
Installing `openai-whisper` also needs PyTorch, so the first install can take several minutes.

### 4. Frontend (optional, for the full app)

The frontend is a separate repository and is not part of this project. To serve it from this
server, clone it next to this folder and make sure `FRONTEND_DIR` in `core/settings.py` points
to its folder. Without it, the API still works at `http://127.0.0.1:8000/api/`.

Create a `.env` file in the project root:

```env
SECRET_KEY=change-me
DEBUG=True
GEMINI_API_KEY=your-gemini-api-key
```

Then create the database and start the server:

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

Open <http://127.0.0.1:8000/> in the browser. Always use `127.0.0.1`, not `localhost`,
because the frontend calls `http://127.0.0.1:8000/api/`.

### Database note

The apps were renamed (`accounts` → `auth_app`, `quizzes` → `quiz_app`). If you have an
old local `db.sqlite3`, delete it and run `python manage.py migrate` again. The database
is not stored in Git.

## Project structure

```
core/          Project settings, root URL routing, frontend serving
auth_app/      Registration, login, logout, token refresh (api/ folder)
quiz_app/      Quiz models, admin, quiz API and pipeline (api/ and services/ folders)
```

- `auth_app/api/` and `quiz_app/api/` contain `serializers.py`, `views.py`, `urls.py`, and the permission and authentication classes.
- `quiz_app/services/` contains the pipeline: `youtube.py` (yt-dlp), `transcription.py` (Whisper), `gemini.py` (Gemini), `quiz_service.py` (orchestration) and `errors.py`.

## API

All endpoints are under `/api/`.

| Method | Endpoint | Description | Auth |
|---|---|---|---|
| POST | `/api/register/` | Create a user | No |
| POST | `/api/login/` | Log in, sets `access_token` and `refresh_token` cookies | No |
| POST | `/api/logout/` | Blacklist refresh token, delete cookies | Cookie |
| POST | `/api/token/refresh/` | Issue a new access token from the refresh cookie | Cookie |
| GET | `/api/quizzes/` | List the user's quizzes | Cookie |
| POST | `/api/quizzes/` | Create a quiz from a YouTube URL (`{"url": "..."}`) | Cookie |
| GET / PATCH / DELETE | `/api/quizzes/<id>/` | Read, update title/description, or delete a quiz | Cookie (owner only) |

Status codes: `201` created, `204` no content, `400` validation error, `401` not logged in,
`403` not the owner, `404` not found.

Authentication: JWT in HTTP-only cookies. `access_token` lasts 15 minutes, `refresh_token` lasts 7 days.
Login errors use a generic message for security.

Note: `login/`, `logout/`, `register/` and `token/refresh/` are action-named. They are kept
because the frontend calls these exact paths.

## Admin

Open <http://127.0.0.1:8000/admin/> with the superuser account. Quizzes and their
questions can be edited there. Each question checks that the correct answer is one of its options.

## Tests and coverage

```powershell
python manage.py test auth_app quiz_app core
python -m coverage run --source=auth_app,quiz_app,core --omit=*/migrations/*,*/tests.py manage.py test auth_app quiz_app core
python -m coverage report -m
```

The tests mock yt-dlp, Whisper and Gemini, so they do not need FFmpeg, network access or an API key.

## Frontend requirements (not part of this repository)

The frontend is served from the sibling folder configured in `core/settings.py` (`FRONTEND_DIR`).
It must keep the API base URL `http://127.0.0.1:8000/api/`. Its pages are the login, the
registration, the dashboard with the YouTube URL input, the quiz detail, the quiz play view,
and the result view. Legal pages (imprint and privacy policy) are linked in the footer and must
be updated with the operator's data.

## Open checklist items

- Rename the action-named endpoints (`login/`, `logout/`, `register/`, `token/refresh/`) to resource style. This also requires a frontend change.
- Run the real pipeline (FFmpeg, yt-dlp, Whisper, Gemini) end to end. Only mocked tests have run so far.
- Frontend-only checklist items cannot be verified in this repository.
