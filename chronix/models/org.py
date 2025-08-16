import uuid

from sqlalchemy import Column, String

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
