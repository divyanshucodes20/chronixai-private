from sqlalchemy import Column, String, Integer, Enum
from sqlalchemy.orm import Mapped, mapped_column
import enum
from chronix.models.base import Base, AuditMixin


class AuthMode(enum.Enum):
    OAUTH = "oauth"
    PAT = "pat"
    GITHUB_APP = "github_app"

class User(Base, AuditMixin):
    __tablename__ = 'users'
    id = Column(String, primary_key=True)
    username = Column(String, nullable=False, unique=True)
    name = Column(String)
    avatar_url = Column(String)
    email = Column(String, nullable=False)
    followers = Column(Integer)
    auth_mode: Mapped[str] = mapped_column(Enum(AuthMode), default=AuthMode.OAUTH)
    access_token: Mapped[str | None] = mapped_column(String, nullable=True)
    pat_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)

