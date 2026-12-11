"""Profile, statistics, achievements and settings."""
from __future__ import annotations

from dodo.web import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from dodo.web import current_user, require_login as login_required
from sqlalchemy import func

from ..constants import (
    AVATARS,
    DAILY_GOAL_OPTIONS,
    DEFAULT_AVATARS,
    DEFAULT_FRAMES,
    DEFAULT_MASCOT_STYLES,
    FRAMES,
    MASCOT_STYLES,
)
from ..extensions import db
from ..forms import SettingsForm
from ..models import (
    Achievement,
    LessonAttempt,
    ShopItem,
    User,
    UserAchievement,
    UserInventory,
)
from ..services import progress_service, reward_service

profile_bp = Blueprint("profile", __name__)


def _owned_cosmetics(user) -> dict[str, set[str]]:
    owned = {"avatar": set(), "mascot": set(), "frame": set()}
    rows = (
        UserInventory.query.join(ShopItem)
        .filter(UserInventory.user_id == user.id)
        .all()
    )
    for row in rows:
        if row.item.payload_type in owned and row.item.payload_value:
            owned[row.item.payload_type].add(row.item.payload_value)
    return owned


def _profile_stats(user) -> dict:
    perfect = (
        db.session.query(func.count(func.distinct(LessonAttempt.lesson_id)))
        .filter(
            LessonAttempt.user_id == user.id,
            LessonAttempt.status == "completed",
            LessonAttempt.mistake_count == 0,
        )
        .scalar()
        or 0
    )
    app_achievements = (
        UserAchievement.query.join(Achievement)
        .filter(UserAchievement.user_id == user.id)
        .order_by(UserAchievement.unlocked_at.desc())
        .all()
    )
    return {
        "lessons_completed": progress_service.total_lessons_completed(user),
        "words_learned": progress_service.learned_word_count(user),
        "perfect_lessons": perfect,
        "achievements": app_achievements,
        "achievement_count": len(app_achievements),
    }


@profile_bp.route("/profile")
@login_required
def own():
    user = current_user
    attempts = (
        LessonAttempt.query.filter_by(user_id=user.id, status="completed")
        .order_by(LessonAttempt.completed_at.desc())
        .limit(10)
        .all()
    )
    summaries = [
        progress_service.course_summary(user, enrollment.course)
        for enrollment in user.enrollments
        if enrollment.course.is_published
    ]
    return render_template(
        "profile.html",
        profile_user=user,
        is_own_profile=True,
        stats=_profile_stats(user),
        attempts=attempts,
        summaries=summaries,
        level=user.level_info,
        all_achievements=Achievement.query.count(),
    )


@profile_bp.route("/u/<username>")
@login_required
def public(username: str):
    user = User.query.filter(func.lower(User.username) == username.strip().lower()).first()
    from ..identity import is_linked
    if user is None or not is_linked(user.id):
        abort(404)
    if user.id != current_user.id and (user.profile is None or not user.profile.public_profile):
        abort(404)
    summaries = [
        progress_service.course_summary(user, enrollment.course)
        for enrollment in user.enrollments
        if enrollment.course.is_published
    ]
    return render_template(
        "profile.html",
        profile_user=user,
        is_own_profile=user.id == current_user.id,
        stats=_profile_stats(user),
        attempts=[],
        summaries=summaries,
        level=user.level_info,
        all_achievements=Achievement.query.count(),
    )


@profile_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    user = current_user
    owned = _owned_cosmetics(user)
    avatar_keys = sorted(DEFAULT_AVATARS | owned["avatar"])
    mascot_keys = sorted(DEFAULT_MASCOT_STYLES | owned["mascot"])
    frame_keys = sorted(DEFAULT_FRAMES | owned["frame"])

    form = SettingsForm()
    form.avatar.choices = [(key, AVATARS.get(key, {"name": key})["name"]) for key in avatar_keys]
    form.mascot_style.choices = [
        (key, MASCOT_STYLES.get(key, {"name": key})["name"]) for key in mascot_keys
    ]
    form.frame.choices = [(key, FRAMES.get(key, {"name": key})["name"]) for key in frame_keys]
    form.daily_goal_xp.choices = [(item["value"], f"{item['label']} · {item['value']} XP") for item in DAILY_GOAL_OPTIONS]

    if form.validate_on_submit():
        selected = {
            "avatar": form.avatar.data,
            "mascot": form.mascot_style.data,
            "frame": form.frame.data,
        }
        if selected["avatar"] not in avatar_keys:
            form.avatar.errors.append("You don't own that avatar yet.")
        elif selected["mascot"] not in mascot_keys:
            form.mascot_style.errors.append("You don't own that mascot style yet.")
        elif selected["frame"] not in frame_keys:
            form.frame.errors.append("You don't own that frame yet.")
        else:
            profile = user.profile
            profile.display_name = (form.display_name.data or "").strip() or user.username
            profile.bio = (form.bio.data or "").strip() or None
            profile.avatar = selected["avatar"]
            profile.mascot_style = selected["mascot"]
            profile.frame = selected["frame"]
            profile.daily_goal_xp = form.daily_goal_xp.data
            profile.theme = form.theme.data if form.theme.data in ("light", "dark") else "light"
            profile.sound_enabled = form.sound_enabled.data
            profile.public_profile = form.public_profile.data
            db.session.commit()
            flash("Settings saved. Looking sharp!", "success")
            return redirect(url_for("profile.settings"))
    elif request.method == "GET":
        form.display_name.data = user.profile.display_name
        form.bio.data = user.profile.bio
        form.avatar.data = user.profile.avatar
        form.mascot_style.data = user.profile.mascot_style
        form.frame.data = user.profile.frame
        form.daily_goal_xp.data = user.profile.daily_goal_xp
        form.theme.data = user.profile.theme
        form.sound_enabled.data = user.profile.sound_enabled
        form.public_profile.data = user.profile.public_profile

    return render_template(
        "settings.html",
        form=form,
        owned=owned,
        inventory_count=sum(len(values) for values in owned.values()),
    )


@profile_bp.route("/settings/theme", methods=["POST"])
@login_required
def set_theme():
    data = request.get_json(silent=True)
    theme = data.get("theme") if isinstance(data, dict) else None
    if theme not in ("light", "dark"):
        return jsonify({"ok": False, "error": "Invalid theme."}), 400
    if current_user.profile:
        current_user.profile.theme = theme
        db.session.commit()
    return jsonify({"ok": True, "theme": theme})


@profile_bp.route("/achievements")
@login_required
def achievements():
    metrics = reward_service.achievement_metrics(current_user)
    unlocked = {
        row.achievement_id: row
        for row in UserAchievement.query.filter_by(user_id=current_user.id).all()
    }
    rows = []
    for achievement in Achievement.query.order_by(Achievement.sort_order).all():
        metric = metrics.get(achievement.criteria_type, 0)
        percent = min(100, round(metric / max(1, achievement.threshold) * 100))
        rows.append(
            {
                "achievement": achievement,
                "unlocked": achievement.id in unlocked,
                "unlocked_at": unlocked.get(achievement.id).unlocked_at
                if achievement.id in unlocked
                else None,
                "metric": metric,
                "percent": percent,
            }
        )
    return render_template(
        "achievements.html",
        rows=rows,
        unlocked_count=len(unlocked),
        total_count=len(rows),
    )
