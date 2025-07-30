import uuid

from sqlalchemy import Boolean, Column, String
from sqlalchemy.orm import Mapped, mapped_column

from chronix.models.base import AuditMixin, Base


class Org(Base, AuditMixin):
    __tablename__ = 'orgs'

    id: Mapped[str] = mapped_column(primary_key=True,
                                    default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    avatar_url = Column(String)


class OrgUser(Base, AuditMixin):
    __tablename__ = 'org_users'
    user_id: Mapped[str] = Column(String, nullable=False, primary_key=True)
    org_id: Mapped[str] = Column(String, nullable=False, primary_key=True)
    role: Mapped[str] = Column(String, nullable=False)
    is_disabled: Mapped[bool] = Column(Boolean, nullable=True)
