"""Course catalog, enrollment and learning path."""
from __future__ import annotations

from dodo.web import Blueprint, abort, flash, redirect, render_template, request, url_for
from dodo.web import current_user, require_login as login_required

from ..extensions import db
from ..models import Course, Language
from ..services import progress_service

courses_bp = Blueprint("courses", __name__)


@courses_bp.route("/courses")
@login_required
def catalog():
    target_code = request.args.get("target", "").strip()
    source_code = request.args.get("source", "").strip()
    courses = Course.query.filter_by(is_published=True).order_by(Course.id).all()
    if target_code:
        courses = [course for course in courses if course.target_language.code == target_code]
    if source_code:
        courses = [course for course in courses if course.source_language.code == source_code]

    summaries = {}
    enrolled_ids = set()
    for enrollment in current_user.enrollments:
        if enrollment.course.is_published:
            summaries[enrollment.course_id] = progress_service.course_summary(
                current_user, enrollment.course
            )
            enrolled_ids.add(enrollment.course_id)

    target_languages = (
        Language.query.join(Course, Course.target_language_id == Language.id)
        .filter(Course.is_published.is_(True))
        .distinct()
        .order_by(Language.name)
        .all()
    )
    source_languages = (
        Language.query.join(Course, Course.source_language_id == Language.id)
        .filter(Course.is_published.is_(True))
        .distinct()
        .order_by(Language.name)
        .all()
    )
    active_course = current_user.active_course
    published = Course.query.filter_by(is_published=True).all()
    catalog_lessons = published[0].lesson_count if published else 0
    catalog_units = len(published[0].units) if published else 0
    return render_template(
        "courses.html",
        courses=courses,
        summaries=summaries,
        enrolled_ids=enrolled_ids,
        target_languages=target_languages,
        source_languages=source_languages,
        target_code=target_code,
        source_code=source_code,
        active_course=active_course,
        catalog_lessons=catalog_lessons,
        catalog_units=catalog_units,
    )


@courses_bp.route("/courses/<int:course_id>/enroll", methods=["POST"])
@login_required
def enroll(course_id: int):
    course = db.session.get(Course, course_id)
    if course is None or not course.is_published:
        abort(404)
    progress_service.enroll(current_user, course)
    db.session.commit()
    flash(f"You're learning {course.target_language.name}. Let's go!", "success")
    return redirect(url_for("courses.learn", slug=course.slug))


@courses_bp.route("/learn/<slug>")
@login_required
def learn(slug: str):
    course = Course.query.filter_by(slug=slug, is_published=True).first()
    if course is None:
        abort(404)
    enrollment = progress_service.enroll(current_user, course)
    db.session.commit()
    path = progress_service.build_path(current_user, course)
    summary = progress_service.course_summary(current_user, course)
    upcoming = progress_service.next_lesson(current_user, course)
    courses = Course.query.filter_by(is_published=True).order_by(Course.id).all()
    return render_template(
        "learn.html",
        course=course,
        enrollment=enrollment,
        path=path,
        summary=summary,
        upcoming=upcoming,
        all_courses=courses,
    )


@courses_bp.route('/learn/<slug>/guide')
@login_required
def guide(slug: str):
    """Study material is available before attempting a lesson; no enrollment mutation."""
    course = Course.query.filter_by(slug=slug, is_published=True).first_or_404()
    units = []
    for unit in course.units:
        lessons = []
        for lesson in unit.lessons:
            if not lesson.is_published:
                continue
            phrase = next((exercise for exercise in lesson.exercises
                           if exercise.type == 'word_order'), None)
            lessons.append(dict(lesson=lesson, phrase=phrase))
        if lessons:
            units.append(dict(unit=unit, lessons=lessons))
    return render_template('guide.html', course=course, units=units)
