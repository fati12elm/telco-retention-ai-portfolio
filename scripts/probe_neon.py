"""Run a read-only PostgreSQL probe without rendering the DSN or errors."""
from pathlib import Path

import certifi
from dotenv import dotenv_values
from psycopg import connect
from sqlalchemy.engine import make_url


def main():
    url = make_url(dotenv_values(Path('.env.cloud'))['NEON_DATABASE_URL'])
    if not url.host or not url.host.endswith('.neon.tech'):
        raise ValueError('Hôte Neon requis.')
    with connect(host=url.host, port=url.port or 5432, dbname=url.database,
                 user=url.username, password=url.password, sslmode='verify-full',
                 sslrootcert=certifi.where(), connect_timeout=12, autocommit=True,
                 options='-c default_transaction_read_only=on') as connection:
        if not connection.pgconn.ssl_in_use:
            raise RuntimeError('Session sans TLS.')
        assert connection.execute('select 1').fetchone() == (1,)
        print('Neon : lecture seule réussie, TLS verify-full confirmé côté client.')


if __name__ == '__main__':
    try:
        main()
    except Exception as failure:
        raise SystemExit('Sonde Neon échouée (' + type(failure).__name__ + ').') from None
