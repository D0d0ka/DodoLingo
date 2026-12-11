"""Course path, unlock rules and progress queries."""
from __future__ import annotations

from sqlalchemy import func

from ..extensions import db
from ..models import Course, CourseEnrollment, Lesson, Unit, UserProgress
from ..utils import utcnow


def get_enrollment(user, course: Course, create: bool = False) -> CourseEnrollment | None:
    enrollment = CourseEnrollment.query.filter_by(
        user_id=user.id, course_id=course.id
    ).first()
    if enrollment is None and create:
        enrollment = CourseEnrollment(user_id=user.id, course_id=course.id)
        db.session.add(enrollment)
        db.session.flush()
    return enrollment


def enroll(user, course: Course) -> CourseEnrollment:
    enrollment = get_enrollment(user, course, create=True)
    enrollment.last_accessed_at = utcnow()
    if user.active_course_id != course.id:
        user.active_course_id = course.id
        db.session.flush()
    return enrollment


def course_lessons(course: Course) -> list[Lesson]:
    lessons: list[Lesson] = []
    for unit in sorted(course.units, key=lambda item: item.position):
        lessons.extend(sorted(unit.lessons, key=lambda item: item.position))
    return lessons


def completed_lesson_ids(user, course: Course) -> set[int]:
    rows = (
        db.session.query(UserProgress.lesson_id)
        .join(Lesson, Lesson.id == UserProgress.lesson_id)
        .join(Unit, Unit.id == Lesson.unit_id)
        .filter(
            UserProgress.user_id == user.id,
            UserProgress.status == "completed",
            Unit.course_id == course.id,
        )
        .all()
    )
    return {row[0] for row in rows}


def lesson_state_map(user, course: Course) -> dict[int, str]:
    """Return completed / available / locked for every lesson in a course."""
    lessons = course_lessons(course)
    completed = completed_lesson_ids(user, course)
    states: dict[int, str] = {}
    previous_completed = True
    for lesson in lessons:
        if lesson.id in completed:
            states[lesson.id] = "completed"
            previous_completed = True
        elif previous_completed:
            states[lesson.id] = "available"
            previous_completed = False
        else:
            states[lesson.id] = "locked"
    return states


def is_lesson_unlocked(user, lesson: Lesson) -> bool:
    return lesson_state_map(user, lesson.course).get(lesson.id) != "locked"


def next_lesson(user, course: Course) -> Lesson | None:
    lessons = course_lessons(course)
    completed = completed_lesson_ids(user, course)
    for lesson in lessons:
        if lesson.id not in completed:
            return lesson
    return None


def next_lesson_after(course: Course, lesson: Lesson) -> Lesson | None:
    lessons = course_lessons(course)
    for index, candidate in enumerate(lessons):
        if candidate.id == lesson.id:
            return lessons[index + 1] if index + 1 < len(lessons) else None
    return None


def build_path(user, course: Course) -> dict:
    states = lesson_state_map(user, course)
    completed = completed_lesson_ids(user, course)
    progress_rows = {
        row.lesson_id: row
        for row in UserProgress.query.filter(
            UserProgress.user_id == user.id,
            UserProgress.lesson_id.in_(states.keys()) if states else False,
        ).all()
    }
    units_view = []
    total_lessons = 0
    completed_total = 0
    for unit in sorted(course.units, key=lambda item: item.position):
        unit_lessons = []
        done_in_unit = 0
        for lesson in sorted(unit.lessons, key=lambda item: item.position):
            total_lessons += 1
            state = states.get(lesson.id, "locked")
            if state == "completed":
                done_in_unit += 1
                completed_total += 1
            unit_lessons.append(
                {
                    "lesson": lesson,
                    "state": state,
                    "progress": progress_rows.get(lesson.id),
                }
            )
        unit_done = bool(unit_lessons) and done_in_unit == len(unit_lessons)
        units_view.append(
            {
                "unit": unit,
                "lessons": unit_lessons,
                "completed_count": done_in_unit,
                "total_count": len(unit_lessons),
                "is_complete": unit_done,
                "is_started": done_in_unit > 0,
                "percent": round(done_in_unit / len(unit_lessons) * 100) if unit_lessons else 0,
                "is_unlocked": any(item["state"] != "locked" for item in unit_lessons),
            }
        )
    return {
        "units": units_view,
        "total_lessons": total_lessons,
        "completed_lessons": completed_total,
        "percent": round(completed_total / total_lessons * 100) if total_lessons else 0,
        "completed_ids": completed,
    }


def course_summary(user, course: Course) -> dict:
    total = course.lesson_count
    completed = len(completed_lesson_ids(user, course))
    enrollment = get_enrollment(user, course)
    return {
        "course": course,
        "total": total,
        "completed": completed,
        "percent": round(completed / total * 100) if total else 0,
        "enrollment": enrollment,
        "next_lesson": next_lesson(user, course),
    }


def recalculate_enrollment(user, course: Course, xp_delta: int = 0) -> CourseEnrollment:
    enrollment = get_enrollment(user, course, create=True)
    rows = (
        db.session.query(UserProgress)
        .join(Lesson, Lesson.id == UserProgress.lesson_id)
        .join(Unit, Unit.id == Lesson.unit_id)
        .filter(
            UserProgress.user_id == user.id,
            UserProgress.status == "completed",
            Unit.course_id == course.id,
        )
        .all()
    )
    enrollment.lessons_completed = len(rows)
    enrollment.xp_earned = max(0, (enrollment.xp_earned or 0) + xp_delta)
    upcoming = next_lesson(user, course)
    if upcoming:
        enrollment.current_lesson_id = upcoming.id
        enrollment.completed_at = None
    else:
        enrollment.current_lesson_id = None
        if enrollment.completed_at is None:
            enrollment.completed_at = utcnow()
    enrollment.last_accessed_at = utcnow()
    db.session.flush()
    return enrollment


def total_lessons_completed(user) -> int:
    return (
        db.session.query(func.count(UserProgress.id))
        .filter(
            UserProgress.user_id == user.id,
            UserProgress.status == "completed",
        )
        .scalar()
        or 0
    )


def learned_word_count(user) -> int:
    from ..models import UserVocabulary

    return (
        db.session.query(func.count(UserVocabulary.id))
        .filter(UserVocabulary.user_id == user.id)
        .scalar()
        or 0
    )
