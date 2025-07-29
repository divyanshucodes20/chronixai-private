from datetime import date
from sqlalchemy import Integer, String, Date
from sqlalchemy.orm import Mapped, mapped_column
from chronix.models.base import Base, AuditMixin

class UserDailyStats(Base, AuditMixin):
    __tablename__ = "user_daily_stats"

    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped["date"] = mapped_column(Date, primary_key=True)
    summary_text: Mapped[str] = mapped_column(String, nullable=True)

class RepoDailyStats(Base, AuditMixin):
    __tablename__ = "repo_daily_stats"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    repo_name: Mapped[str] = mapped_column(String, nullable=False)
    repo_url: Mapped[str] = mapped_column(String, nullable=False)
    date: Mapped["date"] = mapped_column(Date, nullable=False)

    commits: Mapped[int] = mapped_column(Integer, default=0)
    lines_added: Mapped[int] = mapped_column(Integer, default=0)
    lines_deleted: Mapped[int] = mapped_column(Integer, default=0)
    prs_opened: Mapped[int] = mapped_column(Integer, default=0)
    prs_merged: Mapped[int] = mapped_column(Integer, default=0)
    files_changed: Mapped[int] = mapped_column(Integer, default=0)
    files_added: Mapped[int] = mapped_column(Integer, default=0)
    files_deleted: Mapped[int] = mapped_column(Integer, default=0)
    summary_text: Mapped[str] = mapped_column(String, nullable=True) # summary-> summary+ suggestions(types : high, medium, low)
