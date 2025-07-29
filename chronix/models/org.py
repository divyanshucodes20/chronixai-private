from sqlalchemy import Column, String, Integer, Boolean
from chronix.models.base import Base, AuditMixin
from sqlalchemy.orm import Mapped, mapped_column

class Org(Base, AuditMixin):
    __tablename__ = 'orgs'

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    avatar_url = Column(String)

class OrgUser(Base, AuditMixin):
  __tablename__ = 'org_users'
  user_id: Mapped[str] = Column(String, nullable=False, primary_key=True)
  org_id: Mapped[str] = Column(String, nullable=False, primary_key=True)
  role: Mapped[str] = Column(String, nullable=False)
  is_disabled: Mapped[bool] = Column(Boolean, nullable=True)
