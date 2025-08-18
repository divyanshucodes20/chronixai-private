from sqlalchemy import Column, Integer, String

from chronix.models.base import AuditMixin, Base


class LLMSystemUsage(Base, AuditMixin):
    __tablename__ = "llm_system_usage"

    id = Column(Integer, primary_key=True, autoincrement=True)
    llm_model = Column(String, nullable=False, unique=True, index=True)
    llm_srv = Column(String, nullable=False, unique=True, index=True)
    total_token_used = Column(Integer, nullable=False, default=0)
