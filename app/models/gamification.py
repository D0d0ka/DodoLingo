"""Achievements, shop and inventory models."""
from __future__ import annotations

from ..extensions import db
from ..utils import utcnow

ACHIEVEMENT_CRITERIA = (
    "lessons_completed",
    "xp_total",
    "streak",
    "perfect_lessons",
    "words_learned",
    "level",
)

SHOP_CATEGORIES = ("hearts", "streak", "avatar", "mascot", "boost")


class Achievement(db.Model):
    __tablename__ = "achievements"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(280), nullable=False)
    icon = db.Column(db.String(16), nullable=False, default="🏅")
    category = db.Column(db.String(30), nullable=False, default="milestone")
    criteria_type = db.Column(db.String(30), nullable=False)
    threshold = db.Column(db.Integer, nullable=False, default=1)
    reward_coins = db.Column(db.Integer, nullable=False, default=0)
    reward_xp = db.Column(db.Integer, nullable=False, default=0)
    rarity = db.Column(db.String(20), nullable=False, default="common")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user_achievements = db.relationship(
        "UserAchievement", back_populates="achievement", cascade="all, delete-orphan"
    )


class UserAchievement(db.Model):
    __tablename__ = "user_achievements"
    __table_args__ = (
        db.UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    achievement_id = db.Column(
        db.Integer,
        db.ForeignKey("achievements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    unlocked_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="achievements")
    achievement = db.relationship("Achievement", back_populates="user_achievements")


class ShopItem(db.Model):
    __tablename__ = "shop_items"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(280), nullable=False)
    category = db.Column(db.String(30), nullable=False, index=True)
    price_coins = db.Column(db.Integer, nullable=False)
    icon = db.Column(db.String(16), nullable=False, default="🎁")
    payload_type = db.Column(db.String(30), nullable=False)
    payload_value = db.Column(db.String(80), nullable=True)
    effect_amount = db.Column(db.Integer, nullable=False, default=0)
    color = db.Column(db.String(16), nullable=False, default="#14b8a6")
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    inventory_entries = db.relationship(
        "UserInventory", back_populates="item", cascade="all, delete-orphan"
    )


class UserInventory(db.Model):
    __tablename__ = "user_inventory"
    __table_args__ = (
        db.UniqueConstraint("user_id", "item_id", name="uq_inventory_user_item"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id = db.Column(
        db.Integer, db.ForeignKey("shop_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity = db.Column(db.Integer, nullable=False, default=1)
    equipped = db.Column(db.Boolean, nullable=False, default=False)
    purchased_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="inventory")
    item = db.relationship("ShopItem", back_populates="inventory_entries")
