"""Model package: importing this module registers every table."""
from .course import Course, Language, Lesson, Unit, VocabularyWord, lesson_vocabulary
from .gamification import Achievement, ShopItem, UserAchievement, UserInventory
from .lesson import Exercise, ExerciseAnswer, ExerciseOption
from .progress import (
    AttemptAnswer,
    CourseEnrollment,
    DailyActivity,
    LessonAttempt,
    UnitCompletion,
    UserProgress,
    UserVocabulary,
)
from .user import User, UserCurrency, UserProfile

__all__ = [
    "User",
    "UserProfile",
    "UserCurrency",
    "Language",
    "Course",
    "Unit",
    "Lesson",
    "VocabularyWord",
    "lesson_vocabulary",
    "Exercise",
    "ExerciseOption",
    "ExerciseAnswer",
    "CourseEnrollment",
    "UserProgress",
    "LessonAttempt",
    "AttemptAnswer",
    "DailyActivity",
    "UnitCompletion",
    "UserVocabulary",
    "Achievement",
    "UserAchievement",
    "ShopItem",
    "UserInventory",
]
