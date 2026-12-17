"""Serve real model against separate fixture accounts, with all mail disabled."""
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

from fastapi.responses import FileResponse
from sqlalchemy import insert
import uvicorn

from api.accounts import routes
from api.accounts.service import Accounts
from api.accounts.store import guard, make_engine, metadata, users
from api.main import create_app

FIXTURES = {
    'clients_test_valides.csv',
    'clients_test_invalide.csv',
    'clients_test_securite.csv',
}
NATIVE_ALIASES = {'model-info', 'predict', 'score-batch', 'campaigns', 'monitoring'}


def run():
    routes.send_mail = lambda *_: None
    os.environ['AUTH_ALLOW_TEST_EMAIL'] = '1'
    os.environ['AUTH_ORIGIN'] = 'http://127.0.0.1:8501'
    with TemporaryDirectory(prefix='telco-mobile-recette-') as temp:
        engine = make_engine(f'sqlite:///{temp}/test.db')
        metadata.create_all(engine)
        account = Accounts(engine, secrets.token_urlsafe(48))
        with engine.begin() as connection:
            connection.execute(insert(guard).values(id=1))
        email = 'recette@example.test'
        account.register({
            'email': email, 'first_name': 'Recette', 'last_name': 'Android',
            'company': '', 'password': os.environ['RECETTE_PASSWORD'],
        })
        with engine.begin() as connection:
            connection.execute(users.update().where(users.c.email == email).values(verified=True))
        app = create_app('artifacts/active.joblib', secrets.token_urlsafe(48), accounts=account)

        @app.get('/__fixture/{name}')
        def fixture(name: str):
            from fastapi import HTTPException
            if name not in FIXTURES:
                raise HTTPException(404)
            return FileResponse(Path('examples/csv') / name)

        async def gateway(scope, receive, send):
            if scope['type'] == 'http':
                path = scope['path']
                if path == '/v1/mobile/health':
                    new = '/health'
                elif path.startswith('/v1/mobile/') and path.rsplit('/', 1)[-1] in NATIVE_ALIASES:
                    new = path.replace('/v1/mobile/', '/v1/', 1)
                else:
                    new = path
                scope = {**scope, 'path': new, 'raw_path': new.encode()}
            await app(scope, receive, send)

        uvicorn.run(gateway, host='127.0.0.1', port=18501, access_log=False)


if __name__ == '__main__':
    run()
