"""Explicit, one-to-one mapping from shared accounts to local learning profiles."""
from __future__ import annotations

from sqlalchemy import select
from dodo.orm import Profiles

from .extensions import db
from .models import User, UserCurrency, UserProfile


def create_profile(account):
    return User(username=profiles.username(account),
                email=f'{account["id"]}@accounts.dodostack.invalid', password_hash='',
                profile=UserProfile(display_name=account['username'], daily_goal_xp=20),
                currency=UserCurrency(coins=100, total_coins_earned=100, hearts=5))


profiles = Profiles(db, User, create_profile)


def load_profile(account):
    from .database import initialize
    initialize()
    return profiles(account)


def linked_profile_ids():
    return select(profiles.links.c.profile_id).where(profiles.links.c.profile_id.is_not(None))


def is_linked(profile_id: int) -> bool:
    return db.session.execute(select(profiles.links.c.account_id).where(
        profiles.links.c.profile_id == profile_id)).first() is not None
