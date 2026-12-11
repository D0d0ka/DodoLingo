"""Lesson page and the JSON lesson engine endpoints."""
from __future__ import annotations

from dodo.web import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from dodo.web import current_user, require_login as login_required

from ..extensions import db
from ..models import Exercise, Lesson, LessonAttempt
from ..services import lesson_service, progress_service

lessons_bp = Blueprint("lessons", __name__)


@lessons_bp.route("/lesson/<int:lesson_id>")
@login_required
def lesson_page(lesson_id: int):
    lesson = db.session.get(Lesson, lesson_id)
    if lesson is None or not lesson.is_published:
        abort(404)
    course = lesson.course
    state = progress_service.lesson_state_map(current_user, course).get(lesson.id, "locked")
    if state == "locked":
        flash("Finish the previous lesson to unlock this one.", "info")
        return redirect(url_for("courses.learn", slug=course.slug))
    progress_service.enroll(current_user, course)
    db.session.commit()
    progress = progress_service.get_enrollment(current_user, course)
    return render_template(
        "lesson.html",
        lesson=lesson,
        course=course,
        progress=progress,
        is_practice=state == "completed",
        currency=current_user.currency,
    )


@lessons_bp.route("/api/lessons/<int:lesson_id>/start", methods=["POST"])
@login_required
def api_start(lesson_id: int):
    lesson = db.session.get(Lesson, lesson_id)
    if lesson is None or not lesson.is_published:
        return jsonify({"ok": False, "error": "Lesson not found."}), 404
    try:
        attempt, exercises, meta = lesson_service.start_lesson(current_user, lesson)
    except lesson_service.LessonError as error:
        return (
            jsonify({"ok": False, "error": error.message, "code": error.code}),
            error.status_code,
        )
    return (
        jsonify(
            {
                "ok": True,
                "attempt_id": attempt.id,
                "exercises": exercises,
                "hearts": meta["hearts"],
                "is_practice": meta["is_practice"],
                "lesson": meta["lesson"],
                "total": len(exercises),
            }
        ),
        201,
    )


def _owned_attempt(attempt_id: int) -> LessonAttempt:
    attempt = db.session.get(LessonAttempt, attempt_id)
    if attempt is None:
        raise lesson_service.LessonError("Attempt not found.", 404, "not_found")
    if attempt.user_id != current_user.id:
        raise lesson_service.LessonError(
            "This attempt does not belong to you.", 403, "forbidden"
        )
    return attempt


@lessons_bp.route("/api/attempts/<int:attempt_id>/answer", methods=["POST"])
@login_required
def api_answer(attempt_id: int):
    try:
        attempt = _owned_attempt(attempt_id)
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise lesson_service.LessonError("Invalid request body.", 400, "invalid_payload")
        exercise_id = data.get("exercise_id")
        try:
            exercise_id = int(exercise_id)
        except (TypeError, ValueError):
            raise lesson_service.LessonError("Choose a valid exercise.", 400, "invalid_exercise")
        exercise = db.session.get(Exercise, exercise_id)
        if exercise is None or exercise.lesson_id != attempt.lesson_id:
            raise lesson_service.LessonError("That exercise is not part of this lesson.", 400, "wrong_exercise")
        result = lesson_service.submit_answer(
            current_user, attempt, exercise, {"answer": data.get("answer")}
        )
    except lesson_service.LessonError as error:
        return (
            jsonify({"ok": False, "error": error.message, "code": error.code}),
            error.status_code,
        )
    return jsonify({"ok": True, **result})


@lessons_bp.route("/api/attempts/<int:attempt_id>/complete", methods=["POST"])
@login_required
def api_complete(attempt_id: int):
    try:
        attempt = _owned_attempt(attempt_id)
        summary = lesson_service.complete_lesson(current_user, attempt)
    except lesson_service.LessonError as error:
        return (
            jsonify({"ok": False, "error": error.message, "code": error.code}),
            error.status_code,
        )
    return jsonify({"ok": True, "summary": summary})
