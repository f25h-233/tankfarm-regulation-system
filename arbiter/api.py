"""FastAPI 应用工厂：把 HTTP 请求接到纯函数引擎与 SQLite（spec §5）。"""

import os
from datetime import date
from typing import Any, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import __version__
from .db import create_session_factory, init_db, make_engine
from .models import DOC_STATUSES, DOC_TYPES, Clause, Document
from .resolution import resolve_clause_metadata
from .rules import arbitrate, normalize_conflict_flag

DEFAULT_DATABASE_URL = "sqlite:///./arbiter.db"


class DocumentIn(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    doc_type: str
    issuing_authority: Optional[str] = None
    issue_date: Optional[date] = None
    effective_date: Optional[date] = None
    status: str = "active"

    @field_validator("doc_type")
    @classmethod
    def _check_doc_type(cls, value: str) -> str:
        if value not in DOC_TYPES:
            raise ValueError("doc_type 必须是：%s" % ", ".join(DOC_TYPES))
        return value

    @field_validator("status")
    @classmethod
    def _check_status(cls, value: str) -> str:
        if value not in DOC_STATUSES:
            raise ValueError("status 必须是：%s" % ", ".join(DOC_STATUSES))
        return value

    @field_validator("*", mode="before")
    @classmethod
    def _reject_lone_surrogates(cls, value, info):
        if isinstance(value, str):
            for char in value:
                if 0xD800 <= ord(char) <= 0xDFFF:
                    raise ValueError("%s 包含非法 Unicode 代理项" % info.field_name)
        return value


class ClauseCreate(BaseModel):
    id: Optional[str] = None
    document_id: Optional[str] = None
    document: Optional[DocumentIn] = None
    clause_no: Optional[str] = None
    text: str = Field(min_length=1)
    level: Optional[int] = Field(default=None, ge=1, le=6)
    effective_date: Optional[date] = None
    topic: Optional[str] = None
    scope: Optional[str] = None

    @model_validator(mode="after")
    def _check_document_ref(self):
        if self.document is None and not self.document_id:
            raise ValueError("必须提供 document_id 或 document")
        if self.document is not None and self.document_id:
            if self.document.id != self.document_id:
                raise ValueError("document.id 与 document_id 不一致")
        return self

    @field_validator("level", mode="before")
    @classmethod
    def _strict_level(cls, value):
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("level 必须是 1-6 的整数")
        return value

    @field_validator("*", mode="before")
    @classmethod
    def _reject_lone_surrogates(cls, value, info):
        if isinstance(value, str):
            for char in value:
                if 0xD800 <= ord(char) <= 0xDFFF:
                    raise ValueError("%s 包含非法 Unicode 代理项" % info.field_name)
        return value


def _has_lone_surrogate(value):
    return any(0xD800 <= ord(char) <= 0xDFFF for char in value)


def _is_usable_id(value):
    return (
        isinstance(value, str)
        and value != ""
        and not _has_lone_surrogate(value)
    )


def _safe_text(value):
    return str(value).encode("utf-8", "backslashreplace").decode("utf-8")


def _json_safe(value):
    """把校验错误里的孤立代理项转义，避免 JSONResponse 编码时再抛异常。"""
    if isinstance(value, str):
        return _safe_text(value)
    if isinstance(value, dict):
        return {_json_safe(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


async def _read_json(request: Request) -> Any:
    try:
        return await request.json()
    except Exception:
        return None


def _metadata_abstain(reason: str) -> dict:
    return {
        "verdict": 0,
        "winner": None,
        "rule_id": "R0b",
        "reason": reason,
        "trace": [
            {"rule": "R0", "hit": False, "detail": "has_conflict=1"},
            {"rule": "R0b", "hit": True, "detail": reason},
        ],
    }


def _clause_to_dict(clause: Clause) -> dict:
    return {
        "id": clause.id,
        "document_id": clause.document_id,
        "clause_no": clause.clause_no,
        "text": clause.text,
        "level": clause.level,
        "effective_date": (
            clause.effective_date.isoformat() if clause.effective_date else None
        ),
        "topic": clause.topic,
        "scope": clause.scope,
    }


def _arbitrate_by_ids(payload: Any, db: Session) -> dict:
    if not isinstance(payload, dict):
        return arbitrate(payload)
    flag = normalize_conflict_flag(payload.get("has_conflict"))
    if flag != 1:
        # flag == 0 → R0 (verdict 3)；flag is None → R0b (verdict 0)。
        return arbitrate(payload)

    clause_a_id = payload.get("clause_a_id")
    clause_b_id = payload.get("clause_b_id")
    if not _is_usable_id(clause_a_id) or not _is_usable_id(clause_b_id):
        return _metadata_abstain("clause_a_id 与 clause_b_id 必须是非空字符串")

    clause_a = db.get(Clause, clause_a_id)
    clause_b = db.get(Clause, clause_b_id)
    missing = [
        clause_id
        for clause_id, clause in ((clause_a_id, clause_a), (clause_b_id, clause_b))
        if clause is None
    ]
    if missing:
        return _metadata_abstain(
            "条款不存在：%s" % "、".join(_safe_text(clause_id) for clause_id in missing)
        )

    document_a = db.get(Document, clause_a.document_id)
    document_b = db.get(Document, clause_b.document_id)
    missing_documents = [
        clause.id
        for clause, document in ((clause_a, document_a), (clause_b, document_b))
        if document is None
    ]
    if missing_documents:
        return _metadata_abstain("条款所属文档不存在：%s" % "、".join(missing_documents))

    return arbitrate(
        {
            "has_conflict": 1,
            "clause_a": resolve_clause_metadata(clause_a, document_a),
            "clause_b": resolve_clause_metadata(clause_b, document_b),
        }
    )


def _create_clause(body: ClauseCreate, db: Session) -> dict:
    clause_id = body.id or uuid4().hex
    if db.get(Clause, clause_id) is not None:
        raise HTTPException(status_code=409, detail="条款已存在：%s" % clause_id)

    document_id = body.document_id
    if body.document is not None:
        document_id = body.document.id
    document = db.get(Document, document_id)
    if document is None:
        if body.document is None:
            raise HTTPException(status_code=400, detail="文档不存在：%s" % document_id)
        document = Document(**body.document.model_dump())
        db.add(document)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="文档写入冲突")

    clause = Clause(
        id=clause_id,
        document_id=document_id,
        clause_no=body.clause_no,
        text=body.text,
        level=body.level,
        effective_date=body.effective_date,
        topic=body.topic,
        scope=body.scope,
    )
    db.add(clause)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="条款或文档写入冲突")
    return {"id": clause_id}


def create_app(database_url: Optional[str] = None) -> FastAPI:
    url = database_url or os.environ.get("ARBITER_DATABASE_URL", DEFAULT_DATABASE_URL)
    engine = make_engine(url)
    init_db(engine)
    session_factory = create_session_factory(engine)

    app = FastAPI(title="效力仲裁引擎", version=__version__)
    app.state.engine = engine
    app.state.session_factory = session_factory

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": jsonable_encoder(_json_safe(exc.errors()))},
        )

    def get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    @app.post("/arbitrate")
    async def arbitrate_inline(request: Request) -> dict:
        return arbitrate(await _read_json(request))

    @app.post("/arbitrate/by-ids")
    async def arbitrate_by_ids(request: Request, db: Session = Depends(get_db)) -> dict:
        return _arbitrate_by_ids(await _read_json(request), db)

    @app.get("/clauses/{clause_id}")
    def get_clause(clause_id: str, db: Session = Depends(get_db)) -> dict:
        clause = db.get(Clause, clause_id)
        if clause is None:
            raise HTTPException(status_code=404, detail="条款不存在")
        return _clause_to_dict(clause)

    @app.post("/clauses")
    def create_clause_endpoint(
        body: ClauseCreate, db: Session = Depends(get_db)
    ) -> dict:
        return _create_clause(body, db)

    return app
