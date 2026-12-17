from fastapi.testclient import TestClient

from api.documentation import CUSTOMER, LOT, SETTINGS
from api.main import app, BatchRequest, CampaignRequest, Customer


def test_openapi_documents_security_and_response_contracts():
    client = TestClient(app)
    schema = client.get('/openapi.json').json()
    assert schema['openapi'] == '3.1.0'
    assert len(schema['paths']) == 7
    assert 'security' not in schema['paths']['/health']['get']
    scheme, definition = next(iter(schema['components']['securitySchemes'].items()))
    assert definition['name'] == 'X-API-Key'
    assert definition['type'] == 'apiKey' and definition['in'] == 'header'
    for path, operations in schema['paths'].items():
        operation = next(iter(operations.values()))
        if path.startswith('/v1/'):
            assert operation['security'] == [{scheme: []}]
            assert {'200', '401', '429'} <= operation['responses'].keys()
            assert '$ref' in operation['responses']['200']['content']['application/json']['schema']
    for path in ('predict', 'batch', 'score-batch', 'campaigns'):
        assert 'request_id' in str(schema['paths'][f'/v1/{path}']['post']['responses']['422'])
    Customer.model_validate(CUSTOMER)
    BatchRequest.model_validate({'customers': LOT})
    CampaignRequest.model_validate({'customers': LOT, 'settings': SETTINGS})


def test_redoc_uses_local_pinned_bundle_and_license():
    client = TestClient(app)
    page = client.get('/redoc')
    assert page.status_code == 200
    assert 'https://' not in page.text
    prefix = '/api-doc-assets/redoc/2.5.2/'
    assert f'src="{prefix}redoc.standalone.js"' in page.text
    script = client.get(f'{prefix}redoc.standalone.js')
    assert script.status_code == 200
    assert 'javascript' in script.headers['content-type']
    assert 'MIT License' in client.get(f'{prefix}LICENSE').text
    assert client.get('/docs').status_code == 200
