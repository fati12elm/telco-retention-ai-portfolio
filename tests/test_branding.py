import json
import tomllib
from pathlib import Path

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from api.main import app
from branding import BLUE, DEEP, LOGO, MUTED, RED, SURFACE
from webapp.ui import RISK_COLORS


def test_streamlit_theme_matches_visual_tokens():
    theme = tomllib.loads(Path('.streamlit/config.toml').read_text())['theme']
    assert (theme['primaryColor'], theme['backgroundColor'], theme['sidebar']['backgroundColor']) == (
        BLUE, SURFACE, DEEP,
    )
    assert RISK_COLORS == {'Faible': BLUE, 'Intermédiaire': MUTED, 'Élevé': RED}
    gauge = AppTest.from_string('from webapp.ui import gauge\ngauge(.7992136818916077, .37, high_risk=True)').run()
    assert not gauge.exception
    spec = json.loads(gauge.get('plotly_chart')[0].proto.spec)
    assert spec['data'][0]['value'] == 79.92136818916078
    assert spec['data'][0]['gauge']['threshold']['value'] == 37
    assert spec['data'][0]['gauge']['bar']['color'] == RED


def test_api_documentation_uses_local_brand_and_bundles():
    client = TestClient(app)
    for path in ('/docs', '/redoc'):
        page = client.get(path)
        assert page.status_code == 200
        assert '/api-doc-assets/telco.svg' in page.text
        assert '/api-doc-assets/documentation.css' in page.text
        assert 'https://' not in page.text
    logo = client.get('/api-doc-assets/telco.svg')
    assert logo.content == LOGO.read_bytes()
    assert logo.headers['content-type'] == 'image/svg+xml'
    assert client.get('/api-doc-assets/swagger/5.36.0/swagger-ui-bundle.js').status_code == 200
    assert client.get('/api-doc-assets/swagger/5.36.0/LICENSE').status_code == 200
