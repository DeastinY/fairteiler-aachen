import datetime as dt

from fastapi.testclient import TestClient
from sqlalchemy import select

from app import demo, push
from app.main import create_app
from app.models import Report, UsageCounter
from app.push import PushSettings
from app.seed import load_seed

from conftest import SEED_PATH


def _demo_client(engine, session_factory):
    settings = PushSettings(public_key="pk", private_key="sk", subject="mailto:x@example.org")
    application = create_app(
        engine=engine, session_factory=session_factory, push_settings=settings, demo=True
    )
    with session_factory() as session:
        load_seed(session, SEED_PATH)
        demo.populate(session)
        session.commit()
    return TestClient(application)


def test_health_reports_demo_flag(client, engine, session_factory):
    assert client.get("/api/health").json() == {"status": "ok", "demo": False}
    assert _demo_client(engine, session_factory).get("/api/health").json()["demo"] is True


def test_populate_gives_live_looking_data(engine, session_factory):
    client = _demo_client(engine, session_factory)
    items = client.get("/api/fairteiler").json()
    states = {i["status"]["state"] for i in items}
    assert "etwas_da" in states and "leer" in states
    assert sum(1 for i in items if i["status"]["state"] == "etwas_da") >= 3
    stats = client.get("/api/stats").json()
    assert stats["reports7d"] > 50
    assert all(day["listViews"] > 0 for day in stats["usage14d"])
    assert stats["pushSubscriptions"] == demo.DEMO_PUSH_SUBSCRIPTIONS


def test_populate_replaces_instead_of_accumulating(engine, session_factory):
    with session_factory() as session:
        load_seed(session, SEED_PATH)
        first = demo.populate(session)
        second = demo.populate(session)
        session.commit()
        assert first == second
        assert len(session.scalars(select(Report)).all()) == second
        assert len(session.scalars(select(UsageCounter)).all()) == 28


def test_populate_never_in_the_future(engine, session_factory):
    now = dt.datetime.now(dt.timezone.utc)
    with session_factory() as session:
        load_seed(session, SEED_PATH)
        demo.populate(session, now=now)
        latest = max(r.created_at for r in session.scalars(select(Report)))
    assert latest <= now.replace(tzinfo=None)


def test_demo_sends_no_push(engine, session_factory, monkeypatch):
    sent = []
    monkeypatch.setattr(push, "_send_webpush", lambda *a, **k: sent.append(a))
    monkeypatch.setattr(push, "notify_report", lambda *a, **k: sent.append(a))
    client = _demo_client(engine, session_factory)
    fid = client.get("/api/fairteiler").json()[0]["id"]
    client.put(
        "/api/push/subscription",
        headers={"X-Device-Id": "demo-device"},
        json={
            "subscription": {"endpoint": "https://push.example/1", "keys": {"p256dh": "a", "auth": "b"}},
            "fairteilerIds": [fid],
            "emptyAlerts": True,
        },
    )
    response = client.post(
        f"/api/fairteiler/{fid}/reports",
        headers={"X-Device-Id": "someone-new"},
        json={"type": "brought", "tags": ["obst"]},
    )
    assert response.status_code == 201
    assert sent == []


def test_demo_db_url_never_equals_real(monkeypatch):
    monkeypatch.delenv("FAIRTEILER_DEMO_DB", raising=False)
    real = "sqlite:////home/x/fairteiler/data/fairteiler.db"
    assert demo.db_url(real) == "sqlite:////home/x/fairteiler/data/fairteiler-demo.db"
    monkeypatch.setenv("FAIRTEILER_DEMO", "1")
    assert demo.enabled()


def test_trickle_adds_a_fresh_report_without_push(engine, session_factory, monkeypatch):
    import random

    sent = []
    monkeypatch.setattr(push, "_send_webpush", lambda *a, **k: sent.append(a))
    client = _demo_client(engine, session_factory)
    before = client.get("/api/stats").json()
    now = dt.datetime.now(dt.timezone.utc)
    with session_factory() as session:
        report = demo.trickle(session, random.Random(1), now=now)
        session.commit()
    assert report is not None
    assert report.created_at == now.replace(tzinfo=None)
    after = client.get("/api/stats").json()
    assert after["reports7d"] == before["reports7d"] + 1
    assert after["usage14d"][-1]["listViews"] > before["usage14d"][-1]["listViews"]
    assert sent == []
