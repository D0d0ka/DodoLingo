"""Personal vocabulary notebook and spaced-repetition JSON endpoints."""
from __future__ import annotations

from dodo.web import Blueprint, abort, jsonify, render_template, request
from dodo.web import current_user, require_login as login_required
from sqlalchemy import or_

from ..models import Course, UserVocabulary, VocabularyWord
from ..services import practice_service
from ..services.lesson_service import LessonError
from ..utils import utcnow

practice_bp = Blueprint('practice', __name__)


def _course_filter() -> int | None:
    raw = request.args.get('course', '')
    if not raw:
        return None
    if not raw.isascii() or not raw.isdigit() or len(raw) > 10:
        abort(400)
    course = Course.query.filter_by(id=int(raw), is_published=True).first_or_404()
    return course.id


@practice_bp.route('/practice')
@login_required
def index():
    course_id = _course_filter()
    search = request.args.get('q', '').strip()[:100]
    query = practice_service.vocabulary_query(current_user, course_id)
    if search:
        query = query.filter(or_(VocabularyWord.target.contains(search, autoescape=True),
                                 VocabularyWord.translation.contains(search, autoescape=True)))
    page = query.order_by(UserVocabulary.learned_at.desc(), UserVocabulary.id.desc()).paginate(
        page=request.args.get('page', 1, type=int), per_page=24, error_out=False)
    courses = (Course.query.join(VocabularyWord).join(UserVocabulary)
               .filter(UserVocabulary.user_id == current_user.id, Course.is_published.is_(True))
               .distinct().order_by(Course.title).all())
    return render_template('practice.html', cards=page.items, pagination=page,
                           courses=courses, course_id=course_id, search=search, now=utcnow(),
                           stats=practice_service.review_stats(current_user, course_id))


@practice_bp.route('/api/practice/queue')
@login_required
def queue():
    return jsonify(ok=True, cards=practice_service.review_queue(current_user, _course_filter()))


@practice_bp.route('/api/practice/<int:card_id>/answer', methods=['POST'])
@login_required
def answer(card_id: int):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error='Invalid request body.'), 400
    try:
        result = practice_service.submit_review(current_user, card_id, data.get('answer'), data.get('skip', False))
    except LessonError as error:
        return jsonify(ok=False, error=error.message, code=error.code), error.status_code
    return jsonify(ok=True, **result)
