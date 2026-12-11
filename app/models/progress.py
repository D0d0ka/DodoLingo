"""Learning progress, attempts, daily activity and vocabulary ownership."""
from __future__ import annotations

from ..extensions import db
from ..utils import utcnow


class CourseEnrollment(db.Model):
    __tablename__ = "course_enrollments"
    __table_args__ = (
        db.UniqueConstraint("user_id", "course_id", name="uq_enrollment_user_course"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    current_lesson_id = db.Column(
        db.Integer, db.ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True
    )
    lessons_completed = db.Column(db.Integer, nullable=False, default=0)
    xp_earned = db.Column(db.Integer, nullable=False, default=0)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_accessed_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="enrollments")
    course = db.relationship("Course", back_populates="enrollments")
    current_lesson = db.relationship("Lesson", foreign_keys=[current_lesson_id])


class UserProgress(db.Model):
    """Per-user, per-lesson state. Locking is derived from this table."""

    __tablename__ = "user_progress"
    __table_args__ = (
        db.UniqueConstraint("user_id", "lesson_id", name="uq_progress_user_lesson"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lesson_id = db.Column(
        db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    best_accuracy = db.Column(db.Integer, nullable=False, default=0)
    attempts_count = db.Column(db.Integer, nullable=False, default=0)
    completed_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="lesson_progress")
    lesson = db.relationship("Lesson")

    @property
    def is_completed(self) -> bool:
        return self.status == "completed"


class LessonAttempt(db.Model):
    __tablename__ = "lesson_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lesson_id = db.Column(
        db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    total_exercises = db.Column(db.Integer, nullable=False, default=0)
    correct_count = db.Column(db.Integer, nullable=False, default=0)
    mistake_count = db.Column(db.Integer, nullable=False, default=0)
    hearts_lost = db.Column(db.Integer, nullable=False, default=0)
    accuracy = db.Column(db.Integer, nullable=False, default=0)
    xp_earned = db.Column(db.Integer, nullable=False, default=0)
    coins_earned = db.Column(db.Integer, nullable=False, default=0)
    is_practice = db.Column(db.Boolean, nullable=False, default=False)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="attempts")
    lesson = db.relationship("Lesson")
    answers = db.relationship(
        "AttemptAnswer", back_populates="attempt", cascade="all, delete-orphan"
    )

    @property
    def answered_count(self) -> int:
        return len(self.answers)

    @property
    def percent_complete(self) -> int:
        if not self.total_exercises:
            return 0
        return min(100, round(len(self.answers) / self.total_exercises * 100))


class AttemptAnswer(db.Model):
    __tablename__ = "attempt_answers"
    __table_args__ = (
        db.UniqueConstraint("attempt_id", "exercise_id", name="uq_attempt_exercise"),
    )

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer, db.ForeignKey("lesson_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exercise_id = db.Column(
        db.Integer, db.ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_answer = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    answered_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    attempt = db.relationship("LessonAttempt", back_populates="answers")
    exercise = db.relationship("Exercise")


class UnitCompletion(db.Model):
    """Tracks one-time unit completion rewards."""

    __tablename__ = "unit_completions"
    __table_args__ = (
        db.UniqueConstraint("user_id", "unit_id", name="uq_unit_completion"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_id = db.Column(
        db.Integer, db.ForeignKey("units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    coins_awarded = db.Column(db.Integer, nullable=False, default=0)
    completed_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User")
    unit = db.relationship("Unit")


class DailyActivity(db.Model):
    __tablename__ = "daily_activities"
    __table_args__ = (
        db.UniqueConstraint("user_id", "activity_date", name="uq_daily_user_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_date = db.Column(db.Date, nullable=False, index=True)
    xp_earned = db.Column(db.Integer, nullable=False, default=0)
    lessons_completed = db.Column(db.Integer, nullable=False, default=0)
    goal_xp = db.Column(db.Integer, nullable=False, default=20)
    goal_met = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="daily_activity")

    def record(self, xp: int, lessons: int, goal: int) -> None:
        self.xp_earned += max(0, xp)
        self.lessons_completed += max(0, lessons)
        self.goal_xp = goal
        self.goal_met = self.xp_earned >= self.goal_xp


class UserVocabulary(db.Model):
    __tablename__ = "user_vocabulary"
    __table_args__ = (
        db.UniqueConstraint("user_id", "word_id", name="uq_user_vocab_word"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    word_id = db.Column(
        db.Integer,
        db.ForeignKey("vocabulary_words.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    learned_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    review_due_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    last_reviewed_at = db.Column(db.DateTime, nullable=True)
    review_streak = db.Column(db.Integer, nullable=False, default=0)
    review_count = db.Column(db.Integer, nullable=False, default=0)

    user = db.relationship("User", back_populates="vocabulary")
    word = db.relationship("VocabularyWord")
