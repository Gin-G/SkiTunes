# AGENTS.md

SkiTunes: a searchable catalog of songs used in ski/snowboard films, with one-click export of any result set to a Spotify playlist. Live at `skitunes.nickknows.net`.

Project status, goals and the open to-do list live in [IDEA.md](IDEA.md). The IdeaBRD tracker app reads and writes that file, so keep its YAML frontmatter (`status`, `progress`) and the `## Todos` checkbox list format intact when you edit it, and tick or add to-dos there when your change completes or creates one.

## Stack

- Python 3.12, Flask, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-Login, Flask-Mail, Flask-WTF
- Google OAuth (oauthlib) + local email/password; Spotify OAuth + Web API
- Jinja2 templates + vanilla JS
- SQLite in dev, PostgreSQL via CloudNativePG in prod
- Image `ncging/skitunes-app` on Docker Hub; Helm chart with Argo Rollouts blue/green; secrets via External Secrets from OpenBao

## Layout

```
skitunes/                     Flask project root (the Docker build context copies only this)
  wsgi.py                     entrypoint; app.run on 0.0.0.0:8000
  requirements.txt            unpinned deps
  migrations/                 Flask-Migrate / Alembic
  skitunes/__init__.py        app, db, migrate, login_manager; imports every views module
  skitunes/config.py          config from env
  skitunes/variables/         OAuth client IDs/secrets (from env) and redirect URIs
  skitunes/main/              browse, filter/search, playlist create, admin CRUD, /health
  skitunes/auth/              Google, local and Spotify auth
  skitunes/spotify/           Movie + song models, Spotify API helpers
  skitunes/account/           User model
  skitunes/crowd/             PendingEntry/EntryVote suggestion queue
  skitunes/imports/           CSV bulk import + JSON importer
  skitunes/metrics/           duplicate /health (shadowed by main)
  skitunes/logs/              report views, not registered
  test.py                     one-off data-munging script, NOT a test
  *.csv, *.json               committed data dumps
helm-chart/                   Rollout, Deployment, CNPG Cluster, ExternalSecrets, services, ingresses
config/                       legacy VM deploy (nginx + certbot + gunicorn); superseded by Helm
TODO                          legacy feature checklist; use IDEA.md instead
```

## Setup

```
cd skitunes
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

Env vars read by the app: `FLASK_SECRET`, `DATABASE_URL` (defaults to `sqlite:///skitunes.db`), `MAIL_PASSWORD`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `FLASK_DEBUG` (defaults to `1`). No `.env` example exists; never commit values.

## Build

```
docker build -t skitunes-app .
```

The Dockerfile (python:3.12-slim) copies `skitunes/` to `/app` and runs gunicorn on 8000 (2 workers x 4 threads).

## Test

`python -m pytest tests` from the repo root (needs `pytest` plus the app's requirements) covers sign-in and admin access. CI does not run it yet: `build_and_deploy.yaml` only installs requirements and checks that `from skitunes import app` imports and `email_validator` is present. Reproduce locally with:

```
cd skitunes && python -c "from skitunes import app"
```

## Run locally

From the README (run inside `skitunes/`):

```
export FLASK_APP=wsgi.py
export FLASK_DEBUG=1
flask db upgrade
flask run
```

`flask run` serves on 5000, which matches the dev OAuth redirect URIs (`127.0.0.1:5000/login/callback`, `/spotify/callback`) in `variables/variables.py`. `python wsgi.py` serves on 8000 instead.

## Deploy

- `.github/workflows/build_and_deploy.yaml` runs on any push touching `skitunes/**` or `Dockerfile`: import check, then build/push `<DOCKERHUB_USERNAME>/skitunes-app:{latest,YYYY-MM-DD.HH.MM}` with GHA cache, then `sed`s the new tag into `helm-chart/values.yaml` and pushes that commit back.
- ArgoCD picks up the values change and Argo Rollouts deploys blue/green (`activeHost` / `previewHost` in `values.yaml`; auto-promotion after 30s). The Argo Application that points at this chart is not defined in this repo.
- Secrets: `ExternalSecret` `skitunes-esos` pulls from OpenBao paths `skitunes`, `spotify`, `google` via ClusterSecretStore `openbao-k8s-backend`. CNPG writes `DATABASE_URL` into the `skitunes-pgdb-app` secret.
- Schema migrations are **not** applied on deploy. Run `flask db upgrade` against the cluster DB manually.

## Conventions

- Add models so Flask-Migrate sees them (see the explicit `crowd.models` import in `skitunes/__init__.py`) and generate a migration under `skitunes/migrations/versions/`.
- Guard admin pages with `@admin_required` from `auth/admin.py`; hiding the link in a template is not enough.
- New blueprint/views modules must be imported at the bottom of `skitunes/__init__.py` to register.
- Config comes from env vars; do not hardcode credentials.

## Gotchas

- `build_and_deploy.yaml` runs on pushes to `main` only: it always checks out main and commits the new image tag back to it.
- CI commits back to `main` on every build; pull before pushing.
- Every browse/search/filter page goes through `skitunes/main/search.py` (`search_query()`): case-insensitive, combinable filters, paginated. The old `/skitunes/filter*` URLs redirect to `/skitunes/search`.
- Movies are shared by their songs (unique on name, year, company). Create them with `Movie.get_or_create()`, never `Movie(...)`.
- To load the legacy VM SQLite DB into a fresh database: `flask db upgrade`, then `python3 load_legacy_data.py --sqlite <db> --csv SkiMovieSongs.csv` (merges movies, repairs comma-shifted rows, fixes mojibake).
- `rollout.yaml` reads `.Values.replicaCount` (unset) rather than `.Values.webapp.replicaCount`. `webapp-deployment.yaml` also renders a plain Deployment with the same labels as the Rollout.
- `helm-chart/templates/esos copy.yaml` is a stray duplicate ExternalSecret.
- `FLASK_DEBUG` defaults to `1`, which also sets `OAUTHLIB_INSECURE_TRANSPORT=1`; prod must set `FLASK_DEBUG=0`.
- Password-reset links are signed, not stored: `User.generate_reset_token()` needs no columns. They last an hour, and changing the password or `FLASK_SECRET` voids them.

## Other docs

- [README.md](README.md): stack, layout, data model, deploy summary
- [IDEA.md](IDEA.md): status and to-dos
- `skitunes/migrations/README`: Alembic stub
- `config/README`: legacy VM setup (historical)
