"""Promote a verified account to the initial administrator from a local console."""
from argparse import ArgumentParser

from sqlalchemy import func, select, update

from api.accounts.routes import Address
from api.accounts.service import Accounts, now
from api.accounts.store import make_engine, sessions, users
from sqlalchemy import delete


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('email')
    email = Address(email=parser.parse_args().email).email
    with make_engine().begin() as connection:
        Accounts.lock(connection)
        if connection.scalar(select(func.count()).select_from(users).where(users.c.role == 'admin')):
            parser.error('Un administrateur existe déjà. Utilisez l’interface Administration.')
        user = Accounts.find(connection, email)
        if not user or not user['verified'] or user['suspended']:
            parser.error('Ce compte doit être inscrit, vérifié et actif.')
        connection.execute(update(users).where(users.c.id == user['id']).values(role='admin', updated_at=now()))
        connection.execute(delete(sessions).where(sessions.c.user_id == user['id']))
        Accounts.record(connection, 'initial_admin', subject=user['id'])
    print('Administrateur initial configuré. Reconnectez-vous.')


if __name__ == '__main__':
    main()
