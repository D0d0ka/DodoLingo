"""Interactive lesson engine: starts attempts, validates answers, awards completion.

The browser only ever receives exercise data stripped of correct answers. All
scoring, heart loss, XP, coins and unlocks are calculated here on the server.
"""
from __future__ import annotations

import json

from dodo.web import current_app
from sqlalchemy import func

from ..extensions import db
from ..models import (
    AttemptAnswer,
    CourseEnrollment,
    Exercise,
    Lesson,
    LessonAttempt,
    Unit,
    UnitCompletion,
    UserProgress,
    UserVocabulary,
)
from ..utils import answer_matches, normalize_answer, utcnow
from . import progress_service, reward_service


class LessonError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "lesson_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def serialize_exercise(exercise: Exercise, course) -> dict:
    """Public exercise representation. Correct answers are never included."""
    payload = {
        "id": exercise.id,
        "type": exercise.type,
        "type_label": exercise.type_label,
        "prompt": exercise.prompt,
        "instruction": exercise.instruction,
        "question": exercise.question,
        "explanation": None,
    }
    if exercise.type in ("multiple_choice", "word_order"):
        payload["options"] = [
            {"id": option.id, "label": option.label} for option in exercise.options
        ]
    elif exercise.type == "matching":
        payload["options"] = [
            {"id": option.id, "label": option.label, "side": option.side}
            for option in exercise.options
        ]
    elif exercise.type == "listening":
        payload["audio_text"] = exercise.audio_text or exercise.correct_answer
        payload["tts_locale"] = course.target_language.tts_locale
    return payload


def correct_answer_text(exercise: Exercise) -> str:
    if exercise.type == "multiple_choice":
        correct = next((option for option in exercise.options if option.is_correct), None)
        return correct.label if correct else exercise.correct_answer
    if exercise.type == "matching":
        pairs: dict[str, dict[str, str]] = {}
        for option in exercise.options:
            if not option.pair_key:
                continue
            pairs.setdefault(option.pair_key, {})[option.side or ""] = option.label
        return "; ".join(
            f"{values.get('left', '?')} — {values.get('right', '?')}"
            for values in pairs.values()
        )
    return exercise.correct_answer


def start_lesson(user, lesson: Lesson) -> tuple[LessonAttempt, list[dict], dict]:
    course = lesson.course
    state = progress_service.lesson_state_map(user, course).get(lesson.id, "locked")
    if state == "locked":
        raise LessonError("This lesson is locked. Finish the previous lesson first.", 403, "locked")
    if not lesson.exercises:
        raise LessonError("This lesson has no exercises yet.", 404, "empty_lesson")

    currency = reward_service.refresh_hearts(user)
    if currency.hearts <= 0:
        raise LessonError(
            "You are out of hearts. Refill in the shop or wait for them to recharge.",
            409,
            "hearts_empty",
        )

    # Abandon any dangling attempt so a user only ever has one live lesson.
    stale = LessonAttempt.query.filter_by(user_id=user.id, status="in_progress").all()
    for attempt in stale:
        attempt.status = "abandoned"
        attempt.completed_at = utcnow()

    progress = UserProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first()
    is_practice = progress is not None and progress.status == "completed"
    if progress is None:
        progress = UserProgress(user_id=user.id, lesson_id=lesson.id, status="in_progress")
        db.session.add(progress)
    progress.attempts_count = (progress.attempts_count or 0) + 1
    if not is_practice:
        progress.status = "in_progress"

    attempt = LessonAttempt(
        user_id=user.id,
        lesson_id=lesson.id,
        total_exercises=len(lesson.exercises),
        is_practice=is_practice,
    )
    db.session.add(attempt)
    progress_service.enroll(user, course)
    db.session.commit()

    exercises = [
        serialize_exercise(exercise, course)
        for exercise in sorted(lesson.exercises, key=lambda item: item.position)
    ]
    return attempt, exercises, {
        "hearts": currency.hearts,
        "is_practice": attempt.is_practice,
        "lesson": {
            "id": lesson.id,
            "title": lesson.title,
            "unit_title": lesson.unit.title,
            "course_title": course.title,
            "xp_reward": lesson.xp_reward,
            "coin_reward": lesson.coin_reward,
            "tts_locale": course.target_language.tts_locale,
        },
    }


def _normalize_payload(payload) -> dict:
    if not isinstance(payload, dict):
        raise LessonError("Invalid answer payload.", 400, "invalid_payload")
    return payload


