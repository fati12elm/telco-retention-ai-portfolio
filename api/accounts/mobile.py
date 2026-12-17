"""Mobile access to validated data, using the existing account session."""
import csv
from io import BytesIO
import json
import os
from pathlib import Path
from urllib.request import urlopen

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from api.accounts.routes import WRITE, session_user
from src.customer_csv import LOT_LIMIT, read_lot
from src.customer_schema import BatchCustomer
from src.spreadsheet_csv import spreadsheet_csv

router = APIRouter(prefix='/v1/mobile/data', tags=['Mobile'])


def report(path):
    return Path(os.getenv('MOBILE_REPORTS_DIR', 'reports')) / path


def load_report(path):
    try:
        return json.loads(report(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def demo_path():
    selected = sorted(report('').glob('????-??/demo_batch.csv'), reverse=True)
    if not selected:
        raise HTTPException(404, 'Aucun lot IBM de démonstration disponible.')
    return selected[0]


def business_writer(user=Depends(session_user)):
    if user['role'] not in ('standard', 'admin'):
        raise HTTPException(403, 'Ce compte dispose d’un accès métier en lecture seule.')
    return user


async def bounded_body(request):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > LOT_LIMIT:
            raise HTTPException(413, 'Fichier trop volumineux (8 Mio maximum).')
        raw.extend(chunk)
    return raw


@router.get('/catalog', dependencies=[Depends(session_user)])
def catalog(request: Request):
    return {
        'schema': BatchCustomer.model_json_schema()['properties'],
        'campaign_defaults': request.app.state.bundle['campaign_config'],
    }


@router.get('/demo', dependencies=[Depends(business_writer)])
def demo():
    path = demo_path()
    return {'month': path.parent.name, 'source': 'Démonstration IBM', 'customers': read_lot(path).to_dict('records')}


def parse_customers(raw):
    return read_lot(BytesIO(raw)).to_dict('records')


@router.post('/csv', dependencies=[*WRITE, Depends(business_writer)])
async def upload(request: Request):
    raw = await bounded_body(request)
    try:
        return {'customers': await run_in_threadpool(parse_customers, raw)}
    except (OSError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from None


@router.post('/spreadsheet', dependencies=[*WRITE, Depends(session_user)])
async def download(request: Request):
    raw = await bounded_body(request)
    try:
        content = await run_in_threadpool(spreadsheet_csv, raw)
    except (csv.Error, ValueError):
        raise HTTPException(422, 'Export CSV non valide.') from None
    if len(content.encode('utf-8')) > LOT_LIMIT:
        raise HTTPException(413, 'Export trop volumineux.')
    return Response(content, media_type='text/csv', headers={'Cache-Control': 'no-store'})


def connector(env, path):
    base = os.getenv(env)
    if base:
        try:
            with urlopen(base.rstrip('/') + path, timeout=1.5) as response:
                return json.load(response)
        except (OSError, ValueError):
            return None


@router.get('/operations', dependencies=[Depends(session_user)])
def operations():
    prefect_ok = connector('MOBILE_PREFECT_URL', '/health')
    node = connector('MOBILE_NODE_RED_URL', '/telco/events')
    node = node if isinstance(node, dict) else {}
    last = node.get('last_run') or {}
    events = [{k: event.get(k) for k in ('event', 'time', 'reason', 'version')}
              for event in node.get('events', []) if isinstance(event, dict)]
    return {'prefect_available': prefect_ok is True, 'node_red_available': bool(node),
            'last_workflow_state': last.get('state'), 'incidents': events,
            'latency': load_report('final-hardened-http-latency.json'),
            'historical_reports': os.getenv('TELCO_CLOUD') == '1'}


@router.get('/performance', dependencies=[Depends(session_user)])
def performance():
    data = load_report('phase4/performance-data.json') or {}
    xai = load_report('phase5/xai-data.json') or {}
    test = data.get('production_test') or {}
    public = {key: test.get(key) for key in ('model', 'version', 'test_rows', 'metrics', 'confusion_matrix')}
    return {'comparison': data.get('validation_models'), 'test': public if test else None,
            'permutation': xai.get('permutation'), 'fairness': xai.get('fairness')}


XAI_FILES = {
    'permutation': 'permutation.png', 'shap': 'shap_summary.png', 'shap-importance': 'shap_importance.png',
    'shap-local': 'shap_waterfall.png', 'lime': 'lime_local.png', 'lime-stability': 'lime_stabilite.png',
    'pdp': 'pdp.png', 'fairness': 'equite_groupes.png', 'model-card': 'MODEL_CARD.md',
}


@router.get('/explanations/{kind}', dependencies=[Depends(session_user)])
def explanation(kind: str):
    name = XAI_FILES.get(kind)
    if not name or not (path := report('phase5') / name).is_file():
        raise HTTPException(404, 'Rapport non disponible.')
    return FileResponse(path, media_type='text/plain; charset=utf-8' if kind == 'model-card' else 'image/png',
                        headers={'Cache-Control': 'no-store'})


@router.get('/template', dependencies=[Depends(session_user)])
def template():
    return FileResponse(Path(__file__).resolve().parents[2] / 'examples/csv/clients_test_valides.csv',
                        filename='modele_clients.csv', media_type='text/csv')


@router.get('/google')
def google_availability():
    return {'enabled': bool(os.getenv('AUTH_MOBILE_GOOGLE_CLIENT_ID') and os.getenv('AUTH_MOBILE_GOOGLE_CLIENT_SECRET'))}
