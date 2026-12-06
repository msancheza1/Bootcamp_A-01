import os
from collections import defaultdict, deque
from datetime import timedelta
from secrets import compare_digest
from threading import Lock
from time import monotonic

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

from .database import Session
from .models import User, now

passwords = PasswordHash.recommended()
dummy_hash = passwords.hash('this string is only used for the timing check')
bearer = HTTPBearer(auto_error=False)
attempts = defaultdict(deque)
attempt_lock = Lock()


def secret():
    value = os.getenv('SECRET_KEY', '')
    if len(value) < 32:
        raise RuntimeError('Configure SECRET_KEY con al menos 32 caracteres')
    return value


def limit(key, maximum, window):
    instant = monotonic()
    with attempt_lock:
        for old in list(attempts):
            events = attempts[old]
            while events and events[0] <= instant - events.window:
                events.popleft()
            if not events:
                del attempts[old]
        events = attempts.get(key)
        if events is None:
            events = attempts[key] = AttemptWindow(window)
        if len(events) >= maximum:
            raise HTTPException(429, 'Demasiados intentos. Intente más tarde.')
        events.append(instant)


class AttemptWindow(deque):
    def __init__(self, window):
        super().__init__()
        self.window = window


def token(user):
    return jwt.encode({
        'sub': user.username,
        'iss': 'carsystem',
        'exp': now() + timedelta(minutes=int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES', '60'))),
    }, secret(), algorithm='HS256')


def actor(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials:
        try:
            payload = jwt.decode(credentials.credentials, secret(), algorithms=['HS256'],
                                 issuer='carsystem', options={'require': ['sub', 'exp', 'iss']})
            with Session() as session:
                user = session.get(User, payload['sub'])
                if user:
                    return user
        except jwt.InvalidTokenError:
            pass
    raise HTTPException(401, 'Inicie sesión', headers={'WWW-Authenticate': 'Bearer'})


def manager(user: User = Depends(actor)):
    if user.role != 'gerencia':
        raise HTTPException(403, 'Acceso exclusivo de gerencia')
    return user


def matches(value, configured):
    return bool(value and configured and compare_digest(value.encode(), configured.encode()))
