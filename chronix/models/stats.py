from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import JSONB

from chronix.models.base import AuditMixin, Base


class UserDailyStats(Base, AuditMixin):
    __tablename__ = "user_daily_stats"

    user_id = Column(String, primary_key=True)
    date = Column(DateTime(timezone=True), primary_key=True)
    summary_text = Column(String, nullable=True)
    suggestions = Column(JSONB, nullable=True)


class RepoDailyStats(Base, AuditMixin):
    __tablename__ = "repo_daily_stats"

    user_id = Column(String, primary_key=True, nullable=False)
    repo_name = Column(String, primary_key=True, nullable=False)
    repo_url = Column(String, nullable=False)
    date = Column(DateTime(timezone=True), nullable=False, primary_key=True)

    commits = Column(Integer, default=0)
    lines_added = Column(Integer, default=0)
    lines_deleted = Column(Integer, default=0)
    files_changed = Column(Integer, default=0)
    files_added = Column(Integer, default=0)
    files_deleted = Column(Integer, default=0)

    summary_text = Column(String,
                          nullable=True)  # summary -> summary + suggestions
