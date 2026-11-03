"""SQLAlchemy ORM：规程文档与条款（spec §4）。"""

from datetime import date
from typing import List, Optional

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

DOC_TYPES = (
    "law",
    "admin_regulation",
    "dept_rule",
    "national_std",
    "industry_std",
    "enterprise",
)
DOC_STATUSES = ("active", "repealed")


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "doc_type IN ('law','admin_regulation','dept_rule',"
            "'national_std','industry_std','enterprise')",
            name="ck_documents_doc_type",
        ),
        CheckConstraint("status IN ('active','repealed')", name="ck_documents_status"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    doc_type: Mapped[str] = mapped_column(String, nullable=False)
    issuing_authority: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    issue_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")

    clauses: Mapped[List["Clause"]] = relationship("Clause", back_populates="document")


class Clause(Base):
    __tablename__ = "clauses"
    __table_args__ = (
        CheckConstraint(
            "level IS NULL OR (level >= 1 AND level <= 6)",
            name="ck_clauses_level",
        ),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String, ForeignKey("documents.id"), nullable=False
    )
    clause_no: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    scope: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    document: Mapped["Document"] = relationship("Document", back_populates="clauses")
