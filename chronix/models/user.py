from sqlalchemy import Column, String, Integer, Enum
from sqlalchemy.orm import Mapped, mapped_column
import enum
from chronix.models.base import Base, AuditMixin
import uuid


class AuthMode(enum.Enum):
    OAUTH = "oauth"
    PAT = "pat"
    GITHUB_APP = "github_app"

class User(Base, AuditMixin):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid.uuid4()))
    github_id = Column(Integer, nullable=False, unique=True, index=True)
    username = Column(String, nullable=False, unique=True)
    name = Column(String)
    avatar_url = Column(String)
    email = Column(String, nullable=False)
    followers = Column(Integer)
    auth_mode: Mapped[str] = mapped_column(Enum(AuthMode), default=AuthMode.OAUTH)
    access_token: Mapped[str | None] = mapped_column(String, nullable=True)
    pat_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)
    no_of_repos: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

