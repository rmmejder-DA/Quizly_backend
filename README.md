# Quizzy Backend

Django-REST-Framework-Backend für Quizzy. Aus einem YouTube-Video wird per Audio-Download, Transkription (Whisper) und KI (Google Gemini) ein Quiz mit 10 Fragen und je 4 Antwortmöglichkeiten erstellt. Damit die Generierung auf der CPU kurz bleibt, werden nur die ersten drei Minuten des Videos heruntergeladen und mit dem Whisper-Modell `tiny` transkribiert.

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
GEMINI_MODEL=gemini-3.5-flash
WHISPER_MODEL=tiny
# nur bei HTTPS setzen
AUTH_COOKIE_SECURE=False
```

Die `.env` darf nicht ins Repository committet werden (ist in der `.gitignore` eingetragen).

## So startest du alles

Du brauchst zwei Fenster. Eins für das Backend. Eins für das Frontend. Beide müssen laufen. Dann erst den Browser öffnen.

Die Seite darf nur unter `127.0.0.1` geöffnet werden. Nicht unter `localhost`. Das Frontend ruft die API fest unter `http://127.0.0.1:8000/api/` auf. `localhost` und `127.0.0.1` sind für den Browser zwei verschiedene Häuser. Die Login-Kekse kommen dann nicht mit, und du wirst wieder zum Login geschickt.

### 1. Backend starten

Öffne PowerShell. Tippe diese Zeilen nacheinander. Warte, bis eine Zeile fertig ist.

```powershell
cd C:\Projekt\Quizzy_backend
.\.venv\Scripts\activate
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Fertig ist das Backend, wenn dort `Starting development server at http://127.0.0.1:8000/` steht. Dieses Fenster nicht schließen.

Das Admin-Panel ist freiwillig. Dafür in einem neuen Fenster, nach `activate`:

```powershell
python manage.py createsuperuser
```

### 2. Frontend starten

Öffne ein zweites PowerShell-Fenster. Tippe:

```powershell
cd C:\Projekt\Quizzy_frontend\project.Quizly
npx serve -l 3000 .
```

Fertig ist das Frontend, wenn dort eine lokale Adresse mit Port `3000` steht. Dieses Fenster auch nicht schließen.

Im Ordner liegt `serve.json` mit `"cleanUrls": false`. Das ist wichtig. Ohne diese Datei macht `serve` aus `quizoverview.html?id=5` die Adresse `/pages/quizoverview` und wirft die Zahl weg. Dann zeigt die Seite `undefined`.

### 3. Im Browser öffnen

Tippe genau diese Adresse in die Adresszeile:

```text
http://127.0.0.1:3000
```

Nicht `http://localhost:3000`.

Ein Quiz öffnest du nur so, mit `.html` und mit einer Zahl:

```text
http://127.0.0.1:3000/pages/quizoverview.html?id=1
```

`id=1` ist die Nummer des Quiz. Steht keine `?id=` in der Adresse, kennt die Seite kein Quiz. Dann sind Headline und Description `undefined`.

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
