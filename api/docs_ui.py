"""Local, branded API documentation. Route registration leaves OpenAPI operations unchanged."""
from html import escape
import json

from fastapi import Request
from fastapi.openapi.docs import get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import FileResponse, HTMLResponse

from branding import (
    BLUE, BLUE_LIGHT, CSS_TOKENS, DARK_RED, DEEP, FONT, GREEN, INK,
    LOGO, NAME, SILVER, SURFACE, WHITE,
)

ASSETS = '/api-doc-assets'
SWAGGER = f'{ASSETS}/swagger/5.36.0'
REDOC = f'{ASSETS}/redoc/2.5.2/redoc.standalone.js'
REDOC_OPTIONS = {
    'theme': {
        'colors': {'primary': {'main': BLUE}, 'text': {'primary': INK},
                   'success': {'main': GREEN}, 'error': {'main': DARK_RED}},
        'sidebar': {'backgroundColor': SURFACE, 'textColor': INK, 'activeTextColor': BLUE},
        'rightPanel': {'backgroundColor': DEEP, 'textColor': WHITE},
        'codeBlock': {'backgroundColor': INK},
        'typography': {'fontFamily': FONT, 'headings': {'fontFamily': FONT},
                       'links': {'color': BLUE}},
        'schema': {'linesColor': SILVER, 'nestedBackground': BLUE_LIGHT},
    },
}


def register_docs(app):
    def shell(root, label):
        logo = escape(f'{root}{ASSETS}/telco.svg', quote=True)
        return (f'<header class="telco-doc-header"><img src="{logo}" width="38" height="38" alt="">'
                f'<strong>{NAME}</strong><span>{label}</span></header>')

    def shared_head(root):
        css = escape(f'{root}{ASSETS}/documentation.css', quote=True)
        return f'<style>{CSS_TOKENS}</style><link rel="stylesheet" href="{css}">'

    @app.get(f'{ASSETS}/telco.svg', include_in_schema=False)
    async def docs_logo():
        return FileResponse(LOGO, media_type='image/svg+xml')

    @app.get('/docs', include_in_schema=False)
    async def swagger(request: Request):
        root = request.scope.get('root_path', '').rstrip('/')
        html = get_swagger_ui_html(
            openapi_url=f'{root}{app.openapi_url}', title=f'{NAME} — Swagger',
            swagger_js_url=f'{root}{SWAGGER}/swagger-ui-bundle.js',
            swagger_css_url=f'{root}{SWAGGER}/swagger-ui.css',
            swagger_favicon_url=f'{root}{ASSETS}/telco.svg',
            oauth2_redirect_url=f'{root}/docs/oauth2-redirect',
            swagger_ui_parameters={'persistAuthorization': False, 'validatorUrl': None, 'docExpansion': 'list'},
        ).body.decode()
        return HTMLResponse(html.replace('</head>', shared_head(root) + '</head>', 1)
                            .replace('<body>', '<body>' + shell(root, 'Swagger UI'), 1))

    @app.get('/docs/oauth2-redirect', include_in_schema=False)
    async def swagger_redirect():
        return get_swagger_ui_oauth2_redirect_html()

    @app.get('/redoc', include_in_schema=False)
    async def redoc(request: Request):
        root = request.scope.get('root_path', '').rstrip('/')
        spec = json.dumps(f'{root}{app.openapi_url}').replace('<', '\\u003c')
        bundle = escape(f'{root}{REDOC}', quote=True)
        return HTMLResponse(f'''<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{NAME} — ReDoc</title>
<link rel="icon" href="{escape(root, quote=True)}{ASSETS}/telco.svg">
{shared_head(root)}</head><body class="telco-redoc">{shell(root, 'Référence API')}
<div id="redoc"></div><script src="{bundle}"></script>
<script>Redoc.init({spec}, {json.dumps(REDOC_OPTIONS)}, document.getElementById('redoc'));</script>
</body></html>''')
