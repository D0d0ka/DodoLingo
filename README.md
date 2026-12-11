# Dodolingo 🦤 — DodoStack service

Short language lessons, a personal word garden and a friendly dodo. The repository
root is a standalone DodoStack service package. Its source stays in this folder;
conversion does not install it into, or change data in, another workspace.

# Every other part of this README is AI generated. Here is the important part:

You can install this to your DodoStack from it's service store.

DodoStack: https://github.com/D0d0ka/DodoStack

## Runtime

DodoStack discovers `service.json` and loads `service:app`. The host supplies
`dodo.web`, shared authentication, account menus, CSRF, routing and the listener.
There is no separate Dodolingo login, password store, demo login or web server.
A local learning profile is created for each authenticated shared account using
DodoStack's explicit shared-ID mapping. No profile transfer/import is provided.

Install `requirements.txt` in the host environment when installing the service.
DodoStack Service Store supports root-manifest HTTPS Git repositories; this
checkout is ready for that format. It can be installed under a different Python
package directory. No central service list changes are needed.

A running installation starts with the normal DodoStack command from its root:

```sh
.venv/bin/python server.py
```

Open its Dodolingo workspace card, or configured `dodolingo` service hostname.
The first authenticated request creates the service database, applies schema
revisions and seeds content. Imports alone do not open/create the database.

## Storage and maintenance

The default database is `instance/dodolingo.db` relative to this service.
Optional `DODOLINGO_DATABASE_URL=sqlite:///dodolingo.db` resolves inside `instance/`.
Use an absolute SQLite URL for an external database. The service-specific variable
avoids collisions with other services' database settings in the shared process.
Copy `.env.example` to `.env` only when an override is needed.

`service.json` declares the SQLite database and `.env` for DodoStack backup and
restore. Use the host's offline backup/restore commands with all services stopped.
`cleanup.py` supports the host cleanup protocol: default dry-run is read-only;
`--apply` compacts SQLite without expiring learning records. Stop all services first.

Optional offline initialization from this source checkout, using an environment
with DodoStack dependencies and this service's requirements installed:

```sh
PYTHONPATH=/path/to/DodoStack .venv/bin/python run.py init-db
PYTHONPATH=/path/to/DodoStack .venv/bin/python cleanup.py --dry-run
```

No local secrets or saved records belong in the repository. Shared identity,
passwords, TLS and listener configuration remain DodoStack responsibilities.

## Learning features

- 14 directions from English and Estonian across eight languages.
- Five units, 15 lessons, 60 vocabulary concepts and 90 exercises per course.
- Six exercise types, lesson XP, coins, hearts, streaks and achievements.
- Field guides with vocabulary, example sentences and available device voices.
- A searchable word notebook and heart-free scheduled recall: 1/3/7/14/30 days
  after consecutive correct reviews; ten minutes after a miss or skip.
- Leaderboards, profile settings, cosmetics and light/dark responsive layouts.

Reviews award no XP, coins or daily streak credit. Speech availability depends on
installed browser/device voices. The courses are introductory practice material.

## Isolated verification

Install host dependencies plus `requirements-dev.txt` into `.venv`. Tests locate
the sibling `DodoStack` checkout, or use `DODO_STACK_ROOT=/path/to/DodoStack`.

```sh
.venv/bin/python -m pytest -q
```

Unit checks use temporary shared accounts and an in-memory service database.
The HTTP check installs source copies under a renamed package in a temporary
workspace and exercises real shared login tickets/callbacks, lesson completion,
CSRF, account isolation and assets. It requires permission to bind a loopback port.
No test opens personal databases or installs into the real DodoStack checkout.
