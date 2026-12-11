/* ==========================================================================
   Dodolingo lesson engine
   Handles all six exercise types, server-validated answers, hearts, progress
   and the result celebration. Correct answers only ever live on the server.
   ========================================================================== */
(function () {
  "use strict";

  const app = document.getElementById("lesson-app");
  if (!app) return;

  const startUrl = app.dataset.startUrl;
  const answerUrlTemplate = app.dataset.answerUrl;
  const completeUrlTemplate = app.dataset.completeUrl;
  const lessonUrlTemplate = app.dataset.lessonUrl;
  const courseUrl = app.dataset.courseUrl;
  const fallbackLocale = app.dataset.ttsLocale || "en-US";

  const loader = document.getElementById("lesson-loader");
  const errorBox = document.getElementById("lesson-error");
  const errorMessage = document.getElementById("lesson-error-message");
  const retryButton = document.getElementById("lesson-retry");
  const panel = document.getElementById("exercise-panel");
  const footer = document.getElementById("lesson-footer");
  const typeLabel = document.getElementById("exercise-type");
  const practiceTag = document.getElementById("practice-tag");
  const promptEl = document.getElementById("exercise-prompt");
  const instructionEl = document.getElementById("exercise-instruction");
  const bodyEl = document.getElementById("exercise-body");
  const feedback = document.getElementById("feedback");
  const feedbackIcon = document.getElementById("feedback-icon");
  const feedbackTitle = document.getElementById("feedback-title");
  const feedbackText = document.getElementById("feedback-text");
  const feedbackAnswer = document.getElementById("feedback-answer");
  const feedbackAnswerText = document.getElementById("feedback-answer-text");
  const feedbackExplanation = document.getElementById("feedback-explanation");
  const checkButton = document.getElementById("check-btn");
  const continueButton = document.getElementById("continue-btn");
  const counterEl = document.getElementById("lesson-counter");
  const progressFill = document.getElementById("lesson-progress-fill");
  const heartsWrap = document.getElementById("lesson-hearts");
  const heartCountEl = document.getElementById("heart-count");
  const resultModal = document.getElementById("result-modal");
  const heartsModal = document.getElementById("hearts-modal");
  const confettiLayer = document.getElementById("confetti-layer");

  const TYPE_LABELS = {
    multiple_choice: "Multiple choice",
    translation: "Translation",
    listening: "Listening",
    fill_blank: "Fill in the blank",
    word_order: "Word order",
    matching: "Matching",
  };

  const state = {
    attemptId: null,
    exercises: [],
    index: 0,
    total: 0,
    hearts: 5,
    answered: 0,
    isPractice: false,
    lesson: null,
    answer: null,
    answerOrder: [],
    pairs: [],
    selected: null,
    submitted: false,
    failed: false,
    completing: false,
    correctCount: 0,
    matchItems: [],
  };

  /* ------------------------------------------------------------------ *
   * Helpers
   * ------------------------------------------------------------------ */
  function replaceId(template, id) {
    return String(template).replace(/\/0(?=\/|$)/, "/" + id);
  }

  function sound(name) {
    if (window.DodoSound) window.DodoSound.play(name);
  }

  function toast(message, type) {
    if (window.dodoToast) window.dodoToast(message, type || "info");
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showLoader(show) {
    if (loader) loader.hidden = !show;
  }

  function setFooter(show) {
    if (footer) footer.hidden = !show;
  }

  function setPanel(show) {
    if (panel) panel.hidden = !show;
  }

  function resetFeedback() {
    if (!feedback) return;
    feedback.hidden = true;
    feedback.classList.remove("is-wrong", "is-correct");
  }

  function setHearts(value) {
    if (typeof value !== "number" || Number.isNaN(value)) return;
    const previous = state.hearts;
    state.hearts = Math.max(0, Math.min(5, value));
    if (heartsWrap) {
      heartsWrap.querySelectorAll(".lesson-heart").forEach(function (heart, index) {
        const empty = index >= state.hearts;
        heart.classList.toggle("is-empty", empty);
        if (empty && index >= previous && index < previous + 2) {
          heart.classList.add("is-breaking");
          window.setTimeout(function () {
            heart.classList.remove("is-breaking");
          }, 500);
        }
      });
    }
    if (heartCountEl) heartCountEl.textContent = state.hearts;
  }

  function setProgress(answered) {
    state.answered = Math.max(0, Math.min(state.total, answered));
    const percent = state.total ? Math.round((state.answered / state.total) * 100) : 0;
    if (progressFill) progressFill.style.width = percent + "%";
    if (counterEl) counterEl.textContent = state.answered + " / " + state.total;
  }

  function updateCheckState() {
    let enabled = false;
    const exercise = currentExercise();
    if (!exercise) enabled = false;
    else if (exercise.type === "multiple_choice") enabled = state.selected !== null;
    else if (exercise.type === "word_order") enabled = state.answerOrder.length > 0;
    else if (exercise.type === "matching") {
      const leftCount = exercise.options.filter(function (option) {
        return option.side === "left";
      }).length;
      enabled = state.pairs.length === leftCount && leftCount > 0;
    } else {
      enabled = typeof state.answer === "string" && state.answer.trim().length > 0;
    }
    if (checkButton) checkButton.disabled = state.submitted || !enabled;
  }

  function currentExercise() {
    return state.exercises[state.index] || null;
  }

  function showError(message) {
    setPanel(false);
    setFooter(false);
    showLoader(false);
    if (errorBox) {
      errorBox.hidden = false;
      if (errorMessage) errorMessage.textContent = message;
    }
  }

  function hideError() {
    if (errorBox) errorBox.hidden = true;
  }

  /* ------------------------------------------------------------------ *
   * Start
   * ------------------------------------------------------------------ */
  async function startLesson() {
    hideError();
    setPanel(false);
    setFooter(false);
    resetFeedback();
    showLoader(true);
    state.answer = null;
    state.answerOrder = [];
    state.pairs = [];
    state.selected = null;
    state.submitted = false;
    state.failed = false;
    state.completing = false;
    state.index = 0;

    try {
      const data = await window.DodoAPI.fetch(startUrl, { method: "POST", body: {} });
      state.attemptId = data.attempt_id;
      state.exercises = Array.isArray(data.exercises) ? data.exercises : [];
      state.total = data.total || state.exercises.length;
      state.isPractice = Boolean(data.is_practice);
      state.lesson = data.lesson || null;
      state.hearts = data.hearts;
      state.answered = 0;

      if (!state.exercises.length) {
        showError("This lesson doesn't have any exercises yet.");
        return;
      }

      setHearts(data.hearts);
      setProgress(0);
      showLoader(false);
      setPanel(true);
      setFooter(true);
      if (practiceTag) practiceTag.hidden = !state.isPractice;
      renderExercise(0);
    } catch (error) {
      if (error.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (error.data && error.data.code === "hearts_empty") {
        showHeartsModal();
        showError(error.message);
        return;
      }
      showError(error.message || "We couldn't start this lesson. Please try again.");
    }
  }

  /* ------------------------------------------------------------------ *
   * Renderers
   * ------------------------------------------------------------------ */
  function renderExercise(index) {
    const exercise = state.exercises[index];
    if (!exercise) return;

    state.index = index;
    state.answer = null;
    state.answerOrder = [];
    state.pairs = [];
    state.selected = null;
    state.matchItems = [];
    state.submitted = false;

    resetFeedback();
    if (checkButton) {
      checkButton.hidden = false;
      checkButton.disabled = true;
      checkButton.textContent = "Check";
    }
    if (continueButton) continueButton.hidden = true;
    if (practiceTag) practiceTag.hidden = !state.isPractice;

    if (typeLabel) typeLabel.textContent = exercise.type_label || TYPE_LABELS[exercise.type] || "Exercise";
    if (promptEl) promptEl.textContent = exercise.prompt || "Practice";
    if (instructionEl) instructionEl.textContent = exercise.instruction || "";
    if (bodyEl) bodyEl.innerHTML = "";

    const renderers = {
      multiple_choice: renderMultipleChoice,
      translation: renderTranslation,
      fill_blank: renderFillBlank,
      listening: renderListening,
      word_order: renderWordOrder,
      matching: renderMatching,
    };
    const renderer = renderers[exercise.type];
    if (!renderer) {
      if (bodyEl) {
        bodyEl.innerHTML =
          '<p class="answer-hint">This exercise type is not supported yet.</p>';
      }
      return;
    }
    renderer(exercise);
    updateCheckState();
  }

  function questionBlock(text) {
    if (!text) return null;
    const node = document.createElement("div");
    node.className = "exercise-question";
    node.textContent = text;
    return node;
  }

  function cloneTemplate(id) {
    const template = document.getElementById(id);
    if (!template) return null;
    return template.content.cloneNode(true);
  }

  function enableTextAnswer(input) {
    if (!input) return;
    input.addEventListener("input", function () {
      state.answer = input.value;
      updateCheckState();
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        event.preventDefault();
        if (!checkButton.disabled) checkAnswer();
      }
    });
    window.setTimeout(function () {
      input.focus();
    }, 60);
  }

  function renderMultipleChoice(exercise) {
    const fragment = cloneTemplate("tpl-multiple_choice");
    if (!fragment || !bodyEl) return;
    bodyEl.appendChild(fragment);
    const question = questionBlock(exercise.question);
    if (question) bodyEl.insertBefore(question, bodyEl.firstChild);

    const list = bodyEl.querySelector("[data-option-list]");
    if (!list) return;
    const options = Array.isArray(exercise.options) ? exercise.options : [];
    options.forEach(function (option, index) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "option-btn";
      button.dataset.optionId = String(option.id);
      button.setAttribute("aria-pressed", "false");
      button.innerHTML =
        '<span class="option-btn__key">' +
        String.fromCharCode(65 + index) +
        '</span><span class="option-btn__label">' +
        escapeHtml(option.label) +
        "</span>";
      button.addEventListener("click", function () {
        if (state.submitted) return;
        state.selected = option.id;
        list.querySelectorAll(".option-btn").forEach(function (item) {
          item.classList.toggle("is-selected", item === button);
          item.setAttribute("aria-pressed", item === button ? "true" : "false");
        });
        sound("click");
        updateCheckState();
      });
      list.appendChild(button);
    });
  }

  function renderTranslation(exercise) {
    const fragment = cloneTemplate("tpl-translation");
    if (!fragment || !bodyEl) return;
    bodyEl.appendChild(fragment);
    const question = questionBlock(exercise.question);
    if (question) bodyEl.insertBefore(question, bodyEl.firstChild);
    enableTextAnswer(bodyEl.querySelector("[data-text-answer]"));
  }

  function renderFillBlank(exercise) {
    const fragment = cloneTemplate("tpl-fill_blank");
    if (!fragment || !bodyEl) return;
    bodyEl.appendChild(fragment);
    const sentence = bodyEl.querySelector("[data-blank-sentence]");
    if (sentence) {
      const parts = String(exercise.question || "").split("___");
      parts.forEach(function (part, index) {
        if (index > 0) {
          const gap = document.createElement("span");
          gap.className = "blank-gap";
          gap.textContent = "____";
          sentence.appendChild(gap);
        }
        sentence.appendChild(document.createTextNode(part));
      });
      if (parts.length === 1) sentence.textContent = exercise.question || "";
    }
    enableTextAnswer(bodyEl.querySelector("[data-text-answer]"));
  }

  function chooseVoice(locale) {
    if (!window.speechSynthesis) return null;
    const voices = window.speechSynthesis.getVoices();
    if (!voices || !voices.length) return null;
    const exact = voices.find(function (voice) {
      return voice.lang && voice.lang.toLowerCase() === String(locale).toLowerCase();
    });
    if (exact) return exact;
    const prefix = String(locale).split("-")[0].toLowerCase();
    return (
      voices.find(function (voice) {
        return voice.lang && voice.lang.toLowerCase().indexOf(prefix) === 0;
      }) || null
    );
  }

  function speak(text, slow, button) {
    if (!text) return;
    if (!("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") {
      toast("Your browser doesn't support speech playback. You can still type the answer.", "error");
      return;
    }
    const locale = currentExercise() && currentExercise().tts_locale
      ? currentExercise().tts_locale
      : fallbackLocale;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = locale;
    utterance.rate = slow ? 0.58 : 0.92;
    utterance.pitch = 1;
    const voice = chooseVoice(locale);
    if (voice) utterance.voice = voice;
    if (button) button.classList.add("is-playing");
    utterance.onend = function () {
      if (button) button.classList.remove("is-playing");
    };
    utterance.onerror = function () {
      if (button) button.classList.remove("is-playing");
    };
    window.speechSynthesis.speak(utterance);
  }

  function renderListening(exercise) {
    const fragment = cloneTemplate("tpl-listening");
    if (!fragment || !bodyEl) return;
    bodyEl.appendChild(fragment);

    const audioText = exercise.audio_text || "";
    const playButton = bodyEl.querySelector("[data-play-audio]");
    const slowButton = bodyEl.querySelector("[data-play-audio-slow]");
    if (playButton) {
      playButton.addEventListener("click", function () {
        speak(audioText, false, playButton);
      });
    }
    if (slowButton) {
      slowButton.addEventListener("click", function () {
        speak(audioText, true, playButton);
      });
    }
    enableTextAnswer(bodyEl.querySelector("[data-text-answer]"));
    window.setTimeout(function () {
      speak(audioText, false, playButton);
    }, 380);
  }

  function renderWordOrder(exercise) {
    const fragment = cloneTemplate("tpl-word_order");
    if (!fragment || !bodyEl) return;
    bodyEl.appendChild(fragment);
    const question = questionBlock(exercise.question);
    if (question) bodyEl.insertBefore(question, bodyEl.firstChild);

    drawWordOrder(exercise);
  }

  function drawWordOrder(exercise) {
    const answerArea = bodyEl.querySelector("[data-word-answer]");
    const bank = bodyEl.querySelector("[data-word-bank]");
    if (!answerArea || !bank) return;
    const options = Array.isArray(exercise.options) ? exercise.options : [];
    const byId = {};
    options.forEach(function (option) {
      byId[option.id] = option;
    });

    answerArea.innerHTML = "";
    if (!state.answerOrder.length) {
      const placeholder = document.createElement("span");
      placeholder.className = "word-answer__placeholder";
      placeholder.textContent = "Tap the words below to build your sentence";
      answerArea.appendChild(placeholder);
    }

    state.answerOrder.forEach(function (id, position) {
      const option = byId[id];
      if (!option) return;
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "word-chip";
      chip.textContent = option.label;
      chip.title = "Remove word";
      chip.addEventListener("click", function () {
        if (state.submitted) return;
        state.answerOrder.splice(position, 1);
        sound("click");
        drawWordOrder(exercise);
        updateCheckState();
      });
      answerArea.appendChild(chip);
    });

    bank.innerHTML = "";
    options.forEach(function (option) {
      const token = document.createElement("button");
      token.type = "button";
      token.className = "word-token";
      token.textContent = option.label;
      const inUse = state.answerOrder.indexOf(option.id) !== -1;
      if (inUse) token.classList.add("is-used");
      token.addEventListener("click", function () {
        if (state.submitted) return;
        state.answerOrder.push(option.id);
        sound("click");
        drawWordOrder(exercise);
        updateCheckState();
      });
      bank.appendChild(token);
    });
  }

  function renderMatching(exercise) {
    const fragment = cloneTemplate("tpl-matching");
    if (!fragment || !bodyEl) return;
    bodyEl.appendChild(fragment);

    const leftColumn = bodyEl.querySelector("[data-match-left]");
    const rightColumn = bodyEl.querySelector("[data-match-right]");
    if (!leftColumn || !rightColumn) return;
    const options = Array.isArray(exercise.options) ? exercise.options : [];
    const left = options.filter(function (option) {
      return option.side === "left";
    });
    const right = options.filter(function (option) {
      return option.side === "right";
    });

    function makeItem(option, side) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "match-item match-item--" + side;
      button.dataset.optionId = String(option.id);
      button.dataset.side = side;
      button.textContent = option.label;
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", function () {
        if (state.submitted) return;
        selectMatchItem(button, exercise);
      });
      state.matchItems.push(button);
      (side === "left" ? leftColumn : rightColumn).appendChild(button);
    }

    left.forEach(function (option) {
      makeItem(option, "left");
    });
    right.forEach(function (option) {
      makeItem(option, "right");
    });
  }

  function selectMatchItem(button, exercise) {
    if (button.classList.contains("is-matched")) return;

    if (!state.selected) {
      state.selected = button;
      button.classList.add("is-selected");
      button.setAttribute("aria-pressed", "true");
      sound("click");
      return;
    }

    if (state.selected === button) {
      button.classList.remove("is-selected");
      button.setAttribute("aria-pressed", "false");
      state.selected = null;
      return;
    }

    if (state.selected.dataset.side === button.dataset.side) {
      state.selected.classList.remove("is-selected");
      state.selected.setAttribute("aria-pressed", "false");
      state.selected = button;
      button.classList.add("is-selected");
      button.setAttribute("aria-pressed", "true");
      sound("click");
      return;
    }

    const first = state.selected;
    const leftItem = first.dataset.side === "left" ? first : button;
    const rightItem = first.dataset.side === "right" ? first : button;

    first.classList.remove("is-selected");
    first.setAttribute("aria-pressed", "false");
    leftItem.classList.add("is-matched");
    rightItem.classList.add("is-matched");
    state.pairs.push([Number(leftItem.dataset.optionId), Number(rightItem.dataset.optionId)]);
    state.selected = null;
    sound("click");
    updateCheckState();

    const leftCount = exercise.options.filter(function (option) {
      return option.side === "left";
    }).length;
    if (state.pairs.length === leftCount) {
      window.setTimeout(function () {
        checkAnswer();
      }, 260);
    }
  }

  /* ------------------------------------------------------------------ *
   * Answer submission
   * ------------------------------------------------------------------ */
  function lockExercise() {
    if (bodyEl) {
      bodyEl.querySelectorAll("button").forEach(function (button) {
        button.disabled = true;
      });
      bodyEl.querySelectorAll("input").forEach(function (input) {
        input.disabled = true;
      });
    }
  }

  function markExerciseResult(exercise, result) {
    const correct = Boolean(result.correct);
    if (exercise.type === "multiple_choice") {
      const options = Array.isArray(exercise.options) ? exercise.options : [];
      const correctOption = options.find(function (option) {
        return option.label === result.correct_answer;
      });
      bodyEl.querySelectorAll(".option-btn").forEach(function (button) {
        const id = Number(button.dataset.optionId);
        if (correctOption && id === correctOption.id) button.classList.add("is-correct");
        else if (id === state.selected) button.classList.add("is-wrong");
        else button.classList.add("is-dimmed");
      });
    } else if (exercise.type === "word_order") {
      const area = bodyEl.querySelector("[data-word-answer]");
      if (area) area.classList.add(correct ? "is-correct" : "is-wrong");
    } else if (exercise.type === "matching") {
      bodyEl.querySelectorAll(".match-item.is-matched").forEach(function (item) {
        if (!correct) {
          item.classList.remove("is-matched");
          item.classList.add("is-wrong");
        }
      });
    } else {
      const input = bodyEl.querySelector("input");
      if (input) input.classList.add(correct ? "is-correct" : "is-wrong");
    }
  }

  function buildAnswer(exercise) {
    if (exercise.type === "multiple_choice") return state.selected;
    if (exercise.type === "word_order") return state.answerOrder.slice();
    if (exercise.type === "matching") return state.pairs.slice();
    return (state.answer || "").trim();
  }

  async function checkAnswer() {
    const exercise = currentExercise();
    if (!exercise || state.submitted) return;
    const answer = buildAnswer(exercise);
    if (answer === null || answer === undefined || (Array.isArray(answer) && !answer.length)) return;

    checkButton.disabled = true;
    checkButton.textContent = "Checking…";

    try {
      const result = await window.DodoAPI.fetch(
        replaceId(answerUrlTemplate, state.attemptId),
        { method: "POST", body: { exercise_id: exercise.id, answer: answer } }
      );
      state.submitted = true;
      state.correctCount = result.correct_count || 0;
      lockExercise();
      markExerciseResult(exercise, result);

      if (result.correct) {
        feedbackIcon.textContent = "✓";
        feedbackTitle.textContent = "Nice work!";
        sound("success");
      } else {
        feedbackIcon.textContent = "✕";
        feedbackTitle.textContent = "Not quite";
        sound("error");
        window.setTimeout(function () {
          sound("heartLost");
        }, 160);
      }
      feedbackText.textContent = result.feedback || "";

      if (!result.correct && result.correct_answer) {
        feedbackAnswer.hidden = false;
        feedbackAnswerText.textContent = result.correct_answer;
      } else {
        feedbackAnswer.hidden = true;
      }

      if (result.explanation) {
        feedbackExplanation.hidden = false;
        feedbackExplanation.textContent = result.explanation;
      } else {
        feedbackExplanation.hidden = true;
      }

      feedback.classList.toggle("is-wrong", !result.correct);
      feedback.classList.toggle("is-correct", Boolean(result.correct));
      feedback.hidden = false;

      setHearts(result.hearts);
      setProgress(result.answered || state.answered + 1);

      checkButton.textContent = "Check";
      checkButton.hidden = true;

      if (result.out_of_hearts) {
        state.failed = true;
        continueButton.hidden = true;
        window.setTimeout(showHeartsModal, 950);
        return;
      }

      continueButton.hidden = false;
      continueButton.innerHTML =
        state.index >= state.exercises.length - 1
          ? 'See results <svg class="icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'
          : 'Continue <svg class="icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>';
      continueButton.focus({ preventScroll: true });
    } catch (error) {
      checkButton.textContent = "Check";
      updateCheckState();
      toast(error.message || "We couldn't check that answer. Please try again.", "error");
      sound("error");
    }
  }

  /* ------------------------------------------------------------------ *
   * Complete + result
   * ------------------------------------------------------------------ */
  async function completeLesson() {
    if (state.completing) return;
    state.completing = true;
    continueButton.disabled = true;
    continueButton.textContent = "Saving…";

    try {
      const data = await window.DodoAPI.fetch(
        replaceId(completeUrlTemplate, state.attemptId),
        { method: "POST", body: {} }
      );
      renderResult(data.summary || {});
    } catch (error) {
      state.completing = false;
      continueButton.disabled = false;
      continueButton.textContent = "See results";
      toast(error.message || "We couldn't save this lesson. Please try again.", "error");
    }
  }

  function renderResult(summary) {
    const modal = resultModal;
    if (!modal) return;

    const title = document.getElementById("result-title");
    const subtitle = document.getElementById("result-subtitle");
    const eyebrow = document.getElementById("result-eyebrow");
    const xp = document.getElementById("result-xp");
    const coins = document.getElementById("result-coins");
    const accuracy = document.getElementById("result-accuracy");
    const rewards = document.getElementById("result-rewards");
    const achievementsWrap = document.getElementById("result-achievements");
    const achievementList = document.getElementById("result-achievement-list");
    const dailyLabel = document.getElementById("result-daily-label");
    const dailyFill = document.getElementById("result-daily-fill");
    const dailyNote = document.getElementById("result-daily-note");
    const streakValue = document.getElementById("result-streak-value");
    const streakNote = document.getElementById("result-streak-note");
    const nextButton = document.getElementById("result-next");
    const backButton = document.getElementById("result-back");

    if (eyebrow) eyebrow.textContent = summary.is_practice ? "Practice complete" : "Lesson complete";
    if (title) {
      title.textContent = summary.course_complete
        ? "Course complete!"
        : summary.perfect
        ? "Flawless flight!"
        : "You did it!";
    }
    if (subtitle) {
      if (summary.course_complete) {
        subtitle.textContent = "You finished every lesson in this course. Dodo is framing the certificate.";
      } else if (summary.is_practice) {
        subtitle.textContent = "Practice makes permanent. Your recall is getting sharper.";
      } else if (summary.perfect) {
        subtitle.textContent = "A perfect lesson. Dodo may never recover from the excitement.";
      } else {
        subtitle.textContent = "Every mistake is a word you'll remember better next time.";
      }
    }

    if (xp) xp.textContent = "+" + (summary.xp_earned || 0);
    if (coins) coins.textContent = "+" + (summary.coins_earned || 0);
    if (accuracy) accuracy.textContent = (summary.accuracy || 0) + "%";

    if (rewards) {
      rewards.innerHTML = "";
      const rows = [];
      if (summary.base_xp) rows.push({ icon: "⚡", title: "Lesson XP", note: "Earned this session", value: "+" + summary.base_xp + " XP" });
      if (summary.bonus_xp) rows.push({ icon: "💎", title: "Perfect bonus", note: "No mistakes", value: "+" + summary.bonus_xp + " XP" });
      (summary.unit_rewards || []).forEach(function (unit) {
        rows.push({ icon: unit.icon || "🎁", title: unit.unit_title, note: "Unit complete reward", value: "+" + unit.coins + " coins" });
      });
      if (summary.achievement_xp || summary.achievement_coins) {
        const bits = [];
        if (summary.achievement_xp) bits.push("+" + summary.achievement_xp + " XP");
        if (summary.achievement_coins) bits.push("+" + summary.achievement_coins + " coins");
        rows.push({ icon: "🏅", title: "Achievement bonus", note: "New milestone", value: bits.join(" · ") });
      }
      rows.forEach(function (row) {
        const node = document.createElement("div");
        node.className = "result-reward";
        node.innerHTML =
          '<span class="result-reward__icon">' +
          row.icon +
          '</span><span class="result-reward__copy"><strong>' +
          escapeHtml(row.title) +
          "</strong><span>" +
          escapeHtml(row.note) +
          "</span></span><strong>" +
          escapeHtml(row.value) +
          "</strong>";
        rewards.appendChild(node);
      });
      rewards.hidden = rows.length === 0;
    }

    if (achievementsWrap && achievementList) {
      achievementList.innerHTML = "";
      const list = summary.new_achievements || [];
      list.forEach(function (achievement) {
        const node = document.createElement("div");
        node.className = "result-achievement";
        node.innerHTML =
          '<span class="result-achievement__icon">' +
          (achievement.icon || "🏅") +
          '</span><div><strong>' +
          escapeHtml(achievement.name || "Achievement") +
          "</strong><span>" +
          escapeHtml(achievement.description || "") +
          "</span></div>";
        achievementList.appendChild(node);
      });
      achievementsWrap.hidden = list.length === 0;
    }

    const daily = summary.daily_goal || { xp: 0, goal: 20, percent: 0, met: false };
    if (dailyLabel) dailyLabel.textContent = daily.xp + " / " + daily.goal + " XP";
    if (dailyFill) dailyFill.style.width = Math.max(0, Math.min(100, daily.percent || 0)) + "%";
    if (dailyNote) {
      dailyNote.textContent = daily.met
        ? "Daily goal complete — Dodo is doing a little celebratory wiggle."
        : Math.max(0, daily.goal - daily.xp) + " XP to go. A tiny bit more and the goal is yours.";
    }

    if (streakValue) streakValue.textContent = summary.streak || 0;
    if (streakNote) {
      streakNote.textContent =
        summary.streak && summary.longest_streak && summary.streak >= summary.longest_streak
          ? "· personal best!"
          : "";
    }

    if (backButton) backButton.href = courseUrl;
    if (nextButton) {
      if (summary.next_lesson_id) {
        nextButton.href = replaceId(lessonUrlTemplate, summary.next_lesson_id);
        nextButton.innerHTML =
          'Continue <svg class="icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>';
      } else {
        nextButton.href = courseUrl;
        nextButton.textContent = "Back to path";
      }
    }

    modal.hidden = false;
    document.body.classList.add("modal-open");
    sound("complete");
    if (window.DodoConfetti) {
      window.DodoConfetti.burst(110, confettiLayer);
      window.setTimeout(function () {
        window.DodoConfetti.burst(70, confettiLayer);
      }, 500);
    }
  }

  function showHeartsModal() {
    if (!heartsModal) return;
    heartsModal.hidden = false;
    document.body.classList.add("modal-open");
  }

  /* ------------------------------------------------------------------ *
   * Events
   * ------------------------------------------------------------------ */
  if (checkButton) checkButton.addEventListener("click", checkAnswer);

  if (continueButton) {
    continueButton.addEventListener("click", function () {
      if (state.failed) return;
      if (state.index >= state.exercises.length - 1) {
        completeLesson();
        return;
      }
      renderExercise(state.index + 1);
    });
  }

  if (retryButton) retryButton.addEventListener("click", startLesson);

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      if (resultModal && !resultModal.hidden) {
        window.location.href = courseUrl;
      }
    }
  });

  startLesson();
})();
