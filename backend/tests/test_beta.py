import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.seed import load_seed

from conftest import SEED_PATH

HEADERS = {"X-Device-Id": "beta-tester"}


@pytest.fixture()
def beta(engine, session_factory, client):
    ids = [item["id"] for item in client.get("/api/fairteiler").json()]
    open_id, closed_id = ids[0], ids[1]
    # a real report on the closed one before the beta started
    assert client.post(
        f"/api/fairteiler/{closed_id}/reports", headers={"X-Device-Id": "earlier"},
        json={"type": "brought", "tags": ["obst"]},
    ).status_code == 201
    application = create_app(
        engine=engine, session_factory=session_factory, beta_ids={open_id}
    )
    with session_factory() as session:
        load_seed(session, SEED_PATH)
        session.commit()
    return TestClient(application), open_id, closed_id


def test_without_beta_everything_is_available(client):
    assert all(item["available"] for item in client.get("/api/fairteiler").json())


def test_list_and_detail_mark_availability(beta):
    client, open_id, closed_id = beta
    by_id = {item["id"]: item for item in client.get("/api/fairteiler").json()}
    assert by_id[open_id]["available"] is True
    closed = by_id[closed_id]
    assert closed["available"] is False
    assert closed["status"]["state"] == "keine_meldung"  # old report hidden
    assert sum(closed["activity7d"]) == 0
    detail = client.get(f"/api/fairteiler/{closed_id}").json()
    assert detail["available"] is False and detail["reports"] == []


def test_reports_only_for_beta_fairteiler(beta):
    client, open_id, closed_id = beta
    body = {"type": "brought", "tags": ["obst"]}
    refused = client.post(f"/api/fairteiler/{closed_id}/reports", headers=HEADERS, json=body)
    assert refused.status_code == 403
    assert "UNVERPACKT" in refused.json()["detail"]
    assert client.post(f"/api/fairteiler/{open_id}/reports", headers=HEADERS, json=body).status_code == 201


def test_stats_count_only_beta_fairteiler(beta):
    client, _, _ = beta
    stats = client.get("/api/stats").json()
    assert stats["fairteilerTotal"] == 1
    assert stats["reports7d"] == 0  # the closed one's report is not counted
