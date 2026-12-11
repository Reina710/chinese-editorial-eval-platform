from concurrent.futures import ThreadPoolExecutor
from os import getenv
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from moxian.app import create_app
from moxian.replay import apply_decisions, load_case


@pytest.fixture
def client(tmp_path):
    url = getenv("MOXIAN_TEST_DATABASE_URL") or "sqlite:///" + (tmp_path / "test.sqlite3").as_posix()
    with TestClient(create_app(url)) as api:
        yield api


def new_review(client):
    reply = client.post("/api/submissions", json={"message_id": uuid4().hex})
    assert reply.status_code == 201
    return reply.json()


def save(client, row, edit_id="already", action="accept", **extra):
    return client.patch(f"/api/reviews/{row['id']}/decisions/{edit_id}",
                        json={"expected_version": row["version"], "action": action, **extra})


def export(client, row):
    return client.post(f"/api/reviews/{row['id']}/export", json={"expected_version": row["version"]})


def test_parallel_submissions_share_one_record(client):
    body = {"message_id": uuid4().hex}
    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(lambda _: client.post("/api/submissions", json=body), range(8)))
    assert sorted(r.status_code for r in responses) == [200] * 7 + [201]
    assert len({r.json()["id"] for r in responses}) == 1
    assert sum(r.json()["reused"] for r in responses) == 7


def test_separate_messages_are_distinct(client):
    assert new_review(client)["id"] != new_review(client)["id"]


def test_stale_edits_and_exports_preserve_newer_decision(client):
    row = new_review(client)
    latest = save(client, row).json()
    assert save(client, row, action="reject").status_code == 409
    assert export(client, row).status_code == 409
    assert client.get("/api/reviews/" + row["id"]).json() == latest


def test_simultaneous_edits_use_one_version(client):
    row = new_review(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda action: save(client, row, action=action), ["accept", "reject"]))
    assert sorted(r.status_code for r in replies) == [200, 409]
    assert client.get("/api/reviews/" + row["id"]).json()["version"] == 2


def test_accept_preserves_newlines_and_context(client):
    row = new_review(client)
    for key in ("already", "again"):
        reply = save(client, row, key)
        assert reply.is_success
        row = reply.json()
    result = export(client, row).json()
    assert result["text"] == load_case()["expected_export"]
    assert result["first_export"]["decisions"] == row["decisions"]
    assert "第一批" in result["text"] and "\n\n" in result["text"]


def test_first_export_survives_later_manual_edit(client):
    row = new_review(client)
    row = save(client, row, action="reject").json()
    first = export(client, row).json()
    row = save(client, row, action="edit", replacement="已").json()
    latest = export(client, row).json()
    assert first["first_export"] == latest["first_export"]
    assert "以经" in first["text"] and "已经" in latest["text"]


def test_pending_edits_leave_original_text(client):
    row = new_review(client)
    assert export(client, row).json()["text"] == row["document"]


def test_unknown_edit_and_invalid_manual_input_do_not_mutate(client):
    row = new_review(client)
    original = client.get("/api/reviews/" + row["id"]).json()
    assert save(client, row, edit_id="missing").status_code == 404
    assert save(client, row, action="edit").status_code == 422
    assert save(client, row, replacement="改").status_code == 422
    assert client.get("/api/reviews/" + row["id"]).json() == original


def test_code_point_offsets_support_emoji_and_empty_replacement():
    doc = "📚书书\r\n\r\n见面"
    edits = [{"id": "duplicate", "start": 2, "end": 3, "before": "书", "after": ""}]
    assert apply_decisions(doc, edits, {"duplicate": {"action": "edit", "replacement": ""}}) == "📚书\r\n\r\n见面"


def test_browser_entry_and_example(client):
    assert "从来稿到终稿" in client.get("/").text
    assert client.get("/api/example").json()["document"] == load_case()["document"]
    assert client.get("/assets/app.js").is_success
