import uuid

from sqlalchemy import Column, Date, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB

from chronix.models.base import AuditMixin, Base


class Org(Base, AuditMixin):
    __tablename__ = 'orgs'

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False, unique=True, index=True)


class OrgUser(Base, AuditMixin):
    __tablename__ = 'org_users'

    user_id = Column(String, primary_key=True, nullable=False)
    org_id = Column(String, primary_key=True, nullable=False)
    org_name = Column(String, nullable=False)
    pat_encrypted = Column(String, nullable=False)


class OrgUserDailyStats(Base, AuditMixin):
    __tablename__ = "org_user_daily_stats"

    org_id = Column(String, primary_key=True)
    user_id = Column(String, primary_key=True)
    date = Column(Date, primary_key=True)
    summary_text = Column(String, nullable=True)
    suggestions = Column(JSONB, nullable=True)
    highlights = Column(String, nullable=True)
    tomorrow_suggestions = Column(String, nullable=True)


class OrgRepoDailyStats(Base, AuditMixin):
    __tablename__ = "org_repo_daily_stats"

    org_id = Column(String, primary_key=True)
    user_id = Column(String, primary_key=True, nullable=False)
    repo_name = Column(String, nullable=False)
    repo_full_name = Column(String, nullable=False, primary_key=True)
    repo_url = Column(String, nullable=False)
    date = Column(Date, nullable=False, primary_key=True)

    commits = Column(Integer, default=0)
    lines_added = Column(Integer, default=0)
    lines_deleted = Column(Integer, default=0)
    files_changed = Column(Integer, default=0)
    files_added = Column(Integer, default=0)
    files_deleted = Column(Integer, default=0)

    summary_text = Column(String, nullable=True)
    highlights = Column(String, nullable=True)
    __table_args__ = (UniqueConstraint('org_id',
                                       'user_id',
                                       'repo_full_name',
                                       'date',
                                       name='org_repo_daily_stats_uc'), )
