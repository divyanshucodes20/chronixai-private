import enum
import uuid

from sqlalchemy import Column, Enum, Integer, String
from sqlalchemy.dialects.postgresql import JSON  # for PostgreSQL JSON support

from chronix.models.base import AuditMixin, Base


class AuthMode(enum.Enum):
    OAUTH = "oauth"
    PAT = "pat"
    GITHUB_APP = "github_app"


class ExportFormat(enum.Enum):
    EXCEL = "excel"
    NOTION = "notion"
    BOTH = "both"


class User(Base, AuditMixin):
    __tablename__ = 'users'

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    github_id = Column(Integer, nullable=False, unique=True, index=True)
    username = Column(String, nullable=False, unique=True)
    name = Column(String)
    avatar_url = Column(String)
    email = Column(String, nullable=False)
    followers = Column(Integer)
    auth_mode = Column(Enum(AuthMode), default=AuthMode.OAUTH)
    access_token = Column(String, nullable=True)
    pat_encrypted = Column(String, nullable=True)
    no_of_repos = Column(Integer, nullable=False, default=0)

    # Export preferences
    export_summary_to = Column(Enum(ExportFormat), nullable=True)
    gsheet_id = Column(String,
                       nullable=True)  # user can provide existing sheet ID
    gsheet_creds = Column(
        JSON, nullable=True)  # store token + refresh + token_uri as JSON

    # Notion creds and database ID
    notion_db_id = Column(
        String, nullable=True)  # user can provide existing database ID
    notion_creds = Column(
        JSON, nullable=True)  # store integration token as JSON if needed
