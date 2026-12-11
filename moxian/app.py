"""Runnable single-user showcase. Both databases use the same review contract."""
import hashlib
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Column, Integer, MetaData, String, Table, create_engine, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.pool import StaticPool

from .replay import apply_decisions, load_case

STATIC = Path(__file__).with_name("static")
metadata = MetaData()
reviews = Table(
    "showcase_reviews", metadata,
    Column("id", String(64), primary_key=True),
    Column("message_id", String(64), nullable=False),
    Column("version", Integer, nullable=False),
    Column("case_data", JSON, nullable=False),
    Column("decisions", JSON, nullable=False),
    Column("first_export", JSON(none_as_null=True)),
)


class Submission(BaseModel):
    message_id: str = Field(default="book-exchange", pattern=r"^[A-Za-z0-9_-]{1,64}$")


class Version(BaseModel):
    expected_version: int = Field(ge=1)


class Decision(Version):
    action: Literal["accept", "reject", "edit"]
    replacement: str | None = Field(default=None, max_length=100)


def conflict():
    return HTTPException(409, "这篇稿件已有新版本，请刷新后再保存。")


def read_review(connection, review_id):
    row = connection.execute(select(reviews).where(reviews.c.id == review_id)).mappings().first()
    if row is None:
        raise HTTPException(404, "未找到本篇审稿记录。")
    return dict(row)


def public_review(row):
    case = row["case_data"]
    return {"id": row["id"], "message_id": row["message_id"], "version": row["version"],
            "title": case["title"], "document": case["document"], "format_checks": case["format_checks"],
            "risk": case["risk"], "edits": case["edits"], "decisions": row["decisions"],
            "first_export": row["first_export"]}


def create_app(database_url=None):
    url = database_url or os.getenv("MOXIAN_DATABASE_URL") or "sqlite:///./moxian-demo.sqlite3"
    options = {}
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False, "timeout": 15}
        if url.endswith((":memory:", "://")):
            options["poolclass"] = StaticPool
    engine = create_engine(url, **options)
    inserts = {"postgresql": pg_insert, "sqlite": sqlite_insert}
    if engine.dialect.name not in inserts:
        raise ValueError("Use SQLite or PostgreSQL for this replay.")

    @asynccontextmanager
    async def lifespan(_):
        metadata.create_all(engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="中文稿件审校评测平台 · 公开回放", lifespan=lifespan)
    app.mount("/assets", StaticFiles(directory=STATIC), name="assets")

    @app.get("/", include_in_schema=False)
    def desk():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/example")
    def example():
        case = load_case()
        return {key: case[key] for key in ("title", "message_id", "document")}

    @app.post("/api/submissions")
    def submit(body: Submission, response: Response):
        case = load_case()
        identity = json.dumps(["demo-account", body.message_id, case["document"]], ensure_ascii=False)
        review_id = hashlib.sha256(identity.encode()).hexdigest()
        insert = inserts[engine.dialect.name](reviews).values(
            id=review_id, message_id=body.message_id, version=1, decisions={}, case_data=case
        ).on_conflict_do_nothing(index_elements=[reviews.c.id]).returning(reviews.c.id)
        with engine.begin() as db:
            created = db.execute(insert).scalar_one_or_none() is not None
            row = read_review(db, review_id)
        response.status_code = 201 if created else 200
        return {**public_review(row), "reused": not created}

    @app.get("/api/reviews/{review_id}")
    def get_review(review_id: str):
        with engine.connect() as db:
            return public_review(read_review(db, review_id))

    @app.patch("/api/reviews/{review_id}/decisions/{edit_id}")
    def decide(review_id: str, edit_id: str, body: Decision):
        if (body.action == "edit") != (body.replacement is not None):
            raise HTTPException(422, "手改需提供替换文本，采纳和拒绝直接使用原建议。")
        with engine.begin() as db:
            row = read_review(db, review_id)
            if row["version"] != body.expected_version:
                raise conflict()
            if edit_id not in {edit["id"] for edit in row["case_data"]["edits"]}:
                raise HTTPException(404, "本篇没有这条建议。")
            decision = {"action": body.action}
            if body.action == "edit":
                decision["replacement"] = body.replacement
            decisions = {**row["decisions"], edit_id: decision}
            changed = db.execute(update(reviews).where(
                reviews.c.id == review_id, reviews.c.version == body.expected_version
            ).values(decisions=decisions, version=body.expected_version + 1))
            if changed.rowcount != 1:
                raise conflict()
            return public_review(read_review(db, review_id))

    @app.post("/api/reviews/{review_id}/export")
    def export(review_id: str, body: Version):
        with engine.begin() as db:
            row = read_review(db, review_id)
            if row["version"] != body.expected_version:
                raise conflict()
            case = row["case_data"]
            text = apply_decisions(case["document"], case["edits"], row["decisions"])
            snapshot = {"version": row["version"], "decisions": row["decisions"], "text": text,
                        "at": datetime.now(timezone.utc).isoformat()}
            db.execute(update(reviews).where(
                reviews.c.id == review_id, reviews.c.version == body.expected_version,
                reviews.c.first_export.is_(None)
            ).values(first_export=snapshot))
            current = read_review(db, review_id)
            if current["version"] != body.expected_version:
                raise conflict()
            return {"text": text, "version": current["version"], "first_export": current["first_export"]}

    return app


app = create_app()
