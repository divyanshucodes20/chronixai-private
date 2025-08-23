import enum
import uuid

from sqlalchemy import Column, Enum, Integer, String

from chronix.models.base import AuditMixin, Base


class AuthMode(enum.Enum):
    OAUTH = "oauth"
    PAT = "pat"
    GITHUB_APP = "github_app"


class User(Base, AuditMixin):
    __tablename__ = 'users'

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    github_id = Column(Integer, nullable=False, unique=True, index=True)
    username = Column(String, nullable=False, unique=True)
    name = Column(String)
    avatar_url = Column(String)
    email = Column(String, nullable=False, unique=True)
    followers = Column(Integer)
    auth_mode = Column(Enum(AuthMode), default=AuthMode.OAUTH)
    access_token = Column(String, nullable=True)
    pat_encrypted = Column(String, nullable=True)
    no_of_repos = Column(Integer, nullable=False, default=0)
