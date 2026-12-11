"""Dodolingo application factory."""
from __future__ import annotations

from datetime import date

from dodo.web import WebApplication, jsonify, redirect, render_template, request, url_for, verify_form_token
from dodo.web import current_user
from dodo.web import CSRFError

from .config import BASE_DIR, get_config
from .constants import (
    AVATARS,
    DAILY_GOAL_OPTIONS,
    DEFAULT_AVATARS,
    DEFAULT_FRAMES,
    DEFAULT_MASCOT_STYLES,
    FRAMES,
    MASCOT_STYLES,
    SHOP_CATEGORY_LABELS,
    THEMES,
)
from .extensions import db
from .models import User
from .utils import level_progress, utc_today


def create_app(config_name: str | None = None) -> WebApplication:
    app = WebApplication(__name__)
    app.instance_path = str(BASE_DIR / "instance")
    app.config.from_object(get_config(config_name))

    db.init_app(app)
    from .identity import load_profile
    app.profile_loader = load_profile
    app.before_request(verify_form_token)

    from .routes.auth import auth_bp
    from .routes.courses import courses_bp
    from .routes.dashboard import dashboard_bp
    from .routes.leaderboard import leaderboard_bp
    from .routes.lessons import lessons_bp
    from .routes.main import main_bp
    from .routes.profile import profile_bp
    from .routes.practice import practice_bp
    from .routes.shop import shop_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(courses_bp)
    app.register_blueprint(lessons_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(practice_bp)
    app.register_blueprint(leaderboard_bp)
    app.register_blueprint(shop_bp)

    # -- template helpers -------------------------------------------------
    @app.template_filter("datetime")
    def format_datetime(value, fmt="%b %d, %Y"):
        return value.strftime(fmt) if value else "—"

    @app.template_filter("avatar_meta")
    def avatar_meta(key):
        return AVATARS.get(key, AVATARS["dodo"])

    @app.template_filter("level")
    def level_filter(xp):
        return level_progress(xp)

    @app.context_processor
    def inject_globals():
        currency = None
        today_activity = None
        if current_user.is_authenticated:
            from .services import reward_service

            currency = reward_service.refresh_hearts(current_user)
            today_activity = _today_activity(current_user)
        return {
            "currency": currency,
            "today_activity": today_activity,
            "today": utc_today(),
            "avatars": AVATARS,
            "mascot_styles": MASCOT_STYLES,
            "frames": FRAMES,
            "default_avatars": DEFAULT_AVATARS,
            "default_mascot_styles": DEFAULT_MASCOT_STYLES,
            "default_frames": DEFAULT_FRAMES,
            "daily_goals": DAILY_GOAL_OPTIONS,
            "shop_category_labels": SHOP_CATEGORY_LABELS,
            "themes": THEMES,
            "current_year": date.today().year,
            "app_name": "Dodolingo",
        }

    def _today_activity(user):
        from .models import DailyActivity

        return DailyActivity.query.filter_by(
            user_id=user.id, activity_date=utc_today()
        ).first()

    # -- security headers -------------------------------------------------
    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "microphone=(), camera=(), geolocation=()"
        )
        if request.endpoint != "static":
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # -- errors -----------------------------------------------------------
    def _wants_json() -> bool:
        return request.path.startswith("/api/") or request.is_json

    @app.errorhandler(404)
    def not_found(error):
        if _wants_json():
            return jsonify({"ok": False, "error": "Not found."}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def forbidden(error):
        if _wants_json():
            return jsonify({"ok": False, "error": "You do not have access to that."}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(413)
    def too_large(error):
        if _wants_json():
            return jsonify({"ok": False, "error": "That request is too large."}), 413
        return render_template("errors/400.html", message="That request is too large."), 413

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        message = "Your session expired or the security token was invalid. Please try again."
        if _wants_json():
            return jsonify({"ok": False, "error": message, "code": "csrf"}), 400
        return render_template("errors/400.html", message=message), 400

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        if _wants_json():
            return jsonify({"ok": False, "error": "Something went wrong. Please try again."}), 500
        return render_template("errors/500.html"), 500

    return app
