import asyncio
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import compare_digest
from threading import Lock
from typing import Annotated, Literal
import logging, os, time, uuid
import joblib
import pandas as pd
from fastapi import Body, FastAPI, Depends, HTTPException, Request, Security
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, ConfigDict
from src.customer_schema import Customer, BatchCustomer
from src.common import predict_proba, load_json
from src.explain import local_explanation
from src.campaign import campaign

from api.docs_ui import register_docs
from api.documentation import (
    AUTH_ERRORS, CUSTOMER, LOT, PREDICTION_EXAMPLE, SCORES_EXAMPLE, SETTINGS, TAGS,
    VALIDATION, documented_error, example_response,
)

log=logging.getLogger('uvicorn.error'); key_header=APIKeyHeader(name='X-API-Key',auto_error=False,
    description='Dans Swagger, cliquez sur Authorize et saisissez uniquement la valeur de votre clé locale.')

class CampaignSettings(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False, strict=True)
    budget_mad: float = Field(ge=0, le=1_000_000_000, description='Budget maximal des offres en MAD.')
    offer_cost_mad: float = Field(ge=0.01, le=1_000_000, description='Coût unitaire de l’offre en MAD.')
    margin_per_month_mad: float = Field(ge=0, le=1_000_000, description='Marge mensuelle supposée par client en MAD.')
    months: int = Field(ge=1, le=120, description='Horizon de calcul en mois.')
    assumed_retention_effect: float = Field(ge=0, le=1, description='Hypothèse d’efficacité sur une échelle de 0 à 1, sans mesure causale.')


class BatchRequest(BaseModel):
    customers: list[BatchCustomer]=Field(min_length=1,max_length=10000)

class CampaignRequest(BatchRequest):
    settings: CampaignSettings


class HealthResponse(BaseModel):
    status: Literal['ok']
    model_loaded: bool
    model_version: str


class ModelInfoResponse(BaseModel):
    model_name: str
    model_version: str
    threshold: float = Field(description='Seuil de décision sur une échelle de 0 à 1.')
    validation_metrics: dict[str, float]


class Factor(BaseModel):
    feature: str
    delta_probability: float = Field(description='Score observé moins le score avec la valeur de référence. Écart non causal.')
    reference: str | int | float


class PredictionResponse(BaseModel):
    risk: float = Field(description='Probabilité estimée de résiliation sur une échelle de 0 à 1.')
    high_risk: bool
    threshold: float = Field(description='Seuil de décision sur une échelle de 0 à 1.')
    model_version: str
    request_id: str
    latency_ms: float = Field(description='Temps de calcul serveur de la prédiction et de ses explications, en millisecondes.')
    explanations: list[Factor]


class CustomerScore(BaseModel):
    customerID: str
    risk: float = Field(description='Probabilité estimée de résiliation sur une échelle de 0 à 1.')


class BatchScores(BaseModel):
    model_version: str
    threshold: float = Field(description='Seuil de décision sur une échelle de 0 à 1.')
    customers: list[CustomerScore]


class Target(CustomerScore):
    expected_net_gain_mad: float = Field(description='Gain net estimé, en MAD, sous les hypothèses de campagne.')
    offer_cost_mad: float
    model_version: str


class Sensitivity(BaseModel):
    assumed_retention_effect: float
    expected_net_gain_same_targets_mad: float


class CampaignSummary(BaseModel):
    model_version: str
    total_customers: int
    targeted: int
    total_offer_cost_mad: float
    expected_net_gain_mad: float
    assumptions: CampaignSettings
    sensitivity: list[Sensitivity]
    warning: str


class BatchTargeting(BaseModel):
    summary: CampaignSummary
    targeting: list[Target]


class CampaignResult(BatchScores, BatchTargeting):
    pass


class DriftFeature(BaseModel):
    feature: str
    metric: Literal['PSI', 'TVD']
    score: float
    threshold: float
    alert: bool


class MonitoringReport(BaseModel):
    model_version: str
    rows: int
    alert: bool
    features: list[DriftFeature]
    action: str
    min_recommended_rows: int
    small_sample_warning: bool
    simulated: bool | None = None
    stale: bool


