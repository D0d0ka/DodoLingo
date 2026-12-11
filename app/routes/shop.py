"""Virtual coin shop: consumables and cosmetic customization."""
from __future__ import annotations

from dodo.web import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from dodo.web import current_user, require_login as login_required

from ..constants import SHOP_CATEGORY_LABELS
from ..extensions import db
from ..models import ShopItem, UserInventory
from ..services import reward_service

shop_bp = Blueprint("shop", __name__)

CATEGORY_ORDER = ("hearts", "streak", "avatar", "mascot", "frame")
COSMETIC_TYPES = {"avatar", "mascot", "frame"}


def _wants_json() -> bool:
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.is_json
        or "application/json" in request.accept_mimetypes
    )


def _error(message: str, status: int = 400, code: str = "shop_error"):
    if _wants_json():
        return jsonify({"ok": False, "error": message, "code": code}), status
    flash(message, "error")
    return redirect(url_for("shop.index"))


def _state(user) -> dict:
    currency = reward_service.refresh_hearts(user)
    return {
        "coins": currency.coins,
        "hearts": currency.hearts,
        "streak_freezes": currency.streak_freezes,
    }


@shop_bp.route("/shop")
@login_required
def index():
    items = (
        ShopItem.query.filter_by(is_active=True)
        .order_by(ShopItem.sort_order, ShopItem.id)
        .all()
    )
    grouped = {category: [] for category in CATEGORY_ORDER}
    for item in items:
        grouped.setdefault(item.category, []).append(item)
    inventory = {
        row.item_id: row
        for row in UserInventory.query.filter_by(user_id=current_user.id).all()
    }
    equipped = {
        row.item.payload_type: row.item.payload_value
        for row in inventory.values()
        if row.item.payload_type in COSMETIC_TYPES and row.equipped
    }
    currency = reward_service.refresh_hearts(current_user)
    return render_template(
        "shop.html",
        grouped=grouped,
        categories=[(key, SHOP_CATEGORY_LABELS.get(key, key.title())) for key in CATEGORY_ORDER],
        inventory=inventory,
        equipped=equipped,
        currency=currency,
        cosmetic_types=COSMETIC_TYPES,
    )


@shop_bp.route("/shop/purchase/<int:item_id>", methods=["POST"])
@login_required
def purchase(item_id: int):
    item = db.session.get(ShopItem, item_id)
    if item is None or not item.is_active:
        return _error("That item is no longer available.", 404, "not_found")
    user = current_user
    currency = reward_service.refresh_hearts(user)

    if currency.coins < item.price_coins:
        return _error(
            f"You need {item.price_coins - currency.coins} more coins for that.", 409, "not_enough_coins"
        )

    existing = UserInventory.query.filter_by(user_id=user.id, item_id=item.id).first()
    if item.payload_type in COSMETIC_TYPES and existing:
        return _error("You already own that one. Try equipping it instead.", 409, "already_owned")

    max_hearts = int(current_app.config.get("HEARTS_MAX", 5))
    if item.payload_type == "hearts" and currency.hearts >= max_hearts:
        return _error("Your hearts are already full. Save your coins!", 409, "hearts_full")
    if item.payload_type == "streak_freeze" and currency.streak_freezes >= 5:
        return _error("You already have five streak freezes — plenty of protection!", 409, "freeze_full")

    if not reward_service.spend_coins(user, item.price_coins):
        return _error("Not enough coins for that purchase.", 409, "not_enough_coins")

    if existing is None:
        entry = UserInventory(user_id=user.id, item_id=item.id, quantity=1)
        db.session.add(entry)
    else:
        entry = existing
        entry.quantity = (entry.quantity or 0) + 1
    db.session.flush()

    if item.payload_type == "hearts":
        reward_service.add_hearts(user, item.effect_amount)
        message = f"Hearts topped up by {item.effect_amount}. Back to learning!"
    elif item.payload_type == "streak_freeze":
        currency.streak_freezes = (currency.streak_freezes or 0) + item.effect_amount
        message = f"Added {item.effect_amount} streak freeze{'s' if item.effect_amount != 1 else ''}."
    elif item.payload_type in COSMETIC_TYPES:
        field = {
            "avatar": "avatar",
            "mascot": "mascot_style",
            "frame": "frame",
        }[item.payload_type]
        setattr(user.profile, field, item.payload_value)
        for row in UserInventory.query.filter_by(user_id=user.id).all():
            if row.item.payload_type == item.payload_type:
                row.equipped = row.item_id == item.id
        entry.equipped = True
        message = f"{item.name} unlocked and equipped!"
    else:
        message = f"Purchased {item.name}."

    db.session.commit()
    state = _state(user)
    if _wants_json():
        return jsonify(
            {
                "ok": True,
                "message": message,
                "item": item.name,
                "inventory_id": entry.id,
                "item_id": item.id,
                "name": item.name,
                "icon": item.icon,
                "color": item.color,
                "payload_type": item.payload_type,
                "payload_value": item.payload_value,
                "quantity": entry.quantity,
                "equipped": item.payload_type in COSMETIC_TYPES,
                **state,
            }
        )
    flash(message, "success")
    return redirect(url_for("shop.index"))


@shop_bp.route("/shop/equip/<int:inventory_id>", methods=["POST"])
@login_required
def equip(inventory_id: int):
    entry = db.session.get(UserInventory, inventory_id)
    if entry is None or entry.user_id != current_user.id:
        return _error("You don't own that item.", 403, "forbidden")
    item = entry.item
    if item.payload_type not in COSMETIC_TYPES:
        return _error("That item can't be equipped.", 400, "not_equippable")
    field = {"avatar": "avatar", "mascot": "mascot_style", "frame": "frame"}[item.payload_type]
    setattr(current_user.profile, field, item.payload_value)
    for row in UserInventory.query.filter_by(user_id=current_user.id).all():
        if row.item.payload_type == item.payload_type:
            row.equipped = row.id == entry.id
    db.session.commit()
    message = f"{item.name} equipped!"
    if _wants_json():
        return jsonify({"ok": True, "message": message, "type": item.payload_type, "value": item.payload_value})
    flash(message, "success")
    return redirect(url_for("shop.index"))
