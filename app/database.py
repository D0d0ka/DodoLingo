"""Portable Alembic startup; all migration paths are relative to the service."""
from __future__ import annotations

from threading import RLock

from alembic import command
from alembic.config import Config
from dodo.web import current_app

from .config import BASE_DIR
from .extensions import db

_lock = RLock()


def upgrade_schema(revision: str = 'head') -> None:
    config = Config(str(BASE_DIR / 'migrations' / 'alembic.ini'))
    config.set_main_option('script_location', str(BASE_DIR / 'migrations'))
    config.attributes['target_metadata'] = db.Model.metadata
    with db.engine.begin() as connection:
        config.attributes['connection'] = connection
        command.upgrade(config, revision)


def initialize() -> None:
    """Initialize once, on first authenticated use, without import-time database I/O."""
    if not current_app.config.get('AUTO_INIT_DB') or current_app.state.get('database_ready'):
        return
    with _lock:
        if current_app.state.get('database_ready'):
            return
        upgrade_schema()
        from .seed import seed_database
        seed_database()
        current_app.state['database_ready'] = True
