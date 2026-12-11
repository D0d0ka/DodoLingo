"""Heart-free recall practice, scoped to vocabulary earned through lessons."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import update

from ..extensions import db
from ..models import Course, UserVocabulary, VocabularyWord
from ..utils import answer_matches, utcnow
from .lesson_service import LessonError

REVIEW_DAYS = (1, 3, 7, 14, 30)


def vocabulary_query(user, course_id: int | None = None):
    query = (UserVocabulary.query.join(VocabularyWord).join(Course)
             .filter(UserVocabulary.user_id == user.id, Course.is_published.is_(True)))
    if course_id is not None:
        query = query.filter(VocabularyWord.course_id == course_id)
    return query


def review_stats(user, course_id: int | None = None) -> dict:
    query = vocabulary_query(user, course_id)
    return {
        'total': query.count(),
        'due': query.filter(UserVocabulary.review_due_at <= utcnow()).count(),
        'growing': query.filter(UserVocabulary.review_streak.between(1, 2)).count(),
        'strong': query.filter(UserVocabulary.review_streak >= 3).count(),
    }


def review_queue(user, course_id: int | None = None) -> list[dict]:
    """Return at most ten due prompts, with no target answers or romanization."""
    cards = (vocabulary_query(user, course_id)
             .filter(UserVocabulary.review_due_at <= utcnow())
             .order_by(UserVocabulary.review_due_at, UserVocabulary.id).limit(10).all())
    return [dict(id=card.id, prompt=card.word.translation,
                 language=card.word.course.target_language.name,
                 flag=card.word.course.icon,
                 locale=card.word.course.target_language.tts_locale,
                 source_code=card.word.course.source_language.code,
                 target_code=card.word.course.target_language.code) for card in cards]


def submit_review(user, card_id: int, answer, skip: bool = False) -> dict:
    card = vocabulary_query(user).filter(UserVocabulary.id == card_id).first()
    if card is None:
        raise LessonError('Word not found in your notebook.', 404, 'not_found')
    if not isinstance(skip, bool) or not isinstance(answer, str) or len(answer) > 200 or (not skip and not answer.strip()):
        raise LessonError('Enter an answer of up to 200 characters.', 400, 'invalid_answer')
    now = utcnow()
    if card.review_due_at > now:
        raise LessonError('This word is already scheduled for later.', 409, 'not_due')
    correct = not skip and answer_matches(answer, card.word.target)
    streak = min(card.review_streak + 1, len(REVIEW_DAYS)) if correct else 0
    delay = timedelta(days=REVIEW_DAYS[streak - 1]) if correct else timedelta(minutes=10)
    due = now + delay
    # Compare-and-set prevents two tabs from advancing the same due card twice.
    result = db.session.execute(
        update(UserVocabulary).where(
            UserVocabulary.id == card.id,
            UserVocabulary.user_id == user.id,
            UserVocabulary.review_due_at == card.review_due_at,
            UserVocabulary.review_count == card.review_count,
        ).values(review_due_at=due, last_reviewed_at=now,
                 review_streak=streak, review_count=card.review_count + 1)
    )
    if result.rowcount != 1:
        db.session.rollback()
        raise LessonError('This word was just reviewed in another tab.', 409, 'not_due')
    response = dict(correct=correct, answer=card.word.target,
                    romanization=card.word.romanization,
                    next_review='in 10 minutes' if not correct else f'in {REVIEW_DAYS[streak - 1]} day' + ('s' if REVIEW_DAYS[streak - 1] != 1 else ''))
    db.session.commit()
    return response
