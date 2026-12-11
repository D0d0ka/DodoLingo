"""Idempotent database seeding for languages, courses, achievements and shop."""
from __future__ import annotations

import random

from ..extensions import db
from ..models import (
    Achievement,
    Course,
    Exercise,
    ExerciseAnswer,
    ExerciseOption,
    Language,
    Lesson,
    ShopItem,
    Unit,
    VocabularyWord,
)
from .content import (
    ACHIEVEMENTS,
    CONCEPTS,
    COURSES,
    JAPANESE_ROMANIZATION,
    LANGUAGES,
    SENTENCES,
    SHOP_ITEMS,
    UNITS,
)


def _seed_languages() -> dict[str, Language]:
    languages = {language.code: language for language in Language.query.all()}
    for data in LANGUAGES:
        if data["code"] not in languages:
            language = Language(**data)
            db.session.add(language)
            languages[data["code"]] = language
    db.session.flush()
    return languages


def _seed_achievements() -> None:
    existing = {row.code for row in Achievement.query.all()}
    for data in ACHIEVEMENTS:
        if data["code"] not in existing:
            db.session.add(Achievement(**data))
    db.session.flush()


def _seed_shop() -> None:
    existing = {row.code for row in ShopItem.query.all()}
    for data in SHOP_ITEMS:
        if data["code"] not in existing:
            payload_value = data.get("payload_value")
            row = ShopItem(
                code=data["code"],
                name=data["name"],
                description=data["description"],
                category=data["category"],
                price_coins=data["price_coins"],
                icon=data["icon"],
                payload_type=data["payload_type"],
                payload_value=payload_value,
                effect_amount=data.get("effect_amount", 0),
                color=data.get("color", "#14b8a6"),
                sort_order=data.get("sort_order", 0),
            )
            db.session.add(row)
    db.session.flush()


def _add_option(exercise, position, label, *, is_correct=False, side=None, pair_key=None):
    db.session.add(
        ExerciseOption(
            exercise_id=exercise.id,
            position=position,
            label=label,
            value=label,
            is_correct=is_correct,
            side=side,
            pair_key=pair_key,
        )
    )


def _add_exercise(lesson, position, **kwargs) -> Exercise:
    exercise = Exercise(lesson_id=lesson.id, position=position, **kwargs)
    db.session.add(exercise)
    db.session.flush()
    return exercise


def _shuffled(values, rng):
    values = list(values)
    rng.shuffle(values)
    return values


def _build_lesson_exercises(
    lesson: Lesson,
    concepts: list[dict],
    sentence: dict,
    source_code: str,
    target_code: str,
    target_name: str,
    rng: random.Random,
) -> None:
    # 1. Multiple choice --------------------------------------------------
    source_word = concepts[0][source_code]
    options = _shuffled(concepts, rng)
    exercise = _add_exercise(
        lesson,
        1,
        type="multiple_choice",
        prompt="Choose the correct translation.",
        instruction=f"How do you say “{source_word}” in {target_name}?",
        question=source_word,
        correct_answer=concepts[0][target_code],
        explanation=f"“{concepts[0][target_code]}” means “{source_word}”.",
    )
    for index, concept in enumerate(options):
        _add_option(
            exercise,
            index,
            concept[target_code],
            is_correct=(concept["key"] == concepts[0]["key"]),
        )

    # 2. Translation ------------------------------------------------------
    exercise = _add_exercise(
        lesson,
        2,
        type="translation",
        prompt="Translate into " + target_name,
        instruction="Type your answer, then check it.",
        question=concepts[1][source_code],
        correct_answer=concepts[1][target_code],
        explanation=f"“{concepts[1][source_code]}” translates to “{concepts[1][target_code]}”.",
    )
    db.session.add(
        ExerciseAnswer(
            exercise_id=exercise.id,
            answer=concepts[1][target_code],
            position=1,
        )
    )

    # 3. Listening --------------------------------------------------------
    _add_exercise(
        lesson,
        3,
        type="listening",
        prompt="Listen and type what you hear.",
        instruction="Tap the speaker as many times as you need.",
        audio_text=concepts[2][target_code],
        correct_answer=concepts[2][target_code],
        explanation=f"You heard “{concepts[2][target_code]}” — {concepts[2][source_code]}.",
    )

    # 4. Fill in the blank ------------------------------------------------
    target_sentence = sentence[target_code]
    source_sentence = sentence[source_code]
    tokens = target_sentence.split()
    blank_index = len(tokens) - 1
    raw_blank = tokens[blank_index]
    blank_word = raw_blank.strip(".,!?¿¡\"'")
    display_tokens = list(tokens)
    display_tokens[blank_index] = "___"
    exercise = _add_exercise(
        lesson,
        4,
        type="fill_blank",
        prompt="Complete the sentence in " + target_name,
        instruction=f"Meaning: “{source_sentence}”",
        question=" ".join(display_tokens),
        correct_answer=blank_word,
        explanation=f"The full sentence is: {target_sentence}.",
    )
    db.session.add(
        ExerciseAnswer(exercise_id=exercise.id, answer=raw_blank, position=1)
    )

    # 5. Word order -------------------------------------------------------
    distractors = [
        concept[target_code]
        for concept in CONCEPTS
        if concept[target_code] not in tokens
    ]
    distractor_tokens = list(dict.fromkeys(distractors))[:2]
    word_options = _shuffled(tokens + distractor_tokens, rng)
    exercise = _add_exercise(
        lesson,
        5,
        type="word_order",
        prompt="Build the sentence in " + target_name,
        instruction="Tap the words in the right order.",
        question=source_sentence,
        correct_answer=target_sentence,
        explanation=f"The correct sentence is: {target_sentence}.",
    )
    for index, token in enumerate(word_options):
        _add_option(exercise, index, token)
    db.session.add(
        ExerciseAnswer(exercise_id=exercise.id, answer=target_sentence, position=1)
    )

    # 6. Matching ---------------------------------------------------------
    pair_labels = []
    exercise = _add_exercise(
        lesson,
        6,
        type="matching",
        prompt="Match the words with their translations.",
        instruction="Tap a word on the left, then its match on the right.",
        correct_answer=" ".join(concept[target_code] for concept in concepts),
        explanation="Matching pairs helps new words stick.",
    )
    left_options = _shuffled(concepts, rng)
    right_options = _shuffled(concepts, rng)
    position = 0
    for concept in left_options:
        _add_option(
            exercise,
            position,
            concept[source_code],
            side="left",
            pair_key=concept["key"],
        )
        position += 1
    for concept in right_options:
        _add_option(
            exercise,
            position,
            concept[target_code],
            side="right",
            pair_key=concept["key"],
        )
        position += 1
    for concept in concepts:
        pair_labels.append(f"{concept[source_code]} — {concept[target_code]}")
    exercise.correct_answer = "; ".join(pair_labels)