def create_app(model_path=None, api_key=None, monitor_path=None, *, rate_limit=None, accounts=None):
    requests = deque()
    rate_lock = Lock()
    limit = rate_limit if rate_limit is not None else int(os.getenv('CHURN_REQUESTS_PER_MINUTE', '600'))
    if limit < 0:
        raise ValueError('CHURN_REQUESTS_PER_MINUTE doit être positif ou nul.')
    @asynccontextmanager
    async def lifespan(app):
        app.state.cloud_writes = asyncio.Lock() if os.getenv('TELCO_CLOUD') == '1' else None
        key=api_key or os.getenv('CHURN_API_KEY'); path=Path(model_path or os.getenv('CHURN_MODEL_PATH','artifacts/active.joblib'))
        if not key or key=='CHANGE-ME-LOCAL-ONLY': raise RuntimeError('Définir une clé CHURN_API_KEY non par défaut.')
        app.state.key = key
        app.state.bundle = joblib.load(path)
        owned_engine = None
        if accounts is not None:
            app.state.accounts = accounts
        elif os.getenv('TELCO_ACCOUNTS') == '1':
            from api.accounts.mail import validate_mail_configuration
            from api.accounts.routes import configured_origin
            from api.accounts.service import Accounts
            configured_origin()
            validate_mail_configuration()
            from api.accounts.store import make_engine
            owned_engine = make_engine()
            app.state.accounts = Accounts(owned_engine, os.environ['AUTH_OTP_SECRET'])
        try:
            yield
        finally:
            if owned_engine is not None:
                owned_engine.dispose()
    app = FastAPI(title='Telco Churn API', version='1.0.0', lifespan=lifespan, docs_url=None, redoc_url=None,
                  openapi_tags=TAGS, description=(
                      'API de TELCO RETENTION AI pour le scoring de résiliation et la simulation de fidélisation. '
                      'Pour les opérations protégées, utilisez **Authorize** dans Swagger avec la clé locale. '
                      'Les scores sont des probabilités de 0 à 1. Les gains sont des estimations sous hypothèses.'
                  ))

    register_docs(app)
    if accounts is not None or os.getenv('TELCO_ACCOUNTS') == '1':
        from sqlalchemy.exc import SQLAlchemyError
        from api.accounts.routes import router, admin_router
        from api.accounts.portal import portal
        from api.accounts.oidc import router as oidc_router
        from api.accounts.exports import router as export_router
        app.include_router(export_router)
        app.include_router(router)
        app.include_router(admin_router)
        app.include_router(portal)
        app.include_router(oidc_router)
        from api.accounts.mobile_google import router as mobile_router
        app.include_router(mobile_router)
        from branding import ROOT as brand_root
        from fastapi.responses import FileResponse

        @app.get('/compte-assets/logo.svg', include_in_schema=False)
        def account_logo():
            return FileResponse(brand_root / 'logo.svg', media_type='image/svg+xml')

        app.mount('/compte-assets', StaticFiles(directory=Path(__file__).with_name('account_assets')))

        @app.exception_handler(SQLAlchemyError)
        async def database_unavailable(_request, _error):
            log.error('Base de comptes indisponible.')
            return JSONResponse({'detail': 'Service de comptes indisponible.'}, status_code=503)

    app.mount('/api-doc-assets', StaticFiles(directory=Path(__file__).with_name('static')), name='api-doc-assets')

    validation = documented_error('Requête JSON invalide ou champs non conformes.', VALIDATION)
    lot_validation = documented_error('Requête invalide ou identifiants dupliqués.', VALIDATION)
    lot_validation['content']['application/json']['examples'] = {
        'validation': {'value': VALIDATION},
        'duplication': {'value': {'detail': 'Les identifiants clients doivent être uniques.'}},
    }
    del lot_validation['content']['application/json']['example']
    batch_validation = documented_error('Requête invalide ou identifiants dupliqués.', VALIDATION)
    batch_validation['content']['application/json'] = {'examples': {
        **lot_validation['content']['application/json']['examples'],
        'duplication': {'value': {'detail': 'customerID unique requis'}},
    }}

    @app.middleware('http')
    async def identify_request(request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        started = time.perf_counter()
        writes = getattr(request.app.state, 'cloud_writes', None)
        if writes is not None and request.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
            try:
                await asyncio.wait_for(writes.acquire(), timeout=5)
            except TimeoutError:
                response = JSONResponse({'detail': 'Service occupé. Réessayez dans quelques instants.'},
                                        status_code=503, headers={'Retry-After': '5'})
            else:
                try:
                    response = await call_next(request)
                finally:
                    writes.release()
        else:
            response = await call_next(request)
        response.headers['X-Request-ID'] = request.state.request_id
        route = request.scope.get('route')
        log.info('request_id=%s method=%s route=%s status=%s duration_ms=%.2f',
                 request.state.request_id, request.method, getattr(route, 'path', '<non-routé>'),
                 response.status_code, (time.perf_counter() - started) * 1000)
        return response

    @app.exception_handler(RequestValidationError)
    async def validate_error(request: Request, exc: RequestValidationError):
        fields = [{'loc': error['loc'], 'type': error['type']} for error in exc.errors()]
        return JSONResponse({'detail': fields, 'request_id': request.state.request_id}, status_code=422)

    def auth(request: Request, key=Security(key_header)):
        if not key or not compare_digest(key.encode('utf-8'), app.state.key.encode('utf-8')):
            if getattr(app.state, 'accounts', None) is None or key:
                raise HTTPException(401, 'Clé API invalide ou manquante')
            from api.accounts.routes import session_user
            user = session_user(request, request.cookies.get('telco_session'))
            request.state.account_role = user['role']
            if request.method == 'POST':
                if user['role'] not in ('admin', 'standard'):
                    raise HTTPException(403, 'Ce compte dispose d’un accès métier en lecture seule.')
                if request.headers.get('origin') not in (None, os.getenv('AUTH_ORIGIN', 'http://127.0.0.1:8501')):
                    raise HTTPException(403, 'Origine de la requête refusée.')
                account = app.state.accounts
                account.quota('scoring', request.client.host if request.client else 'unknown',
                              user['id'], address_limit=60, ip_limit=600, seconds=60)

        if limit:
            with rate_lock:
                now = time.monotonic()
                while requests and now - requests[0] >= 60:
                    requests.popleft()
                if len(requests) >= limit:
                    retry = max(1, int(61 - (now - requests[0])))
                    raise HTTPException(429, 'Limite de requêtes atteinte.', headers={'Retry-After': str(retry)})
                requests.append(now)

    @app.get('/health', response_model=HealthResponse, tags=['Santé'], summary='Vérifier la disponibilité du modèle',
             responses={200: example_response({'status': 'ok', 'model_loaded': True, 'model_version': '2'})})
    def health(): return {'status':'ok','model_loaded':True,'model_version':app.state.bundle['version']}
    @app.get('/v1/model-info', response_model=ModelInfoResponse, dependencies=[Depends(auth)],
             tags=['Modèle'], summary='Consulter le modèle actif et ses métriques de validation', responses=AUTH_ERRORS)
    def info():
        b=app.state.bundle; return {'model_name':b['name'],'model_version':b['version'],'threshold':b['threshold'],'validation_metrics':b['validation_metrics']}
    @app.post('/v1/predict', response_model=PredictionResponse, dependencies=[Depends(auth)], tags=['Prédiction'],
              summary='Évaluer le risque d’un client',
              responses={**AUTH_ERRORS, 422: validation, 200: example_response(PREDICTION_EXAMPLE)},
              description='La décision est positive lorsque le score atteint le seuil. Les facteurs locaux comparent '
                          'chaque variable à une valeur de référence.')
    def predict(customer: Annotated[Customer, Body(examples=[CUSTOMER])], request: Request):
        start=time.perf_counter(); b=app.state.bundle; row=customer.model_dump(); p=float(predict_proba(b,pd.DataFrame([row]))[0]); request_id=request.state.request_id; factors=local_explanation(b,row); latency=(time.perf_counter()-start)*1000
        log.info('prediction id=%s model=%s latency_ms=%.2f',request_id,b['version'],latency)
        return {'risk':p,'high_risk':bool(p>=b['threshold']),'threshold':b['threshold'],'model_version':b['version'],'request_id':request_id,'latency_ms':latency,'explanations':factors}
    @app.post('/v1/batch', dependencies=[Depends(auth)], tags=['Traitement par lot'],
              summary='Générer un ciblage avec les hypothèses par défaut', responses={**AUTH_ERRORS, 422: batch_validation, 200: {'model': BatchTargeting}})
    def batch(req: Annotated[BatchRequest, Body(examples=[{'customers': LOT}])]):
        b=app.state.bundle
        try: selected,summary=campaign(b,pd.DataFrame([r.model_dump() for r in req.customers]))
        except ValueError as exc: raise HTTPException(422,str(exc)) from exc
        return {'summary':summary,'targeting':selected.to_dict(orient='records')}
    @app.post('/v1/score-batch', response_model=BatchScores, dependencies=[Depends(auth)], tags=['Traitement par lot'],
              summary='Calculer les scores de tous les clients du lot',
              responses={**AUTH_ERRORS, 422: lot_validation, 200: example_response(SCORES_EXAMPLE)},
              description='Les scores sont renvoyés dans l’ordre des entrées. Chaque identifiant doit être unique.')
    def score_batch(req: Annotated[BatchRequest, Body(examples=[{'customers': LOT}])]):
        bundle = app.state.bundle
        customers = pd.DataFrame([row.model_dump() for row in req.customers])
        if customers.customerID.duplicated().any():
            raise HTTPException(422, 'Les identifiants clients doivent être uniques.')
        try:
            scores = predict_proba(bundle, customers)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {
            'model_version': bundle['version'],
            'threshold': bundle['threshold'],
            'customers': [{'customerID': identifier, 'risk': float(score)}
                          for identifier, score in zip(customers.customerID, scores)],
        }
    @app.post('/v1/campaigns', dependencies=[Depends(auth)], tags=['Campagnes'],
              summary='Simuler une campagne sous contrainte budgétaire',
              responses={**AUTH_ERRORS, 422: lot_validation, 200: {'model': CampaignResult}},
              description='Gain net estimé par client en MAD = risque × efficacité supposée × marge mensuelle × '
                          'horizon − coût de l’offre. Le ciblage retient les gains positifs dans la limite du budget.')
    def run_campaign(req: Annotated[CampaignRequest, Body(examples=[{'customers': LOT, 'settings': SETTINGS}])]):
        bundle = app.state.bundle
        customers = pd.DataFrame([row.model_dump() for row in req.customers])
        if customers.customerID.duplicated().any():
            raise HTTPException(422, 'Les identifiants clients doivent être uniques.')
        scores = predict_proba(bundle, customers)
        selected, summary = campaign(bundle, customers, req.settings.model_dump(), scores=scores)
        return {
            'model_version': bundle['version'],
            'threshold': bundle['threshold'],
            'customers': [{'customerID': identifier, 'risk': float(score)}
                          for identifier, score in zip(customers.customerID, scores)],
            'summary': summary,
            'targeting': selected.to_dict(orient='records'),
        }

    @app.get('/v1/monitoring', dependencies=[Depends(auth)], tags=['Surveillance'],
             summary='Lire le dernier rapport de dérive',
             description='Le rapport indique les PSI et TVD, les seuils et les alertes. stale signale un rapport '
                         'associé à une autre version du modèle.',
             responses={**AUTH_ERRORS, 200: {'model': MonitoringReport},
                        404: documented_error('Rapport de surveillance absent.',
                                              {'detail': 'Exécuter src.monitor avant consultation.'})})
    def monitoring(request: Request):
        path=Path(monitor_path or os.getenv('CHURN_MONITOR_PATH','artifacts/monitor.json'))
        if not path.exists(): raise HTTPException(404,'Exécuter src.monitor avant consultation.')
        report = load_json(path)
        report['stale'] = str(report['model_version']) != str(app.state.bundle['version'])
        if getattr(request.state, 'account_role', None) in ('standard', 'observer'):
            public = MonitoringReport.model_validate(report).model_dump(exclude_unset=True)
            public['action'] = ('Revue humaine et collecte de labels avant réentraînement' if public['alert']
                                else 'Continuer la surveillance')
            if isinstance(report.get('generated_at'), str):
                from datetime import datetime
                try:
                    public['generated_at'] = datetime.fromisoformat(report['generated_at']).isoformat()
                except ValueError:
                    pass
            return public
        return report
    return app
app=create_app()