def _validate_matching(exercise: Exercise, answer) -> tuple[bool, str]:
    if not isinstance(answer, list) or not answer:
        raise LessonError("Match all the pairs before checking.", 400, "invalid_answer")
    options = {option.id: option for option in exercise.options}
    correct_pairs: dict[str, dict[str, str]] = {}
    for option in exercise.options:
        if option.pair_key:
            correct_pairs.setdefault(option.pair_key, {})[option.side or ""] = option.label

    used: set[int] = set()
    all_correct = True
    selected_labels = []
    for pair in answer:
        if not isinstance(pair, list) or len(pair) != 2:
            raise LessonError("Invalid match pair.", 400, "invalid_answer")
        left = options.get(pair[0])
        right = options.get(pair[1])
        if not left or not right or left.side != "left" or right.side != "right":
            raise LessonError("Invalid match pair.", 400, "invalid_answer")
        if left.id in used or right.id in used:
            raise LessonError("Each card can only be matched once.", 400, "invalid_answer")
        used.add(left.id)
        used.add(right.id)
        selected_labels.append(f"{left.label} — {right.label}")
        if not left.pair_key or left.pair_key != right.pair_key:
            all_correct = False
    total_expected = len(correct_pairs)
    submitted_pairs = len(answer)
    if submitted_pairs != total_expected:
        raise LessonError("Match every card before checking.", 400, "incomplete_match")
    return all_correct, "; ".join(selected_labels)


def submit_answer(user, attempt: LessonAttempt, exercise: Exercise, payload) -> dict:
    if attempt.user_id != user.id:
        raise LessonError("This attempt does not belong to you.", 403, "forbidden")
    if attempt.status != "in_progress":
        raise LessonError("This lesson attempt has already ended.", 409, "attempt_ended")
    if exercise.lesson_id != attempt.lesson_id:
        raise LessonError("That exercise is not part of this lesson.", 400, "wrong_exercise")
    existing = AttemptAnswer.query.filter_by(
        attempt_id=attempt.id, exercise_id=exercise.id
    ).first()
    if existing:
        raise LessonError("You already answered this question.", 409, "already_answered")

    payload = _normalize_payload(payload)
    answer = payload.get("answer")
    is_correct = False
    user_answer = ""
    feedback = ""

    if exercise.type == "multiple_choice":
        option = next(
            (candidate for candidate in exercise.options if candidate.id == answer), None
        )
        if option is None:
            raise LessonError("Choose one of the available answers.", 400, "invalid_answer")
        is_correct = option.is_correct
        user_answer = option.label
        feedback = "That's the one!" if is_correct else "Not quite — check the correct answer."
    elif exercise.type == "word_order":
        if not isinstance(answer, list) or not answer:
            raise LessonError("Build a sentence first.", 400, "invalid_answer")
        options = {option.id: option for option in exercise.options}
        selected = [options.get(option_id) for option_id in answer]
        if any(option is None for option in selected):
            raise LessonError("Invalid word selection.", 400, "invalid_answer")
        user_answer = " ".join(option.label for option in selected)
        is_correct = answer_matches(user_answer, exercise.accepted)
        feedback = "Perfect word order!" if is_correct else "Almost — the word order needs a tweak."
    elif exercise.type == "matching":
        is_correct, user_answer = _validate_matching(exercise, answer)
        feedback = "All matched up!" if is_correct else "Some pairs don't match yet."
    else:
        if not isinstance(answer, str) or not answer.strip():
            raise LessonError("Type an answer before checking.", 400, "invalid_answer")
        user_answer = answer.strip()[:400]
        is_correct = answer_matches(user_answer, exercise.accepted)
        feedback = "Exactly right!" if is_correct else "Not quite — here's the correct answer."

    stored = user_answer
    if isinstance(answer, list):
        stored = json.dumps(answer)

    record = AttemptAnswer(
        attempt_id=attempt.id,
        exercise_id=exercise.id,
        user_answer=stored,
        is_correct=is_correct,
    )
    db.session.add(record)
    db.session.flush()

    out_of_hearts = False
    if not is_correct:
        spent = reward_service.spend_heart(user, 1)
        if spent:
            attempt.hearts_lost = (attempt.hearts_lost or 0) + 1
        currency = reward_service.refresh_hearts(user)
        if currency.hearts <= 0:
            attempt.status = "failed"
            attempt.completed_at = utcnow()
            out_of_hearts = True
    else:
        currency = reward_service.refresh_hearts(user)

    attempt.correct_count = AttemptAnswer.query.filter_by(
        attempt_id=attempt.id, is_correct=True
    ).count()
    attempt.mistake_count = AttemptAnswer.query.filter_by(
        attempt_id=attempt.id, is_correct=False
    ).count()
    answered = AttemptAnswer.query.filter_by(attempt_id=attempt.id).count()
    attempt.accuracy = round(attempt.correct_count / answered * 100) if answered else 0
    db.session.commit()

    return {
        "correct": is_correct,
        "feedback": feedback,
        "correct_answer": correct_answer_text(exercise),
        "explanation": exercise.explanation,
        "user_answer": user_answer,
        "hearts": currency.hearts,
        "out_of_hearts": out_of_hearts,
        "answered": answered,
        "total": attempt.total_exercises,
        "correct_count": attempt.correct_count,
        "mistake_count": attempt.mistake_count,
        "attempt_status": attempt.status,
    }


