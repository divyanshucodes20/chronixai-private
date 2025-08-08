from cryptography.fernet import Fernet

from chronix.config import ENCRYPTION_KEY

f = Fernet(ENCRYPTION_KEY)


def encrypt_token(token: str) -> str:
    return f.encrypt(token.encode()).decode()


def decrypt_token(token: str) -> str:
    return f.decrypt(token.encode()).decode()
