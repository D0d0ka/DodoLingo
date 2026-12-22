# Dodolingo development guide

Dodolingo is an independently distributed DodoStack service. Keep source in this
checkout unless the user explicitly requests installation or relocation.

## Git workflow

- Whenever the user asks for Dodolingo work, commit the completed changes and
  push them to the configured remote before handing the task back. This is
  standing user authorization; no additional confirmation is needed.
- Run checks appropriate to the change before committing. Keep unrelated user
  edits out of commits, never commit secrets/runtime data, and never force-push.
  If a commit or push fails, report the blocker explicitly.

## Architecture and host contract

- Read the target host's `AGENTS.md` and service-development guide. The sibling
  DodoStack checkout supplies current `dodo.web`, `dodo.orm`, authentication,
  manifests, cleanup and backup APIs. Do not copy the host runtime here.
- Root `service.json` exposes `service:app`. Use relative package imports so a
  renamed `services/<package>` installation works. `app/config.py` resolves paths
  against the service root; `config.py` is only a local maintenance compatibility import.
- Use DodoStack `WebApplication`, blueprints, `WebForm`, request/current_user and
  scoped SQLAlchemy `Database`; no Flask runtime or standalone authentication.
- Keep frontend Jinja2, CSS and vanilla JavaScript. No bundler or frontend framework.
  Shared presentation belongs in `app/static/css/style.css`; support dark/light,
  reduced motion, keyboard navigation and narrow screens. Keep the original mascot.
- Templates importing `_macros.html` need `with context`: DodoStack supplies
  `url_for` and `csrf_token` as render context rather than Flask Jinja globals.
- `app/services/` owns scoring, progression and review scheduling; routes validate
  input and call services. Keep ownership predicates explicit in every data query.

## Shared identity and security

- All private views use `require_login`. The host validates shared sessions,
  account approval, terms and revocation. Never accept browser-supplied account IDs.
- `app/identity.py` uses `dodo.orm.Profiles` to map a shared account ID to its local
  learning profile. Data tables use that local ID only after trusted mapping.
  Do not attach pre-existing profiles based on username/email. There is no import,
  linking or account-transfer command; the user explicitly requested a fresh start.
- New profile rows have an empty, unused legacy password column and an internal
  account-ID placeholder email. Never copy shared names, birth dates, email or
  credentials into learning profiles. Shared usernames are suitable display defaults.
- Leave login/signup/password handling to DodoStack. Shared account menu uses
  `/_auth/logout` and its own service-session-bound `csrf` token. Service mutations
  run `verify_form_token`; native forms send `csrf_token`, JSON sends `X-CSRFToken`.
- Link workspace navigation through active `workspace_url`, and load same-origin
  `/static/account-menu.css`. Use a referrer policy such as `strict-origin`.
- XP, correctness, currency, hearts, streaks, prices and unlocks are authoritative
  server values. Check resource ownership and reject answer/reward replay.
- Keep `.env`, databases, secrets and caches out of source. Escape all user text;
  use JS `textContent`/existing escaping helpers. Never expose raw exceptions.
- Leaderboards/public profiles exclude unlinked rows and respect profile privacy.
  Do not use the legacy local `is_admin` field for service authorization.

## Storage, initialization and distribution

- `DODOLINGO_DATABASE_URL` is the only service database override. Global
  `DATABASE_URL` can belong to another service and must not affect Dodolingo.
  Relative SQLite URLs resolve inside the service's `instance/` directory.
- Initialization is lazy on first authenticated use, guarded by a lock. Importing
  the entrypoint must not open/create a database. Apply Alembic revisions using
  `app.database.upgrade_schema`, then the idempotent seed. Fail on schema errors.
- Append schema revisions; do not silently fall back to `create_all()` after a
  failed migration. `create_all()` is reserved for isolated test fixtures.
- Preserve manifest backup destinations/kinds/env mappings across releases.
  Root `cleanup.py` must not import apps or initialize databases, delete records,
  or follow linked storage. Dry-run is read-only; compaction requires offline use.
- Runtime extras go in `requirements.txt`; test dependencies in requirements-dev.
  DodoStack already supplies SQLAlchemy, Werkzeug, Jinja2, WTForms and dotenv.
- `run.py init-db` is optional offline initialization, not a server. It requires
  the host on PYTHONPATH. Normal operation uses the host's `server.py` listener.

## Learning invariants

- Each lesson has exactly six exercises: choice, translation, listening, fill-in,
  word order and matching. Public exercise payloads omit answers and explanations
  until submission (listening text is necessarily available for device speech).
- Lesson rewards are 20 base XP + 10 perfect bonus; 5 coins + 5 perfect bonus.
  Repeat lessons pay reduced rewards. Unit rewards are one-time.
- Hearts cap at five and regenerate one per 20 minutes. Wrong lesson answers cost
  hearts; zero hearts blocks lessons, but never blocks word-garden review.
- Streaks use UTC dates and applicable freezes. Shop mutations must validate
  inventory and balances inside the transaction. Preserve account isolation.
- `/practice` contains only the signed-in profile's learned vocabulary.
  Queue at most ten due prompts with no target answers or romanization. Correct
  reviews schedule 1/3/7/14/30 days, misses/skips return in ten minutes. Reviews
  award no rewards or streak credit. Preserve compare-and-set replay protection.
- Seed content contains 14 directions, five units and 15 lessons per course.
  Concepts/sentences use positional slices: append rather than reorder. Avoid
  identical labels within matching exercises. Seed existing content idempotently.
- Field guides are published study material, not enrollment/unlock mutations.
  Pronunciation uses shared `data-speak`/`data-locale` handling with graceful
  browser/voice fallbacks. Keep frontend CSRF requests through `DodoAPI.fetch`.

## Verification

- Use `.venv`. Run `.venv/bin/python -m pytest -q`. Tests locate the sibling host
  or `DODO_STACK_ROOT`. Never open personal databases or seed accounts there.
- Unit fixtures use real temporary shared accounts with a WSGI service client;
  host integration copies source into a temporary workspace under a renamed
  package and runs real loopback HTTP. It needs loopback binding permission.
- Cover signed-out access, revocation, mapping, CSRF, ownership, rewards, review
  replay, settings, content and schema initialization. Verify account-menu assets
  and workspace links through normal host routes when changing integration.
- Update this guide and README when project interfaces change. Preserve unrelated
  host checkout edits. Follow the standing commit/push authorization above;
  installation, relocation and other publishing still require a user request.

- Lesson mode locks document scrolling: bound `.lesson-main` and `.lesson-shell`
  to viewport height, let `.lesson-body` scroll with `min-height: 0`, and bound
  feedback separately so Check/Continue remain visible on short/mobile screens.
