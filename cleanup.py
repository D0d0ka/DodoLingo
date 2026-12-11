"""Offline SQLite compaction only; keep all learning records and avoid app imports."""
from pathlib import Path
import os
import sys

# Standard installed-service layout; external source checkouts can set PYTHONPATH.
workspace = Path(__file__).resolve().parents[2]
if (workspace / 'dodo').is_dir() and str(workspace) not in sys.path:
    sys.path.insert(0, str(workspace))

from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from dodo.cleanup import compact_only, main

BASE = Path(__file__).resolve().parent


def database_path():
    if (workspace / 'dodo').is_dir():
        load_dotenv(workspace / '.env')
    load_dotenv(BASE / '.env')
    try:
        url = make_url(os.environ.get('DODOLINGO_DATABASE_URL') or f'sqlite:///{BASE / "instance/dodolingo.db"}')
    except ArgumentError:
        raise ValueError('Invalid Dodolingo database configuration') from None
    if url.drivername not in {'sqlite', 'sqlite+pysqlite'} or url.database in (None, '', ':memory:') or url.query:
        raise ValueError('Cleanup requires a file-based SQLite database without URI options')
    return BASE / 'instance' / url.database


def cleanup(context):
    compact_only(database_path(), context)


if __name__ == '__main__':
    raise SystemExit(main(cleanup, 'Dodolingo cleanup'))
