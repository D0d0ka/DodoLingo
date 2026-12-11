"""User account, profile and currency models."""
from __future__ import annotations

from datetime import datetime

from dodo.web import UserMixin

from ..extensions import db
from ..utils import level_progress, utcnow


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    total_xp = db.Column(db.Integer, nullable=False, default=0, index=True)
    current_streak = db.Column(db.Integer, nullable=False, default=0)
    longest_streak = db.Column(db.Integer, nullable=False, default=0)
    last_activity_date = db.Column(db.Date, nullable=True)
    active_course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="SET NULL"), nullable=True
    )
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    profile = db.relationship(
        "UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    currency = db.relationship(
        "UserCurrency", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    enrollments = db.relationship(
        "CourseEnrollment", back_populates="user", cascade="all, delete-orphan"
    )
    lesson_progress = db.relationship(
        "UserProgress", back_populates="user", cascade="all, delete-orphan"
    )
    attempts = db.relationship(
        "LessonAttempt", back_populates="user", cascade="all, delete-orphan"
    )
    achievements = db.relationship(
        "UserAchievement", back_populates="user", cascade="all, delete-orphan"
    )
    daily_activity = db.relationship(
        "DailyActivity", back_populates="user", cascade="all, delete-orphan"
    )
    inventory = db.relationship(
        "UserInventory", back_populates="user", cascade="all, delete-orphan"
    )
    vocabulary = db.relationship(
        "UserVocabulary", back_populates="user", cascade="all, delete-orphan"
    )
    active_course = db.relationship(
        "Course", foreign_keys=[active_course_id], post_update=True
    )

    # -- gamification helpers --------------------------------------------
    @property
    def level_info(self) -> dict:
        return level_progress(self.total_xp)

    @property
    def display_name(self) -> str:
        return self.profile.display_name if self.profile else self.username

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<User {self.username}>"


class UserProfile(db.Model):
    __tablename__ = "user_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    display_name = db.Column(db.String(60), nullable=True)
    bio = db.Column(db.String(280), nullable=True)
    avatar = db.Column(db.String(40), nullable=False, default="dodo")
    mascot_style = db.Column(db.String(40), nullable=False, default="classic")
    frame = db.Column(db.String(40), nullable=False, default="none")
    daily_goal_xp = db.Column(db.Integer, nullable=False, default=20)
    theme = db.Column(db.String(10), nullable=False, default="light")
    sound_enabled = db.Column(db.Boolean, nullable=False, default=True)
    public_profile = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="profile")

    @property
    def name(self) -> str:
        return self.display_name or self.user.username


class UserCurrency(db.Model):
    __tablename__ = "user_currency"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    coins = db.Column(db.Integer, nullable=False, default=0)
    total_coins_earned = db.Column(db.Integer, nullable=False, default=0)
    hearts = db.Column(db.Integer, nullable=False, default=5)
    hearts_updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    streak_freezes = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="currency")
