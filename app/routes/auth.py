"""Compatibility entry URLs delegate all account authentication to DodoStack."""
from dodo.web import Blueprint, current_user, redirect, require_login, shared_signin, shared_signout, url_for

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login')
@auth_bp.route('/auth/login', endpoint='legacy_login')
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.home'), 303)
    return shared_signin('/')


@auth_bp.route('/signup')
@auth_bp.route('/auth/register', endpoint='legacy_register')
def register():
    return shared_signin('/', signup=True)


@auth_bp.route('/auth/logout', methods=['POST'])
@require_login
def logout():
    return shared_signout()