def _build_course(source: Language, target: Language, accent: str, course: Course | None = None) -> Course:
    if course is None:
        course = Course(
            slug=f"{source.code}-{target.code}",
            source_language_id=source.id,
            target_language_id=target.id,
            title=f"{target.name} for {source.name} speakers",
            subtitle=f"{source.flag} {source.name} → {target.flag} {target.name}",
            description=(
                f"A friendly, step-by-step {target.name} course built around short lessons, "
                f"real phrases and a dodo who cheers you on. Starting from {source.name}, "
                "you will read, write and speak with confidence."
            ),
            accent_color=accent,
            icon=target.flag,
        )
        db.session.add(course)
        db.session.flush()

    vocabulary: dict[str, VocabularyWord] = {}
    existing_words = {(word.target, word.translation): word for word in course.vocabulary_words}
    for concept in CONCEPTS:
        romanization = None
        if target.code == "ja":
            romanization = JAPANESE_ROMANIZATION.get(concept["ja"])
        word = existing_words.get((concept[target.code], concept[source.code]))
        if word is None:
            word = VocabularyWord(
                course_id=course.id,
                target=concept[target.code],
                translation=concept[source.code],
                romanization=romanization,
                part_of_speech="word",
            )
            db.session.add(word)
        vocabulary[concept["key"]] = word
    db.session.flush()

    for unit_index, unit_data in enumerate(UNITS, start=1):
        unit = next((item for item in course.units if item.position == unit_index), None)
        if unit is None:
            unit = Unit(
                course_id=course.id,
                position=unit_index,
                title=unit_data["title"],
                description=unit_data["description"],
                icon=unit_data["icon"],
                color=unit_data["color"],
                reward_coins=unit_data["reward_coins"],
            )
            db.session.add(unit)
            db.session.flush()

        for lesson_index, lesson_data in enumerate(unit_data["lessons"], start=1):
            if any(item.position == lesson_index for item in unit.lessons):
                continue
            lesson = Lesson(
                unit_id=unit.id,
                position=lesson_index,
                title=lesson_data["title"],
                description=lesson_data["description"],
                xp_reward=20,
                coin_reward=5,
                estimated_minutes=4,
            )
            db.session.add(lesson)
            db.session.flush()

            start, end = lesson_data["concepts"]
            lesson_concepts = CONCEPTS[start:end]
            lesson.vocabulary = [vocabulary[concept["key"]] for concept in lesson_concepts]
            sentence = SENTENCES[lesson_data["sentence"]]
            rng = random.Random(f"{course.slug}-{unit_index}-{lesson_index}")
            _build_lesson_exercises(
                lesson,
                lesson_concepts,
                sentence,
                source.code,
                target.code,
                target.name,
                rng,
            )
    return course


def seed_database() -> dict:
    """Seed anything missing. Safe to run repeatedly."""
    languages = _seed_languages()
    _seed_achievements()
    _seed_shop()
    existing_courses = {row.slug: row for row in Course.query.all()}
    created_courses = 0
    for data in COURSES:
        source = languages[data["source"]]
        target = languages[data["target"]]
        slug = f"{source.code}-{target.code}"
        existing = existing_courses.get(slug)
        _build_course(source, target, data["accent"], existing)
        created_courses += int(existing is None)
    db.session.commit()
    return {
        "languages": Language.query.count(),
        "courses": Course.query.count(),
        "courses_created": created_courses,
        "units": Unit.query.count(),
        "lessons": Lesson.query.count(),
        "exercises": Exercise.query.count(),
        "achievements": Achievement.query.count(),
        "shop_items": ShopItem.query.count(),
    }
