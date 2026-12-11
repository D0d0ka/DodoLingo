"""The learner dashboard: active course, streak, goals and recommendations."""
from __future__ import annotations

from datetime import timedelta

from dodo.web import Blueprint, render_template
from dodo.web import current_user, require_login as login_required
from sqlalchemy import func

from ..extensions import db
from ..models import Achievement, Course, DailyActivity, UserAchievement
from ..services import practice_service, progress_service
from ..utils import utc_today

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def home():
    user = current_user
    today = utc_today()
    enrollments = sorted(
        user.enrollments,
        key=lambda item: item.last_accessed_at,
        reverse=True,
    )
    active_course = user.active_course
    if active_course is None and enrollments:
        active_course = enrollments[0].course

    active_summary = None
    path = None
    current_lesson = None
    if active_course:
        active_summary = progress_service.course_summary(user, active_course)
        path = progress_service.build_path(user, active_course)
        current_lesson = progress_service.next_lesson(user, active_course)
        if active_summary["enrollment"] is None:
            active_summary["enrollment"] = progress_service.enroll(user, active_course)
            db.session.commit()
        if current_lesson is None and progress_service.course_lessons(active_course):
            # Course complete: offer practice on the final lesson.
            lessons = progress_service.course_lessons(active_course)
            current_lesson = lessons[-1] if lessons else None

    enrolled_summaries = [
        progress_service.course_summary(user, enrollment.course)
        for enrollment in enrollments
        if enrollment.course.is_published
    ]
    enrolled_ids = {summary["course"].id for summary in enrolled_summaries}
    recommended = [
        course
        for course in Course.query.filter_by(is_published=True).order_by(Course.id).all()
        if course.id not in enrolled_ids
    ][:3]
    total_courses = Course.query.filter_by(is_published=True).count()

    recent_achievements = (
        UserAchievement.query.join(Achievement)
        .filter(UserAchievement.user_id == user.id)
        .order_by(UserAchievement.unlocked_at.desc())
        .limit(3)
        .all()
    )
    achievement_count = UserAchievement.query.filter_by(user_id=user.id).count()

    week_start = today - timedelta(days=6)
    activity_rows = (
        DailyActivity.query.filter(
            DailyActivity.user_id == user.id,
            DailyActivity.activity_date >= week_start,
        ).all()
    )
    activity_by_date = {row.activity_date: row.xp_earned for row in activity_rows}
    week = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        week.append(
            {
                "date": day,
                "label": day.strftime("%a")[0],
                "xp": activity_by_date.get(day, 0),
                "is_today": day == today,
            }
        )
    week_max = max([item["xp"] for item in week] + [1])
    for item in week:
        item["height"] = max(6, round(item["xp"] / week_max * 100))

    today_activity = next(
        (row for row in activity_rows if row.activity_date == today), None
    )
    goal_xp = user.profile.daily_goal_xp if user.profile else 20
    goal_percent = min(100, round((today_activity.xp_earned if today_activity else 0) / max(1, goal_xp) * 100))

    stats = {
        "lessons_completed": progress_service.total_lessons_completed(user),
        "words_learned": progress_service.learned_word_count(user),
        "achievements": achievement_count,
        "courses": len(enrolled_summaries),
    }
    level = user.level_info
    return render_template(
        "dashboard.html",
        active_course=active_course,
        active_summary=active_summary,
        path=path,
        current_lesson=current_lesson,
        enrolled_summaries=enrolled_summaries,
        recommended=recommended,
        total_courses=total_courses,
        recent_achievements=recent_achievements,
        week=week,
        today_activity=today_activity,
        goal_xp=goal_xp,
        goal_percent=goal_percent,
        stats=stats,
        level=level,
        review_stats=practice_service.review_stats(user),
    )
