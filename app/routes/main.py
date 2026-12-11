"""Authenticated service entry and health endpoint."""
from dodo.web import Blueprint, jsonify, redirect, url_for
from dodo.web import require_login

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@require_login
def index():
    return redirect(url_for('dashboard.home'))


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok", "app": "Dodolingo"})
