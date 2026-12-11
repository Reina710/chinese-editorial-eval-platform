"""Run the public API end to end on a fresh temporary database."""
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from moxian.app import create_app
from moxian.replay import load_case


def main():
    case = load_case()
    with TemporaryDirectory() as directory:
        url = "sqlite:///" + (Path(directory) / "demo.sqlite3").as_posix()
        with TestClient(create_app(url)) as client:
            first = client.post("/api/submissions", json={"message_id": case["message_id"]})
            first.raise_for_status()
            review = first.json()
            second = client.post("/api/submissions", json={"message_id": case["message_id"]})
            second.raise_for_status()
            assert first.status_code == 201 and second.status_code == 200
            assert second.json()["id"] == review["id"] and second.json()["reused"]
            print("两次送审返回同一条记录", review["id"][:12])
            print("合规提示", review["risk"]["note"])
            for edit in review["edits"]:
                resp = client.patch(f"/api/reviews/{review['id']}/decisions/{edit['id']}",
                                    json={"expected_version": review["version"], "action": "accept"})
                resp.raise_for_status()
                review = resp.json()
            exported = client.post(f"/api/reviews/{review['id']}/export",
                                   json={"expected_version": review["version"]})
            exported.raise_for_status()
            result = exported.json()
            assert result["text"] == case["expected_export"]
            assert len(result["first_export"]["decisions"]) == 2
            print("已采纳两条修改，终稿与验收样稿逐字一致。\n")
            print(result["text"])


if __name__ == "__main__":
    main()
