/* ==========================================================================
   Dodolingo — shared UI behaviour
   Theme switching, toasts, password fields, sounds, confetti and a tiny
   fetch wrapper that always sends the CSRF token.
   ========================================================================== */
(function () {
  "use strict";

  const THEME_KEY = "dodolingo-theme";
  const root = document.documentElement;
  const body = document.body;

  function csrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  function isAuthed() {
    return body.classList.contains("is-authed");
  }

  /* ------------------------------------------------------------------ *
   * Toasts
   * ------------------------------------------------------------------ */
  function toastRegion() {
    let region = document.getElementById("toast-region");
    if (!region) {
      region = document.createElement("div");
      region.id = "toast-region";
      region.className = "toast-region";
      region.setAttribute("aria-live", "polite");
      region.setAttribute("aria-atomic", "true");
      document.body.appendChild(region);
    }
    return region;
  }

  function dismissToast(node) {
    if (!node || node.classList.contains("is-leaving")) return;
    node.classList.add("is-leaving");
    window.setTimeout(function () {
      if (node.parentNode) node.parentNode.removeChild(node);
    }, 240);
  }

  function showToast(message, type) {
    if (!message) return;
    const node = document.createElement("div");
    node.className = "toast toast--" + (type || "info");
    node.setAttribute("role", "status");

    const dot = document.createElement("span");
    dot.className = "toast__dot";

    const text = document.createElement("span");
    text.textContent = message;

    const close = document.createElement("button");
    close.type = "button";
    close.className = "toast__close";
    close.setAttribute("aria-label", "Dismiss notification");
    close.innerHTML = "&times;";
    close.addEventListener("click", function () {
      dismissToast(node);
    });

    node.appendChild(dot);
    node.appendChild(text);
    node.appendChild(close);
    toastRegion().appendChild(node);
    window.setTimeout(function () {
      dismissToast(node);
    }, 6000);
    return node;
  }

  function wireToasts() {
    document.querySelectorAll(".toast__close").forEach(function (button) {
      button.addEventListener("click", function () {
        dismissToast(button.closest(".toast"));
      });
    });
    document.querySelectorAll("#toast-region .toast").forEach(function (node) {
      window.setTimeout(function () {
        dismissToast(node);
      }, 6500);
    });
  }

  /* ------------------------------------------------------------------ *
   * Theme
   * ------------------------------------------------------------------ */
  function currentTheme() {
    return root.dataset.theme === "dark" ? "dark" : "light";
  }

  function applyTheme(theme, persistRemote) {
    root.dataset.theme = theme;
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (error) {
      /* storage can be unavailable in private mode */
    }
    document
      .querySelectorAll('[data-theme-toggle]')
      .forEach(function (button) {
        button.setAttribute(
          "aria-label",
          theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
        );
        button.setAttribute("title", button.getAttribute("aria-label"));
      });
    const themeColor = document.querySelector('meta[name="theme-color"]');
    if (themeColor) themeColor.setAttribute("content", theme === "dark" ? "#0b1917" : "#14b8a6");

    if (persistRemote !== false && isAuthed()) {
      fetch("/settings/theme", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify({ theme: theme }),
        credentials: "same-origin",
      }).catch(function () {
        /* theme still applies locally if the network is unavailable */
      });
    }
  }

  function wireTheme() {
    if (!root.dataset.theme) applyTheme("light", false);
    document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
      button.addEventListener("click", function () {
        applyTheme(currentTheme() === "dark" ? "light" : "dark", true);
        Sound.play("click");
      });
    });
  }

  /* Re-apply stored preference after the page paints so server and client agree. */
  function restoreTheme() {
    try {
      const stored = localStorage.getItem(THEME_KEY);
      if (stored === "light" || stored === "dark") {
        root.dataset.theme = stored;
      }
    } catch (error) {
      /* ignore */
    }
  }

  /* ------------------------------------------------------------------ *
   * Sound engine — synthesised with the Web Audio API (no assets needed)
   * ------------------------------------------------------------------ */
  const Sound = (function () {
    let context = null;

    function enabled() {
      return body.getAttribute("data-sound") !== "off";
    }

    function ensureContext() {
      if (!enabled()) return null;
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      if (!context) context = new Ctx();
      if (context.state === "suspended") context.resume().catch(function () {});
      return context;
    }

    function tone(options) {
      const ctx = ensureContext();
      if (!ctx) return;
      const now = ctx.currentTime + (options.when || 0);
      const oscillator = ctx.createOscillator();
      const gain = ctx.createGain();
      oscillator.type = options.type || "sine";
      oscillator.frequency.setValueAtTime(options.freq || 440, now);
      if (options.glide) {
        oscillator.frequency.exponentialRampToValueAtTime(
          Math.max(40, options.glide),
          now + (options.duration || 0.15)
        );
      }
      const peak = options.gain == null ? 0.055 : options.gain;
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(peak, now + 0.012);
      gain.gain.exponentialRampToValueAtTime(
        0.0001,
        now + (options.duration || 0.15)
      );
      oscillator.connect(gain);
      gain.connect(ctx.destination);
      oscillator.start(now);
      oscillator.stop(now + (options.duration || 0.15) + 0.02);
    }

    function sequence(notes, type, gain) {
      notes.forEach(function (note, index) {
        tone({
          freq: note,
          duration: 0.16,
          type: type || "sine",
          gain: gain || 0.05,
          when: index * 0.1,
        });
      });
    }

    const api = {
      get enabled() {
        return enabled();
      },
      setEnabled: function (value) {
        body.setAttribute("data-sound", value ? "on" : "off");
      },
      click: function () {
        tone({ freq: 520, duration: 0.05, type: "triangle", gain: 0.03 });
      },
      success: function () {
        sequence([523.25, 659.25, 783.99], "sine", 0.05);
      },
      error: function () {
        tone({ freq: 210, glide: 120, duration: 0.22, type: "sawtooth", gain: 0.035 });
      },
      heartLost: function () {
        tone({ freq: 196, glide: 90, duration: 0.3, type: "triangle", gain: 0.045 });
      },
      complete: function () {
        sequence([523.25, 659.25, 783.99, 1046.5], "sine", 0.055);
      },
      purchase: function () {
        sequence([659.25, 880, 1174.66], "triangle", 0.045);
      },
      play: function (name) {
        if (api[name]) api[name]();
      },
    };
    return api;
  })();

  /* ------------------------------------------------------------------ *
   * Confetti
   * ------------------------------------------------------------------ */
  const Confetti = (function () {
    const COLORS = ["#14b8a6", "#fbbf24", "#f87171", "#8b5cf6", "#38bdf8", "#34d399"];

    return {
      burst: function (count, container) {
        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        const target = container || document.getElementById("confetti-layer") || document.body;
        if (!target) return;
        const total = count || 70;
        for (let index = 0; index < total; index += 1) {
          const piece = document.createElement("span");
          piece.className = "confetti-piece";
          piece.style.left = Math.random() * 100 + "%";
          piece.style.background = COLORS[index % COLORS.length];
          piece.style.animationDuration = 1.5 + Math.random() * 1.6 + "s";
          piece.style.animationDelay = Math.random() * 0.5 + "s";
          piece.style.width = 5 + Math.random() * 7 + "px";
          piece.style.height = 8 + Math.random() * 9 + "px";
          piece.style.opacity = "0.9";
          target.appendChild(piece);
          window.setTimeout(function () {
            if (piece.parentNode) piece.parentNode.removeChild(piece);
          }, 3600);
        }
      },
    };
  })();

  /* ------------------------------------------------------------------ *
   * Fetch wrapper
   * ------------------------------------------------------------------ */
  async function apiFetch(url, options) {
    const config = Object.assign({}, options || {});
    const headers = new Headers(config.headers || {});
    headers.set("X-Requested-With", "XMLHttpRequest");
    headers.set("Accept", "application/json");
    const token = csrfToken();
    if (token) headers.set("X-CSRFToken", token);
    if (config.body && typeof config.body === "object" && !(config.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
      config.body = JSON.stringify(config.body);
    }
    config.headers = headers;
    config.credentials = "same-origin";

    const response = await fetch(url, config);
    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = null;
    }
    if (!response.ok || (data && data.ok === false)) {
      const message =
        (data && data.error) ||
        (response.status === 401
          ? "Please sign in to continue."
          : "Something went wrong. Please try again.");
      const failure = new Error(message);
      failure.status = response.status;
      failure.data = data;
      throw failure;
    }
    return data;
  }

  /* ------------------------------------------------------------------ *
   * Password visibility
   * ------------------------------------------------------------------ */
  function wirePasswordToggles() {
    document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
      button.addEventListener("click", function () {
        const wrap = button.closest(".input-wrap");
        const input = wrap ? wrap.querySelector('input[type="password"], input[type="text"]') : null;
        if (!input) return;
        const showing = input.type === "text";
        input.type = showing ? "password" : "text";
        button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
        button.setAttribute("aria-pressed", String(!showing));
        if (!showing) input.focus();
      });
    });
  }

  /* ------------------------------------------------------------------ *
   * Preference tiles (settings)
   * ------------------------------------------------------------------ */
  function wireChoiceTiles() {
    document.querySelectorAll(".choice-grid, .theme-choice").forEach(function (group) {
      group.addEventListener("change", function (event) {
        const input = event.target;
        if (!input || input.type !== "radio") return;
        group.querySelectorAll(".choice-tile, .theme-card").forEach(function (tile) {
          tile.classList.toggle("is-selected", tile.querySelector("input") === input);
        });
        Sound.click();
      });
    });

    document.querySelectorAll(".switch input").forEach(function (input) {
      input.addEventListener("change", function () {
        Sound.click();
      });
    });
  }

  /* ------------------------------------------------------------------ *
   * Course switcher + small niceties
   * ------------------------------------------------------------------ */
  function wireDetails() {
    document.querySelectorAll("details.course-switcher").forEach(function (details) {
      document.addEventListener("click", function (event) {
        if (details.open && !details.contains(event.target)) details.open = false;
      });
      details.addEventListener("keydown", function (event) {
        if (event.key === "Escape") details.open = false;
      });
    });
  }

  function wireFormGuards() {
    document.querySelectorAll("form").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        if (event.defaultPrevented) return;
        const buttons = form.querySelectorAll('button[type="submit"]');
        buttons.forEach(function (button) {
          window.setTimeout(function () {
            button.disabled = true;
            button.setAttribute("aria-busy", "true");
          }, 10);
        });
      });
    });
  }

  function wirePronunciation() {
    document.addEventListener('click', function (event) {
      const button = event.target.closest('[data-speak]');
      if (!button) return;
      if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) {
        showToast('Pronunciation is not available in this browser. You can still read and practise every word.', 'info');
        return;
      }
      const locale = button.dataset.locale || 'en-US';
      const voices = window.speechSynthesis.getVoices();
      const voice = voices.find(function (item) { return item.lang.toLowerCase().split('-')[0] === locale.toLowerCase().split('-')[0]; });
      if (voices.length && !voice) {
        showToast('Install a ' + locale + ' voice in your device settings to hear this language.', 'info');
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(button.dataset.speak);
      utterance.lang = locale;
      if (voice) utterance.voice = voice;
      utterance.rate = 0.8;
      utterance.onerror = function (error) {
        if (error.error !== 'canceled' && error.error !== 'interrupted') showToast('The voice could not play. Check your device language voices and try again.', 'info');
      };
      window.speechSynthesis.speak(utterance);
    });
    window.addEventListener('pagehide', function () {
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    });
  }

  /* ------------------------------------------------------------------ *
   * Boot
   * ------------------------------------------------------------------ */
  restoreTheme();
  window.DodoSound = Sound;
  window.DodoConfetti = Confetti;
  window.DodoAPI = { fetch: apiFetch, csrfToken: csrfToken };
  window.dodoToast = showToast;

  document.addEventListener("DOMContentLoaded", function () {
    wireToasts();
    wireTheme();
    wirePasswordToggles();
    wireChoiceTiles();
    wireDetails();
    wireFormGuards();
    wirePronunciation();
  });
})();
