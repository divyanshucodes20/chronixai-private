from sqlalchemy import Column, String, Integer
from chronix.models.base import Base, AuditMixin

class User(Base, AuditMixin):
    __tablename__ = 'users'

    id = Column(String, primary_key=True)
    username = Column(String, nullable=False)
    name = Column(String)
    avatar_url = Column(String)
    email = Column(String, nullable=False)
    followers = Column(Integer)
