"""Language, course, unit, lesson and vocabulary models."""
from __future__ import annotations

from ..extensions import db
from ..utils import utcnow


class Language(db.Model):
    __tablename__ = "languages"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(8), unique=True, nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    native_name = db.Column(db.String(60), nullable=False)
    flag = db.Column(db.String(16), nullable=False, default="🌍")
    tts_locale = db.Column(db.String(20), nullable=False, default="en-US")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    courses_from = db.relationship(
        "Course",
        foreign_keys="Course.source_language_id",
        back_populates="source_language",
    )
    courses_to = db.relationship(
        "Course",
        foreign_keys="Course.target_language_id",
        back_populates="target_language",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Language {self.code}>"


class Course(db.Model):
    __tablename__ = "courses"
    __table_args__ = (
        db.UniqueConstraint("source_language_id", "target_language_id", name="uq_course_direction"),
    )

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)
    source_language_id = db.Column(
        db.Integer, db.ForeignKey("languages.id", ondelete="CASCADE"), nullable=False
    )
    target_language_id = db.Column(
        db.Integer, db.ForeignKey("languages.id", ondelete="CASCADE"), nullable=False
    )
    title = db.Column(db.String(120), nullable=False)
    subtitle = db.Column(db.String(160), nullable=True)
    description = db.Column(db.Text, nullable=False)
    accent_color = db.Column(db.String(16), nullable=False, default="#14b8a6")
    icon = db.Column(db.String(16), nullable=False, default="🌍")
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    source_language = db.relationship(
        "Language", foreign_keys=[source_language_id], back_populates="courses_from"
    )
    target_language = db.relationship(
        "Language", foreign_keys=[target_language_id], back_populates="courses_to"
    )
    units = db.relationship(
        "Unit",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="Unit.position",
        lazy="selectin",
    )
    vocabulary_words = db.relationship(
        "VocabularyWord", back_populates="course", cascade="all, delete-orphan"
    )
    enrollments = db.relationship(
        "CourseEnrollment", back_populates="course", cascade="all, delete-orphan"
    )

    @property
    def lesson_count(self) -> int:
        return sum(len(unit.lessons) for unit in self.units)

    @property
    def path(self) -> str:
        return f"/learn/{self.slug}"

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Course {self.slug}>"


class Unit(db.Model):
    __tablename__ = "units"
    __table_args__ = (db.UniqueConstraint("course_id", "position", name="uq_unit_position"),)

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(240), nullable=True)
    color = db.Column(db.String(16), nullable=False, default="#14b8a6")
    icon = db.Column(db.String(16), nullable=False, default="🌱")
    reward_coins = db.Column(db.Integer, nullable=False, default=30)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    course = db.relationship("Course", back_populates="units")
    lessons = db.relationship(
        "Lesson",
        back_populates="unit",
        cascade="all, delete-orphan",
        order_by="Lesson.position",
        lazy="selectin",
    )

    @property
    def lesson_count(self) -> int:
        return len(self.lessons)


class Lesson(db.Model):
    __tablename__ = "lessons"
    __table_args__ = (db.UniqueConstraint("unit_id", "position", name="uq_lesson_position"),)

    id = db.Column(db.Integer, primary_key=True)
    unit_id = db.Column(
        db.Integer, db.ForeignKey("units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(240), nullable=True)
    xp_reward = db.Column(db.Integer, nullable=False, default=20)
    coin_reward = db.Column(db.Integer, nullable=False, default=5)
    estimated_minutes = db.Column(db.Integer, nullable=False, default=4)
    is_published = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    unit = db.relationship("Unit", back_populates="lessons")
    exercises = db.relationship(
        "Exercise",
        back_populates="lesson",
        cascade="all, delete-orphan",
        order_by="Exercise.position",
        lazy="selectin",
    )
    vocabulary = db.relationship(
        "VocabularyWord",
        secondary="lesson_vocabulary",
        back_populates="lessons",
        lazy="selectin",
    )

    @property
    def course(self) -> Course:
        return self.unit.course

    @property
    def exercise_count(self) -> int:
        return len(self.exercises)


class VocabularyWord(db.Model):
    __tablename__ = "vocabulary_words"
    __table_args__ = (
        db.UniqueConstraint("course_id", "target", "translation", name="uq_vocab_course_word"),
    )

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target = db.Column(db.String(160), nullable=False)
    translation = db.Column(db.String(160), nullable=False)
    romanization = db.Column(db.String(160), nullable=True)
    part_of_speech = db.Column(db.String(30), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    course = db.relationship("Course", back_populates="vocabulary_words")
    lessons = db.relationship(
        "Lesson", secondary="lesson_vocabulary", back_populates="vocabulary"
    )


lesson_vocabulary = db.Table(
    "lesson_vocabulary",
    db.Column("lesson_id", db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True),
    db.Column(
        "vocabulary_word_id",
        db.Integer,
        db.ForeignKey("vocabulary_words.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
