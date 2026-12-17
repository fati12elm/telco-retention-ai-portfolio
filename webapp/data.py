"""Accès aux API et aux rapports locaux de démonstration."""
from pathlib import Path
import json
import os
import re

import numpy as np
import pandas as pd
import requests
import streamlit as st
from src.customer_csv import read_lot as read_lot

API_URL = os.getenv('API_URL', 'http://127.0.0.1:8000').rstrip('/')
REPORTS = Path(os.getenv('CHURN_REPORTS_DIR', 'reports'))
FEATURES = {
    'tenure': 'Ancienneté', 'MonthlyCharges': 'Charges mensuelles',
    'TotalCharges': 'Charges cumulées', 'Contract': 'Contrat', 'InternetService': 'Internet',
    'PaymentMethod': 'Paiement', 'TechSupport': 'Support technique',
    'OnlineSecurity': 'Sécurité en ligne', 'PaperlessBilling': 'Facture dématérialisée',
    'SeniorCitizen': 'Statut senior',
}
TARGET_COLUMNS = ['customerID', 'risk', 'expected_net_gain_mad', 'offer_cost_mad', 'model_version']


def api(method, path, *, quiet=False, **kwargs):
    if os.getenv('TELCO_ACCOUNTS') == '1':
        credentials = {'cookies': {'telco_session': st.context.cookies.get('telco_session', '')}} if path != '/health' else {}
    else:
        credentials = {'headers': {'X-API-Key': os.getenv('CHURN_API_KEY', '')}}
    try:
        response = requests.request(method, API_URL + path, timeout=(2, 55 if os.getenv('TELCO_CLOUD') == '1' else 30), **credentials, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.Timeout:
        message = 'Le service met trop de temps à répondre. Réessayez dans un instant.'
    except requests.exceptions.ConnectionError:
        message = 'API inaccessible. Le dernier résultat réussi reste disponible dans cette session.'
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code
        if status == 404 and path == '/v1/monitoring':
            if not quiet:
                st.info('Aucun rapport de surveillance n’est disponible.')
            return None
        message = {
            401: 'Accès refusé. Vérifiez votre session ou la configuration de l’API.',
            403: 'Votre rôle ne permet pas cette opération.',
            429: 'Trop de requêtes. Attendez un instant avant de réessayer.',
            422: 'L’API a rejeté les données. Vérifiez les valeurs et les catégories du formulaire ou du CSV.',
        }.get(status, f'Le service a renvoyé une erreur HTTP {status}.')
    except (requests.exceptions.RequestException, ValueError):
        message = 'La réponse du service est indisponible ou illisible.'
    if not quiet:
        st.error(message)
    return None


@st.cache_data(ttl=12, show_spinner=False)
def api_health():
    return api('GET', '/health', quiet=True)


def report_json(relative):
    try:
        with (REPORTS / relative).open(encoding='utf-8') as file:
            return json.load(file)
    except (OSError, ValueError):
        return None



def demo_file():
    paths = sorted(REPORTS.glob('????-??/demo_batch.csv'), reverse=True)
    return next((path for path in paths if re.fullmatch(r'\d{4}-\d{2}', path.parent.name)), None)


@st.cache_data(ttl=90, show_spinner=False)
def demo_scores(path, stamp, model_version, read_only=False):
    try:
        lot = read_lot(path)
    except (OSError, ValueError):
        return None
    if read_only:
        archive = REPORTS / 'final-monthly-demo'
        summary = report_json('final-monthly-demo/campaign_summary.json') or {}
        if not summary.get('demo') or summary.get('campaign_month') != Path(path).parent.name:
            return None
        try:
            scores = pd.read_csv(archive / 'scores.csv', dtype={'customerID': str, 'model_version': str})
            if (len(scores) != len(lot) or scores.customerID.duplicated().any()
                    or set(scores.customerID) != set(lot.customerID)
                    or not scores.model_version.eq(str(model_version)).all()
                    or not scores.risk.between(0, 1).all()):
                return None
        except (OSError, ValueError, AttributeError):
            return None
        evaluation = (read_analysis_report() or {}).get('production_test') or {}
        threshold = evaluation.get('threshold')
        if str(evaluation.get('version')) != str(model_version) or not isinstance(threshold, (int, float)):
            return None
        response = {'model_version': str(model_version), 'threshold': threshold,
                    'customers': scores.to_dict('records')}
    else:
        response = api('POST', '/v1/score-batch', json={'customers': lot.to_dict('records')}, quiet=True)
    if not response or str(response['model_version']) != str(model_version):
        return None
    return format_scores(lot, response, Path(path).parent.name, demo=True)


def format_scores(lot, response, month, demo=False):
    table = pd.DataFrame(response['customers']).merge(
        lot[['customerID', 'Contract', 'tenure', 'MonthlyCharges', 'InternetService', 'TechSupport']],
        on='customerID', validate='one_to_one',
    )
    threshold = response['threshold']
    table['segment'] = np.select(
        [table.risk >= threshold, table.risk >= threshold / 2],
        ['Élevé', 'Intermédiaire'], default='Faible',
    )
    return {'table': table, 'version': response['model_version'], 'threshold': threshold, 'month': month, 'demo': demo}


def demo_campaign():
    file = demo_file()
    if file is None:
        return None
    month = file.parent.name
    summary = report_json(Path(month) / 'campaign_summary.json')
    if summary is None:
        return None
    try:
        targets = pd.read_csv(file.parent/'targeting.csv', dtype={'customerID': str, 'model_version': str})
    except (OSError, ValueError):
        return None
    return {'month': month, 'demo': True, 'summary': summary, 'targets': targets[TARGET_COLUMNS]}


def read_analysis_report():
    return report_json('phase4/performance-data.json')


def read_xai_report():
    return report_json('phase5/xai-data.json')


@st.cache_data(ttl=15, show_spinner=False)
def orchestration_status():
    """Read only the health and journal endpoints without sending the Telco API key."""
    def fetch(base, path):
        try:
            response = requests.get(base.rstrip('/') + path, timeout=(0.6, 1.2))
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError):
            return None

    prefect = fetch(os.getenv('PREFECT_STATUS_URL', 'http://127.0.0.1:4200/api'), '/health')
    events = fetch(os.getenv('NODE_RED_STATUS_URL', 'http://127.0.0.1:1880'), '/telco/events')
    return prefect is True, events if isinstance(events, dict) else None


