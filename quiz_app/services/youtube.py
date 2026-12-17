"""YouTube URL handling and short audio extraction with yt-dlp.

FFmpeg must be installed globally, yt-dlp uses it to convert to MP3.
"""

from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yt_dlp

from quiz_app.services.errors import InvalidVideoError

YOUTUBE_HOSTS = {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'}
MAX_AUDIO_SECONDS = 180


def is_youtube_url(url):
    """Return True if the URL points to a YouTube host."""
    return urlparse(url).hostname in YOUTUBE_HOSTS


def youtube_video_id(url):
    """Return the video id from a watch, short, embed or youtu.be URL."""
    parsed = urlparse(url)
    query_id = parse_qs(parsed.query).get('v', [None])[0]
    if query_id:
        return query_id
    parts = [part for part in parsed.path.split('/') if part]
    if parsed.hostname == 'youtu.be' and parts:
        return parts[0]
    if parts and parts[0] in {'shorts', 'embed', 'live'} and len(parts) > 1:
        return parts[1]
    return None


def canonical_youtube_url(url):
    """Return a watch URL, which the frontend embed code can read."""
    video_id = youtube_video_id(url)
    if not video_id:
        return url
    return f'https://www.youtube.com/watch?v={video_id}'


def build_download_options(target_dir):
    """Return the yt-dlp options that extract a short audio clip as MP3."""
    return {
        'format': 'bestaudio/best',
        'noplaylist': True,
        'quiet': True,
        'outtmpl': str(Path(target_dir) / '%(id)s.%(ext)s'),
        'download_ranges': yt_dlp.utils.download_range_func(
            None, [(0, MAX_AUDIO_SECONDS)]
        ),
        'force_keyframes_at_cuts': True,
        'postprocessors': [
            {'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3'}
        ],
    }


def find_mp3_file(target_dir):
    """Return the first MP3 file in target_dir or raise InvalidVideoError."""
    audio_files = list(Path(target_dir).glob('*.mp3'))
    if not audio_files:
        raise InvalidVideoError('Das Audio konnte nicht erzeugt werden.')
    return audio_files[0]


def download_audio(video_url, target_dir):
    """Download the audio track of a YouTube video as MP3 into target_dir."""
    options = build_download_options(target_dir)
    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            downloader.download([video_url])
    except yt_dlp.utils.DownloadError as error:
        raise InvalidVideoError(
            'Das Video konnte nicht geladen werden.'
        ) from error
    return find_mp3_file(target_dir)
