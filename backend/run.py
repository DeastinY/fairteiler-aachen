"""Dev entrypoint: `.venv/bin/python run.py` (or uvicorn run:app)."""

import os
import pathlib

from app.db import make_engine, make_session_factory
from app.main import create_app
from app.push import PushSettings
from app.seed import load_seed

BASE = pathlib.Path(__file__).resolve().parent
DB_URL = os.environ.get("FAIRTEILER_DB", f"sqlite:///{BASE / 'fairteiler.db'}")

from app import demo  # noqa: E402

DEMO = demo.enabled()
if DEMO:  # separate database: real reports are never touched in demo mode
    DB_URL = demo.db_url(DB_URL)


def push_settings_from_env() -> PushSettings | None:
    private = os.environ.get("VAPID_PRIVATE_KEY")
    public = os.environ.get("VAPID_PUBLIC_KEY")
    if not (private and public):
        return None
    return PushSettings(
        public_key=public,
        private_key=private,
        subject=os.environ.get("VAPID_SUBJECT", "mailto:admin@example.org"),
    )


def beta_ids_from_env() -> set[int] | None:
    """FAIRTEILER_BETA_IDS=3465 limits the app to those Fairteiler; unset = all."""
    raw = os.environ.get("FAIRTEILER_BETA_IDS", "").strip()
    if not raw:
        return None
    return {int(part) for part in raw.split(",") if part.strip()}


# keep fetched photos beside the database, outside the repo working tree
from app import photos as _photos  # noqa: E402

_photos.CACHE_DIR = pathlib.Path(
    os.environ.get("FAIRTEILER_PHOTO_CACHE", str(BASE / "photo-cache"))
)

engine = make_engine(DB_URL)
from app.db import migrate  # noqa: E402

migrate(engine)
session_factory = make_session_factory(engine)
with session_factory() as session:
    load_seed(session, BASE / "seed" / "fairteiler.json")
    if DEMO:
        demo.populate(session)
    session.commit()

app = create_app(
    engine=engine,
    session_factory=session_factory,
    push_settings=push_settings_from_env(),
    demo=DEMO,
    beta_ids=beta_ids_from_env(),
)

if DEMO:  # a new fake report every few minutes keeps the demo looking used
    demo.start_trickle(session_factory)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))
