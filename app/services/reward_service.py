"""Gamification rules. Every reward is computed and persisted server-side."""
from __future__ import annotations

from datetime import timedelta

from dodo.web import current_app
from sqlalchemy import func

from ..extensions import db
from ..models import (
    Achievement,
    DailyActivity,
    LessonAttempt,
    UserAchievement,
    UserCurrency,
    UserProgress,
    UserVocabulary,
)
from ..utils import streak_status, utc_today, utcnow


def get_currency(user, create: bool = True) -> UserCurrency:
    currency = user.currency
    if currency is None and create:
        currency = UserCurrency(
            user_id=user.id,
            coins=current_app.config.get("STARTING_COINS", 100),
            total_coins_earned=current_app.config.get("STARTING_COINS", 100),
            hearts=current_app.config.get("HEARTS_MAX", 5),
            hearts_updated_at=utcnow(),
        )
        db.session.add(currency)
        db.session.flush()
        user.currency = currency
    return currency


def hearts_config() -> tuple[int, timedelta]:
    max_hearts = int(current_app.config.get("HEARTS_MAX", 5))
    interval = timedelta(minutes=int(current_app.config.get("HEART_REFILL_MINUTES", 20)))
    return max_hearts, interval


def refresh_hearts(user) -> UserCurrency:
    """Regenerate hearts lazily, the same way mobile games do."""
    currency = get_currency(user)
    max_hearts, interval = hearts_config()
    now = utcnow()
    if currency.hearts >= max_hearts:
        currency.hearts = max_hearts
        if currency.hearts_updated_at is None:
            currency.hearts_updated_at = now
        return currency
    if currency.hearts_updated_at is None:
        currency.hearts_updated_at = now
        return currency
    elapsed = now - currency.hearts_updated_at
    gained = int(elapsed.total_seconds() // interval.total_seconds())
    if gained > 0:
        currency.hearts = min(max_hearts, currency.hearts + gained)
        if currency.hearts >= max_hearts:
            currency.hearts_updated_at = now
        else:
            currency.hearts_updated_at = currency.hearts_updated_at + (interval * gained)
    return currency


def seconds_until_next_heart(user) -> int:
    currency = refresh_hearts(user)
    max_hearts, interval = hearts_config()
    if currency.hearts >= max_hearts:
        return 0
    if not currency.hearts_updated_at:
        return int(interval.total_seconds())
    elapsed = (utcnow() - currency.hearts_updated_at).total_seconds()
    remaining = interval.total_seconds() - (elapsed % interval.total_seconds())
    return max(1, int(remaining))


def spend_heart(user, amount: int = 1) -> bool:
    currency = refresh_hearts(user)
    if currency.hearts < amount:
        return False
    if currency.hearts == hearts_config()[0]:
        currency.hearts_updated_at = utcnow()
    currency.hearts -= amount
    db.session.flush()
    return True


def add_hearts(user, amount: int) -> UserCurrency:
    currency = refresh_hearts(user)
    max_hearts, _ = hearts_config()
    if currency.hearts < max_hearts:
        currency.hearts = min(max_hearts, currency.hearts + max(0, amount))
    if currency.hearts >= max_hearts:
        currency.hearts_updated_at = utcnow()
    db.session.flush()
    return currency


def fill_hearts(user) -> UserCurrency:
    currency = refresh_hearts(user)
    max_hearts, _ = hearts_config()
    currency.hearts = max_hearts
    currency.hearts_updated_at = utcnow()
    db.session.flush()
    return currency


def award_coins(user, amount: int, *, count_towards_total: bool = True) -> int:
    amount = max(0, int(amount or 0))
    if not amount:
        return 0
    currency = get_currency(user)
    currency.coins += amount
    if count_towards_total:
        currency.total_coins_earned += amount
    db.session.flush()
    return amount


def spend_coins(user, amount: int) -> bool:
    amount = max(0, int(amount or 0))
    currency = get_currency(user)
    if currency.coins < amount:
        return False
    currency.coins -= amount
    db.session.flush()
    return True


def award_xp(user, amount: int) -> int:
    amount = max(0, int(amount or 0))
    if amount:
        user.total_xp = (user.total_xp or 0) + amount
        db.session.flush()
    return amount


def record_daily_activity(user, xp: int, lessons: int, goal_xp: int) -> DailyActivity:
    today = utc_today()
    activity = DailyActivity.query.filter_by(user_id=user.id, activity_date=today).first()
    if not activity:
        activity = DailyActivity(
            user_id=user.id,
            activity_date=today,
            xp_earned=0,
            lessons_completed=0,
            goal_xp=goal_xp,
        )
        db.session.add(activity)
    activity.record(xp, lessons, goal_xp)
    db.session.flush()
    return activity


def apply_streak(user, currency: UserCurrency | None = None, today=None) -> dict:
    today = today or utc_today()
    currency = currency or get_currency(user)
    status = streak_status(user.last_activity_date, today, currency.streak_freezes or 0)
    if status["freezes_used"]:
        currency.streak_freezes = max(0, currency.streak_freezes - status["freezes_used"])
    if status["action"] == "keep":
        return status
    if status["action"] in ("start", "reset"):
        user.current_streak = 1
    else:  # extend / freeze
        user.current_streak = (user.current_streak or 0) + 1
    user.last_activity_date = today
    user.longest_streak = max(user.longest_streak or 0, user.current_streak or 0)
    db.session.flush()
    return status


def _achievement_metrics(user) -> dict:
    lessons_completed = (
        db.session.query(func.count(UserProgress.id))
        .filter(UserProgress.user_id == user.id, UserProgress.status == "completed")
        .scalar()
        or 0
    )
    perfect_lessons = (
        db.session.query(func.count(func.distinct(LessonAttempt.lesson_id)))
        .filter(
            LessonAttempt.user_id == user.id,
            LessonAttempt.status == "completed",
            LessonAttempt.mistake_count == 0,
        )
        .scalar()
        or 0
    )
    words_learned = (
        db.session.query(func.count(UserVocabulary.id))
        .filter(UserVocabulary.user_id == user.id)
        .scalar()
        or 0
    )
    return {
        "lessons_completed": lessons_completed,
        "xp_total": user.total_xp or 0,
        "streak": user.current_streak or 0,
        "perfect_lessons": perfect_lessons,
        "words_learned": words_learned,
        "level": user.level_info["level"],
    }


def achievement_metrics(user) -> dict:
    """Public alias used by profile/achievement pages."""
    return _achievement_metrics(user)


def evaluate_achievements(user) -> list[dict]:
    """Unlock any newly-earned achievements and return them for the UI.

    Runs a couple of passes so XP rewards from one achievement can satisfy
    another at the same checkpoint without waiting for the next lesson.
    """
    unlocked = []
    seen_ids: set[int] = set()
    for _ in range(3):
        earned_ids = {
            row.achievement_id
            for row in UserAchievement.query.filter_by(user_id=user.id).all()
        }
        earned_ids |= seen_ids
        metrics = _achievement_metrics(user)
        newly = []
        for achievement in Achievement.query.order_by(Achievement.sort_order).all():
            if achievement.id in earned_ids:
                continue
            metric = metrics.get(achievement.criteria_type)
            if metric is not None and metric >= achievement.threshold:
                newly.append(achievement)
        if not newly:
            break
        for achievement in newly:
            seen_ids.add(achievement.id)
            db.session.add(
                UserAchievement(user_id=user.id, achievement_id=achievement.id)
            )
            award_coins(user, achievement.reward_coins)
            award_xp(user, achievement.reward_xp)
            unlocked.append(
                {
                    "code": achievement.code,
                    "name": achievement.name,
                    "description": achievement.description,
                    "icon": achievement.icon,
                    "rarity": achievement.rarity,
                    "reward_coins": achievement.reward_coins,
                    "reward_xp": achievement.reward_xp,
                }
            )
        db.session.flush()
    return unlocked
