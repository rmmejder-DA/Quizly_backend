# Quizzy Backend

A Django REST Framework backend that transforms YouTube videos into interactive quizzes. The service downloads audio from a YouTube video, transcribes it using Whisper, and leverages Google Gemini AI to generate a quiz with 10 questions and 4 multiple-choice answers each. To optimize CPU usage, only the first 3 minutes of the video are downloaded and transcribed using the `tiny` Whisper model.

## 📋 Requirements

- Python 3.12 or newer
- **FFmpeg must be installed globally and available in `PATH`.** Both yt-dlp and Whisper need it for audio conversion. Verify with `ffmpeg -version`.
- Google Gemini API key

## 🚀 Setup

```powershell
cd C:\Projekt\Quizzy_backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## ⚙️ Configuration

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your-gemini-api-key
# Optional settings
DJANGO_SECRET_KEY=a-long-random-string
DJANGO_DEBUG=True
GEMINI_MODEL=gemini-3.5-flash
WHISPER_MODEL=tiny
# Only set for HTTPS
AUTH_COOKIE_SECURE=False
```

The `.env` file is in `.gitignore` and should never be committed.

## 🎯 Getting Started

You need **two separate terminal windows**: one for the backend, one for the frontend. Both must be running before opening your browser.

> ⚠️ **Important:** Always use `127.0.0.1` in your browser, never `localhost`. The frontend hardcodes `http://127.0.0.1:8000/api/` for API calls. For security, browsers treat `localhost` and `127.0.0.1` as different hosts, so authentication cookies won't be sent if you switch between them.

### Step 1: Start the Backend

Open PowerShell and run:

```powershell
cd C:\Projekt\Quizzy_backend
.\.venv\Scripts\activate
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

✅ The backend is ready when you see: `Starting development server at http://127.0.0.1:8000/`

**Keep this window open.** Don't close it.

**Optional—Create Admin User:**

If you want to access `/admin/`, open a new PowerShell window and run:

```powershell
cd C:\Projekt\Quizzy_backend
.\.venv\Scripts\activate
python manage.py createsuperuser
```

### Step 2: Start the Frontend

> 📝 **Note:** The frontend source code lives in `C:\Projekt\Quizzy_frontend\project.Quizly`, but this repository includes helper files for easy startup.

Open a new PowerShell window:

```powershell
cd C:\Projekt\Quizzy_frontend\project.Quizly
.\start.ps1
```

**First time setup:** Copy the helper files from this backend repo to the frontend directory:

```powershell
Copy-Item C:\Projekt\Quizzy_backend\frontend\serve.json -Destination C:\Projekt\Quizzy_frontend\project.Quizly\
Copy-Item C:\Projekt\Quizzy_backend\frontend\start.ps1 -Destination C:\Projekt\Quizzy_frontend\project.Quizly\
```

✅ The frontend is ready when you see: `http://127.0.0.1:3000`

**Keep this window open.** Don't close it.

> ⚠️ **Important:** Always run `start.ps1` **inside** the frontend directory, not from a parent folder. Otherwise, you'll see a directory listing instead of the app.

### Step 3: Open in Browser

Navigate to:

```
http://127.0.0.1:3000
```

Access a quiz with its ID in the URL:

```
http://127.0.0.1:3000/pages/quizoverview.html?id=1
```

---

## 📡 API Endpoints

All endpoints are under `/api/`. Authentication uses HTTP-only cookies: `access_token` and `refresh_token`.

| Method | Path | Description | Requires Auth |
|--------|------|-------------|---------------|
| POST | `/api/register/` | Register new user (`username`, `email`, `password`, `confirmed_password`) | ❌ |
| POST | `/api/login/` | Login and set cookies (`username`, `password`) | ❌ |
| POST | `/api/logout/` | Invalidate all user tokens | ✅ |
| POST | `/api/token/refresh/` | Refresh access token using refresh token | ❌ |
| GET | `/api/quizzes/` | List user's quizzes | ✅ |
| POST | `/api/quizzes/` | Create quiz from YouTube URL (`url`) | ✅ |
| GET | `/api/quizzes/<id>/` | Retrieve quiz and questions | ✅ Owner only |
| PATCH | `/api/quizzes/<id>/` | Update title and description | ✅ Owner only |
| DELETE | `/api/quizzes/<id>/` | Delete quiz | ✅ Owner only |

**Note:** PUT requests are intentionally not supported; use PATCH instead.

**Error Handling:**
- Invalid YouTube URL or download failure: `400 Bad Request`
- AI generation failure: `500 Internal Server Error`

---

## 🔐 Admin Panel

Access the admin interface at `/admin/` to manage quizzes and questions. Questions are edited inline within their quiz. The correct answer must match one of the provided options exactly.

---

## ✅ Testing

```powershell
python manage.py test accounts quizzes
```

For detailed API testing with status codes, see `postman/` directory for the Postman collection and documentation.

---

## 📂 Frontend Helper Files

This backend repository includes configuration files to help set up the frontend development environment:

- `frontend/serve.json` – Configuration for the `serve` package (preserves query parameters)
- `frontend/start.ps1` – PowerShell script to start the frontend dev server

These files should be copied to the frontend directory before running the frontend. They are not part of the actual frontend project.
