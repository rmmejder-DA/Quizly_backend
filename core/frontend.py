"""Serve the static Quizly frontend from the Django process."""

import mimetypes
from pathlib import Path

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.http import Http404
from django.views.static import serve

mimetypes.add_type('font/woff2', '.woff2', strict=True)
mimetypes.add_type('image/svg+xml', '.svg', strict=True)


def serve_frontend(request, path):
    """Return a frontend file, or the landing page for the site root.

    ``/api/`` and ``/admin/`` are registered before this catch-all, so they
    are never handled here. ``django.views.static.serve`` rejects paths that
    escape ``FRONTEND_DIR``.
    """
    if path in ('', '/'):
        path = 'index.html'
    document_root = Path(settings.FRONTEND_DIR)
    try:
        return serve(request, path, document_root=str(document_root))
    except SuspiciousFileOperation as exc:
        raise Http404('Invalid path') from exc
