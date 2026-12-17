"""Short-lived per-session downloads for Streamlit results."""
from collections import OrderedDict
import csv
from hashlib import sha256
from threading import Lock
from time import monotonic
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from api.accounts.routes import session_user
from src.spreadsheet_csv import spreadsheet_csv

router = APIRouter(tags=['Espace de travail'], include_in_schema=False)
MAX_FILE = 8 * 1024 * 1024
CAPACITY = 48 * 1024 * 1024
TTL = 600
TYPES = {'text/csv', 'application/json', 'text/markdown'}
lock = Lock()
files = OrderedDict()


def purge(now):
    while files and next(iter(files.values()))[0] <= now:
        files.popitem(last=False)


@router.post('/internal/exports')
async def store_export(request: Request, name: str, media: str, user=Depends(session_user)):
    if media not in TYPES or not name or len(name) > 120:
        raise HTTPException(422, 'Format d’export non valide.')
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > MAX_FILE:
            raise HTTPException(413, 'Export trop volumineux.')
    if media == 'text/csv':
        try:
            content = spreadsheet_csv(content).encode('utf-8')
        except (ValueError, csv.Error):
            raise HTTPException(422, 'Export CSV non valide.') from None
        if len(content) > MAX_FILE:
            raise HTTPException(413, 'Export trop volumineux.')
    digest = sha256(name.encode() + b'\0' + media.encode() + b'\0' + content).hexdigest()
    key = (user['session_id'], digest)
    stamp = monotonic()
    with lock:
        purge(stamp)
        files.pop(key, None)
        files[key] = (stamp + TTL, name, media, bytes(content))
        while sum(len(value[3]) for value in files.values()) > CAPACITY:
            files.popitem(last=False)
    return {'path': f'/auth/exports/{digest}'}


@router.get('/auth/exports/{digest}')
def get_export(digest: str, user=Depends(session_user)):
    with lock:
        purge(monotonic())
        file = files.get((user['session_id'], digest))
    if not file:
        raise HTTPException(404, 'Export expiré ou introuvable. Revenez à l’espace de travail.')
    _, name, media, content = file
    return Response(content, media_type=media, headers={
        'Content-Disposition': "attachment; filename*=UTF-8''" + quote(name, safe=''),
        'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
    })
