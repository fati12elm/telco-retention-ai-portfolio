"""Exemples et métadonnées OpenAPI de TELCO RETENTION AI."""

CUSTOMER = {
    'tenure': 24, 'MonthlyCharges': 69.85, 'TotalCharges': 1620.45,
    'Contract': 'Month-to-month', 'InternetService': 'DSL',
    'PaymentMethod': 'Electronic check', 'TechSupport': 'No',
    'OnlineSecurity': 'Yes', 'PaperlessBilling': 'Yes', 'SeniorCitizen': 0,
}
LOT = [{**CUSTOMER, 'customerID': 'DEMO-001'},
       {**CUSTOMER, 'customerID': 'DEMO-002', 'tenure': 48, 'TotalCharges': 3312.40, 'Contract': 'Two year'}]
SETTINGS = {'budget_mad': 10000, 'offer_cost_mad': 50, 'margin_per_month_mad': 100,
            'months': 6, 'assumed_retention_effect': 0.25}

TAGS = [{'name': name} for name in ('Santé', 'Modèle', 'Prédiction', 'Traitement par lot', 'Campagnes', 'Surveillance')]


def documented_error(description, example, *, headers=None):
    result = {'description': description, 'content': {'application/json': {'example': example}}}
    if headers:
        result['headers'] = headers
    return result


AUTH_ERRORS = {
    401: documented_error('Clé X-API-Key absente ou invalide.', {'detail': 'Clé API invalide ou manquante'}),
    429: documented_error('Limite globale des requêtes authentifiées atteinte.',
                          {'detail': 'Limite de requêtes atteinte.'},
                          headers={'Retry-After': {'description': 'Attente en secondes.', 'schema': {'type': 'integer'}}}),
}
FIELD_ERROR = {'loc': ['body', 'tenure'], 'type': 'missing'}
VALIDATION = {'detail': [FIELD_ERROR], 'request_id': '8b37a522-124f-4146-a2ce-02af0d298281'}

# Exemples de forme avec identifiants et valeurs fictifs.
PREDICTION_EXAMPLE = {
    'risk': 0.42, 'high_risk': True, 'threshold': 0.37, 'model_version': '2',
    'request_id': VALIDATION['request_id'], 'latency_ms': 150.0,
    'explanations': [{'feature': 'Contract', 'delta_probability': 0.08, 'reference': 'Two year'}],
}
SCORES_EXAMPLE = {'model_version': '2', 'threshold': 0.37,
                  'customers': [{'customerID': 'DEMO-001', 'risk': 0.42},
                                {'customerID': 'DEMO-002', 'risk': 0.16}]}


def example_response(example):
    return {'content': {'application/json': {'example': example}}}