@st.cache_data(ttl=15, show_spinner=False)
def prefect_run_details(run_id):
    """Consulter une execution Prefect sans exposer les services internes."""
    if not isinstance(run_id, str) or not re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
        run_id
    ):
        return None

    base = os.getenv(
        "PREFECT_STATUS_URL",
        "http://127.0.0.1:4200/api"
    ).rstrip("/")

    try:
        response = requests.get(
            base + "/flow_runs/" + run_id,
            timeout=(2, 5),
            allow_redirects=False
        )

        if response.status_code != 200:
            return None

        result = response.json()

        if not isinstance(result, dict):
            return None

        return {
            key: result.get(key)
            for key in (
                "name",
                "state_type",
                "start_time",
                "end_time",
                "total_run_time",
                "expected_start_time"
            )
        }

    except (requests.RequestException, ValueError):
        return None


@st.cache_data(ttl=15, show_spinner=False)
def prefect_demo_summary(run_id):
    """Lire les indicateurs agreges d'une execution Prefect."""
    import math

    if not isinstance(run_id, str) or not re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        run_id
    ):
        return None

    base = os.getenv(
        "PREFECT_STATUS_URL",
        "http://127.0.0.1:4200/api"
    ).rstrip("/")

    key = "telco-demo-report-" + run_id

    try:
        response = requests.post(
            base + "/artifacts/filter",
            json={
                "artifacts": {
                    "key": {"any_": [key]}
                },
                "limit": 2
            },
            timeout=(2, 5),
            allow_redirects=False
        )

        if response.status_code != 200:
            return None

        artifacts = response.json()

        if not isinstance(artifacts, list) or len(artifacts) != 1:
            return None

        artifact = artifacts[0]

        if (
            artifact.get("key") != key
            or artifact.get("flow_run_id") != run_id
        ):
            return None

        summary = json.loads(artifact["data"])

        if not isinstance(summary, dict):
            return None

        if (
            summary.get("schema_version") != 1
            or summary.get("run_id") != run_id
            or summary.get("demo") is not True
        ):
            return None

        for field in (
            "total_customers",
            "targeted",
            "drift_features",
            "drift_alert_count"
        ):
            if type(summary[field]) is not int or summary[field] < 0:
                return None

        if not (
            0 <= summary["targeted"] <= summary["total_customers"]
            and 0 <= summary["drift_alert_count"] <= summary["drift_features"]
        ):
            return None

        for field in (
            "total_offer_cost_mad",
            "expected_net_gain_mad",
            "budget_mad",
            "assumed_retention_effect"
        ):
            value = summary[field]

            if type(value) not in (int, float):
                return None

            if not math.isfinite(value):
                return None

        if (
            summary["budget_mad"] <= 0
            or summary["total_offer_cost_mad"] < 0
            or not 0 <= summary["assumed_retention_effect"] <= 1
        ):
            return None

        for field in (
            "drift_alert",
            "small_sample_warning",
            "simulated_drift"
        ):
            if type(summary[field]) is not bool:
                return None

        if not isinstance(summary.get("model_version"), str):
            return None

        if not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}",
            summary.get("campaign_month", "")
        ):
            return None

        return summary

    except (
        requests.RequestException,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OverflowError
    ):
        return None