def _award_unit_completions(user, course) -> list[dict]:
    rewards = []
    completed_ids = progress_service.completed_lesson_ids(user, course)
    claimed = {
        row.unit_id
        for row in UnitCompletion.query.filter_by(user_id=user.id).all()
    }
    for unit in sorted(course.units, key=lambda item: item.position):
        lesson_ids = {lesson.id for lesson in unit.lessons}
        if lesson_ids and lesson_ids.issubset(completed_ids) and unit.id not in claimed:
            db.session.add(
                UnitCompletion(
                    user_id=user.id,
                    unit_id=unit.id,
                    coins_awarded=unit.reward_coins,
                    completed_at=utcnow(),
                )
            )
            claimed.add(unit.id)
            reward_service.award_coins(user, unit.reward_coins)
            rewards.append(
                {
                    "unit_title": unit.title,
                    "icon": unit.icon,
                    "coins": unit.reward_coins,
                }
            )
    db.session.flush()
    return rewards


def complete_lesson(user, attempt: LessonAttempt) -> dict:
    if attempt.user_id != user.id:
        raise LessonError("This attempt does not belong to you.", 403, "forbidden")
    if attempt.status == "completed":
        raise LessonError("This lesson is already complete.", 409, "already_completed")
    if attempt.status != "in_progress":
        raise LessonError("This attempt has ended and cannot be completed.", 409, "attempt_ended")

    answered = AttemptAnswer.query.filter_by(attempt_id=attempt.id).count()
    if answered < attempt.total_exercises:
        raise LessonError(
            f"Answer all {attempt.total_exercises} exercises first.",
            400,
            "incomplete_lesson",
        )

    lesson = attempt.lesson
    course = lesson.course
    progress = UserProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first()
    if progress is None:
        progress = UserProgress(user_id=user.id, lesson_id=lesson.id)
        db.session.add(progress)
    first_completion = progress.status != "completed"
    perfect = (attempt.mistake_count or 0) == 0

    base_xp = lesson.xp_reward if first_completion else max(3, lesson.xp_reward // 4)
    bonus_xp = 10 if (first_completion and perfect) else (2 if perfect else 0)
    lesson_xp = base_xp + bonus_xp
    lesson_coins = (lesson.coin_reward + (5 if perfect else 0)) if first_completion else 1

    # Persist lesson progress first so unit/unlock calculations see it.
    progress.status = "completed"
    progress.best_accuracy = max(progress.best_accuracy or 0, attempt.accuracy or 0)
    if progress.completed_at is None:
        progress.completed_at = utcnow()
    attempt.status = "completed"
    attempt.completed_at = utcnow()
    attempt.xp_earned = lesson_xp
    attempt.coins_earned = lesson_coins
    db.session.flush()

    reward_service.award_xp(user, lesson_xp)
    reward_service.award_coins(user, lesson_coins)

    # Vocabulary learned through this lesson.
    existing_words = {
        row.word_id for row in UserVocabulary.query.filter_by(user_id=user.id).all()
    }
    for word in lesson.vocabulary:
        if word.id not in existing_words:
            db.session.add(UserVocabulary(user_id=user.id, word_id=word.id))
            existing_words.add(word.id)
    db.session.flush()

    goal_xp = user.profile.daily_goal_xp if user.profile else 20
    activity = reward_service.record_daily_activity(user, lesson_xp, 1, goal_xp)
    reward_service.apply_streak(user)

    unit_rewards = _award_unit_completions(user, course)
    unit_coins = sum(item["coins"] for item in unit_rewards)

    enrollment = progress_service.recalculate_enrollment(user, course, xp_delta=lesson_xp)
    achievements = reward_service.evaluate_achievements(user)
    achievement_xp = sum(item["reward_xp"] for item in achievements)
    achievement_coins = sum(item["reward_coins"] for item in achievements)
    db.session.commit()

    upcoming = progress_service.next_lesson(user, course)
    level = user.level_info
    return {
        "attempt_id": attempt.id,
        "lesson": {
            "id": lesson.id,
            "title": lesson.title,
            "unit_title": lesson.unit.title,
            "course_title": course.title,
        },
        "accuracy": attempt.accuracy,
        "correct_count": attempt.correct_count,
        "mistake_count": attempt.mistake_count,
        "total": attempt.total_exercises,
        "perfect": perfect,
        "is_practice": not first_completion,
        "xp_earned": lesson_xp + achievement_xp,
        "base_xp": base_xp,
        "bonus_xp": bonus_xp,
        "achievement_xp": achievement_xp,
        "coins_earned": lesson_coins + unit_coins + achievement_coins,
        "lesson_coins": lesson_coins,
        "unit_coins": unit_coins,
        "achievement_coins": achievement_coins,
        "hearts": user.currency.hearts,
        "streak": user.current_streak,
        "longest_streak": user.longest_streak,
        "daily_goal": {
            "xp": activity.xp_earned,
            "goal": activity.goal_xp,
            "met": activity.goal_met,
            "percent": min(100, round(activity.xp_earned / max(1, activity.goal_xp) * 100)),
        },
        "level": level,
        "new_achievements": achievements,
        "unit_rewards": unit_rewards,
        "next_lesson_id": upcoming.id if upcoming else None,
        "course_complete": upcoming is None,
        "total_xp": user.total_xp,
        "coins": user.currency.coins,
    }
