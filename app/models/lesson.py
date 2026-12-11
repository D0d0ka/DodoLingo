"""Exercise models for the interactive lesson engine."""
from __future__ import annotations

from ..extensions import db
from ..utils import utcnow

EXERCISE_TYPES = (
    "multiple_choice",
    "translation",
    "word_order",
    "fill_blank",
    "matching",
    "listening",
)

EXERCISE_LABELS = {
    "multiple_choice": "Choose the answer",
    "translation": "Translate",
    "word_order": "Build the sentence",
    "fill_blank": "Fill in the blank",
    "matching": "Match the pairs",
    "listening": "Listen and type",
}


class Exercise(db.Model):
    __tablename__ = "exercises"
    __table_args__ = (
        db.UniqueConstraint("lesson_id", "position", name="uq_exercise_position"),
    )

    id = db.Column(db.Integer, primary_key=True)
    lesson_id = db.Column(
        db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position = db.Column(db.Integer, nullable=False)
    type = db.Column(db.String(32), nullable=False, index=True)
    prompt = db.Column(db.Text, nullable=False)
    instruction = db.Column(db.String(240), nullable=True)
    question = db.Column(db.Text, nullable=True)
    audio_text = db.Column(db.String(400), nullable=True)
    correct_answer = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    lesson = db.relationship("Lesson", back_populates="exercises")
    options = db.relationship(
        "ExerciseOption",
        back_populates="exercise",
        cascade="all, delete-orphan",
        order_by="ExerciseOption.position",
        lazy="selectin",
    )
    accepted_answers = db.relationship(
        "ExerciseAnswer",
        back_populates="exercise",
        cascade="all, delete-orphan",
        order_by="ExerciseAnswer.position",
        lazy="selectin",
    )

    @property
    def type_label(self) -> str:
        return EXERCISE_LABELS.get(self.type, self.type.replace("_", " ").title())

    @property
    def accepted(self) -> list[str]:
        values = [self.correct_answer] + [item.answer for item in self.accepted_answers]
        return list(dict.fromkeys(values))


class ExerciseOption(db.Model):
    __tablename__ = "exercise_options"

    id = db.Column(db.Integer, primary_key=True)
    exercise_id = db.Column(
        db.Integer, db.ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position = db.Column(db.Integer, nullable=False, default=0)
    label = db.Column(db.String(240), nullable=False)
    value = db.Column(db.String(240), nullable=True)
    side = db.Column(db.String(10), nullable=True)  # left / right (matching)
    pair_key = db.Column(db.String(80), nullable=True)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)

    exercise = db.relationship("Exercise", back_populates="options")


class ExerciseAnswer(db.Model):
    __tablename__ = "exercise_answers"
    __table_args__ = (
        db.UniqueConstraint("exercise_id", "answer", name="uq_exercise_answer"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exercise_id = db.Column(
        db.Integer, db.ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False, index=True
    )
    answer = db.Column(db.String(400), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)

    exercise = db.relationship("Exercise", back_populates="accepted_answers")
