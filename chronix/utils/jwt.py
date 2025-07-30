from datetime import datetime, timedelta

from jose import JWTError, jwt

from chronix.config import JWT_ALGORITHM, JWT_EXPIRATION_MINUTES, JWT_SECRET


def create_jwt_token(data: dict,
                     expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=int(JWT_EXPIRATION_MINUTES)))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_jwt_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError:
        return None
