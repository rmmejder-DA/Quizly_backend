# Quizzy Backend

Django-REST-Framework-Backend für Quizzy. Aus einem YouTube-Video wird per Audio-Download, Transkription (Whisper) und KI (Google Gemini) ein Quiz mit 10 Fragen und je 4 Antwortmöglichkeiten erstellt.

## Voraussetzungen

- Python 3.12 oder neuer
- **FFmpeg muss global installiert und im `PATH` verfügbar sein.** yt-dlp und Whisper benötigen es zum Konvertieren der Audiodateien. Prüfen mit `ffmpeg -version`.
- Ein Google-Gemini-API-Key

## Installation

```powershell
cd C:\Projekt\Quizzy_backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Konfiguration

Im Projektordner eine Datei `.env` anlegen:

```env
GEMINI_API_KEY=dein-gemini-api-key
# optional
DJANGO_SECRET_KEY=ein-langer-zufaelliger-string
DJANGO_DEBUG=True
GEMINI_MODEL=gemini-2.5-flash
WHISPER_MODEL=base
# nur bei HTTPS setzen
AUTH_COOKIE_SECURE=False
```

Die `.env` darf nicht ins Repository committet werden (ist in der `.gitignore` eingetragen).

## Starten

```powershell
python manage.py migrate
python manage.py createsuperuser   # optional, für das Admin-Panel
python manage.py runserver localhost:8000
```

Frontend und Backend laufen beide auf `localhost`. Das Frontend spricht die API unter `http://localhost:8000/api/` an (siehe `API_BASE_URL` in `config.js`). Die Auth-Cookies sind mit `SameSite=Lax` gesetzt. Browser speichern Cookies pro Host, daher muss die API auf demselben Host wie das Frontend laufen (`localhost`, nicht `127.0.0.1`). CORS erlaubt Anfragen von `localhost` und `127.0.0.1` mit beliebigem Port.

## Endpoints

Alle Endpoints liegen unter `/api/`. Die Authentifizierung läuft über die HTTP-only-Cookies `access_token` und `refresh_token`.

| Methode | Pfad | Beschreibung | Auth |
|---|---|---|---|
| POST | `/api/register/` | Registrierung (`username`, `email`, `password`, `confirmed_password`) | nein |
| POST | `/api/login/` | Login (`username`, `password`), setzt Cookies | nein |
| POST | `/api/logout/` | Logout, invalidiert alle Tokens des Users | ja |
| POST | `/api/token/refresh/` | Erneuert das Access-Cookie über das Refresh-Cookie | nein |
| GET | `/api/quizzes/` | Eigene Quizze auflisten | ja |
| POST | `/api/quizzes/` | Quiz aus YouTube-URL erstellen (`url`) | ja |
| GET | `/api/quizzes/<id>/` | Quiz mit Fragen abrufen | ja, nur Besitzer |
| PATCH | `/api/quizzes/<id>/` | `title` und `description` ändern | ja, nur Besitzer |
| DELETE | `/api/quizzes/<id>/` | Quiz löschen | ja, nur Besitzer |

PUT ist bewusst nicht erlaubt, die API sieht nur PATCH vor.

Fehlerfälle beim Erstellen: ungültige YouTube-URL oder Download-Fehler liefern 400. Fehler bei der KI-Antwort liefern 500.

## Admin

Unter `/admin/` lassen sich Quizze und deren Fragen bearbeiten. Fragen werden direkt im Quiz als Inline-Formular gepflegt. Die Antwort muss exakt einer der Optionen entsprechen.

## Tests

```powershell
python manage.py test accounts quizzes
```
