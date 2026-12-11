"""Service-local configuration; shared account/session security belongs to DodoStack."""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / 'instance'


class Config:
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DODOLINGO_DATABASE_URL', f'sqlite:///{INSTANCE_DIR / "dodolingo.db"}')
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}
    WTF_CSRF_ENABLED = True
    MAX_CONTENT_LENGTH = 1024 * 1024
    HEARTS_MAX = 5
    HEART_REFILL_MINUTES = 20
    STARTING_COINS = 100
    DAILY_GOAL_OPTIONS = (10, 20, 30, 50)
    AUTO_INIT_DB = True


class TestingConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = 'sqlite://'
    AUTO_INIT_DB = False


def get_config(name=None):
    return TestingConfig if name == 'testing' else Config
