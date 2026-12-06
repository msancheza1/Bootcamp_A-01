import argparse
import getpass
import json
import os
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from dotenv import set_key

from .database import ROOT, Session, engine, write_lock
from .import_data import initialize
from .models import User
from .security import passwords


def configure_local():
    if os.getenv('APP_ENV') == 'production':
        return
    path = ROOT / '.env'
    try:
        with path.open('x', encoding='utf-8') as target:
            target.write((ROOT / '.env.example').read_text(encoding='utf-8'))
    except FileExistsError:
        pass
    if not os.getenv('SECRET_KEY'):
        set_key(str(path), 'SECRET_KEY', secrets.token_urlsafe(48))


def create_user(username, role, password):
    if not re.fullmatch(r'[a-z0-9_.-]{2,80}', username) or not 12 <= len(password) <= 160:
        raise ValueError('Use un usuario alfanumérico y una contraseña de 12 a 160 caracteres')
    with Session.begin() as session:
        write_lock(session)
        if session.get(User, username):
            raise ValueError('El usuario ya existe')
        session.add(User(username=username, role=role, password_hash=passwords.hash(password)))


def provision_configured_users():
    for role in ('asesor', 'gerencia'):
        password = os.getenv(f'CARSYSTEM_INITIAL_{role.upper()}_PASSWORD')
        if not password:
            continue
        with Session() as session:
            exists = session.get(User, role) is not None
        if not exists:
            create_user(role, role, password)


def copy_db(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file() or destination.exists():
        raise ValueError('El origen debe existir y el destino debe ser un archivo nuevo')
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open('xb'):
            pass
    except FileExistsError as error:
        raise ValueError('El destino ya existe') from error
    try:
        with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as original:
            if original.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('El origen no pasó la comprobación de integridad')
            with closing(sqlite3.connect(destination)) as backup:
                original.backup(backup)
                if backup.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise ValueError('La copia no pasó la comprobación de integridad')
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(prog='carsystem')
    commands = parser.add_subparsers(dest='command', required=True)
    init = commands.add_parser('init')
    init.add_argument('--source', type=Path)
    user = commands.add_parser('user')
    user.add_argument('username')
    user.add_argument('role', choices=['asesor', 'gerencia'])
    backup = commands.add_parser('backup')
    backup.add_argument('output', type=Path)
    restore = commands.add_parser('restore')
    restore.add_argument('backup', type=Path)
    restore.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'init':
            configure_local()
            data = initialize(args.source)
            provision_configured_users()
            if data:
                summary = {key: value['filas'] for key, value in data.items()}
                print(json.dumps(summary, ensure_ascii=False))
        elif args.command == 'user':
            first = getpass.getpass('Contraseña: ')
            if first != getpass.getpass('Repita la contraseña: '):
                raise ValueError('Las contraseñas no coinciden')
            create_user(args.username.casefold(), args.role, first)
        elif args.command == 'backup':
            copy_db(engine.url.database, args.output)
        else:
            copy_db(args.backup, args.output)
    except (KeyError, ValueError, OSError, sqlite3.DatabaseError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
