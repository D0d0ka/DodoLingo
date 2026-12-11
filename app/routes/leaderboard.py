"""Weekly and all-time XP leaderboards using public profile data only."""
from __future__ import annotations

from datetime import timedelta

from dodo.web import Blueprint, render_template, request
from dodo.web import current_user, require_login as login_required
from sqlalchemy import func

from ..extensions import db
from ..identity import linked_profile_ids
from ..models import DailyActivity, User, UserProfile
from ..utils import utc_today

leaderboard_bp = Blueprint("leaderboard", __name__)


@leaderboard_bp.route("/leaderboard")
@login_required
def index():
    period = request.args.get("period", "week")
    if period not in ("week", "all"):
        period = "week"
    today = utc_today()
    week_start = today - timedelta(days=today.weekday())

    if period == "week":
        weekly = (
            db.session.query(
                DailyActivity.user_id.label("uid"),
                func.sum(DailyActivity.xp_earned).label("xp"),
            )
            .filter(DailyActivity.activity_date >= week_start)
            .group_by(DailyActivity.user_id)
            .subquery()
        )
        period_xp = func.coalesce(weekly.c.xp, 0)
        query = (
            db.session.query(User, period_xp.label("period_xp"))
            .join(UserProfile, UserProfile.user_id == User.id)
            .outerjoin(weekly, weekly.c.uid == User.id)
            .filter(UserProfile.public_profile.is_(True), User.id.in_(linked_profile_ids()))
            .order_by(period_xp.desc(), User.total_xp.desc(), User.id.asc())
        )
    else:
        query = (
            db.session.query(User, User.total_xp.label("period_xp"))
            .join(UserProfile, UserProfile.user_id == User.id)
            .filter(UserProfile.public_profile.is_(True), User.id.in_(linked_profile_ids()))
            .order_by(User.total_xp.desc(), User.id.asc())
        )

    rows = query.limit(100).all()
    entries = []
    for index, (user, xp) in enumerate(rows, start=1):
        entries.append(
            {
                "rank": index,
                "user": user,
                "xp": int(xp or 0),
                "level": user.level_info,
                "is_me": user.id == current_user.id,
            }
        )
    podium = entries[:3]
    rest = entries[3:]
    my_entry = next((entry for entry in entries if entry["is_me"]), None)

    my_week_xp = (
        db.session.query(func.coalesce(func.sum(DailyActivity.xp_earned), 0))
        .filter(
            DailyActivity.user_id == current_user.id,
            DailyActivity.activity_date >= week_start,
        )
        .scalar()
        or 0
    )
    is_public = bool(current_user.profile and current_user.profile.public_profile)

    return render_template(
        "leaderboard.html",
        period=period,
        entries=entries,
        podium=podium,
        rest=rest,
        my_entry=my_entry,
        my_week_xp=my_week_xp,
        is_public=is_public,
        week_start=week_start,
        public_count=len(entries),
    )
