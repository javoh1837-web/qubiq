# qubiq

A flashcard app built with Flask. Create decks, study them with spaced
repetition, and import cards from JSON. Quizzes are on the roadmap.

Scaffolded with [flaskforge](https://pypi.org/project/flaskforge-cli/) (`web` preset).

## Features

- **Accounts**: register, log in, log out (Flask-Login), CSRF protection (Flask-WTF)
- **Decks and cards**: create, edit and delete, private to their owner
- **Spaced-repetition study mode**: simplified SM-2 with Again / Hard / Good / Easy grading, tracked per user and per card
- **JSON import**: upload up to 1000 cards at once, validated all-or-nothing
- **UI**: responsive layout, automatic light and dark theme, no JavaScript framework
- **Tested**: pytest suite covering auth, ownership checks, study flow and import

## Tech stack

| Area       | Choice                                    |
| ---------- | ---------------------------------------- |
| Backend    | Flask 3, Flask-SQLAlchemy, Flask-Migrate |
| Auth       | Flask-Login, Flask-WTF (CSRF)            |
| Database   | SQLite by default, any SQLAlchemy URL in production |
| Frontend   | Jinja2 templates, plain CSS              |
| Tests      | pytest                                    |

## Getting started

```bash
git clone https://github.com/javoh1837-web/qubiq.git
cd qubiq

python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env        # then set SECRET_KEY to a long random value
python manage.py migrate
python manage.py runserver  # http://127.0.0.1:8000
```

Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

`.env` is ignored by git. Never commit it.

## Usage

1. Register an account at `/accounts/register`.
2. Open **Decks** and create a deck.
3. Add cards one by one, or use **Import JSON** on the deck page.
4. Click **Study**. Reveal the answer, then grade yourself. Cards you know
   come back less often; cards you miss come back sooner.

### How scheduling works

Each user has their own progress row per card (`ease`, `interval_days`,
`reps`, `due_at`). Grades map to quality scores (Again = 1, Hard = 3,
Good = 4, Easy = 5) and a simplified SM-2 algorithm sets the next review date.
Cards never studied before are shown first, then cards that are due.

### JSON import format

Either a bare list:

```json
[
  {"front": "hola", "back": "hello"},
  {"front": "adiós", "back": "goodbye"}
]
```

or a wrapped object:

```json
{"cards": [{"front": "hola", "back": "hello"}]}
```

Rules: valid UTF-8 JSON, up to 1000 cards, up to 2000 characters per side,
`front` and `back` must be non-empty text. If any card is invalid, nothing is
imported and the error names the offending card number. Use `\n` inside a
string for line breaks.

## Project layout

```text
config/settings.py   Base / Development / Testing / Production settings
core/__init__.py     create_app(), the application factory
core/extensions.py   extension instances (db, login_manager, csrf, ...)
core/mixins.py       shared model mixins (timestamps)
apps/main/           landing page and /health
apps/accounts/       User model, register / login / logout / profile
apps/decks/          Deck, Card, CardProgress; CRUD, study, import
templates/           shared templates (base.html)
static/css/          stylesheet
migrations/          database migrations
tests/               pytest suite
```

Do not remove the `# forge:...` marker comments in `config/settings.py` and
`core/extensions.py`; flaskforge uses them to insert code.

## Commands

```bash
python manage.py runserver                 # dev server
python manage.py test                      # run the tests (APP_ENV=testing)
python manage.py test decks -x             # only tests/test_decks.py, stop at first failure
python manage.py makemigrations -m "msg"   # create a migration
python manage.py migrate                   # apply migrations
python manage.py routes                    # list URL rules
python manage.py shell
python manage.py createsuperuser           # create an admin user
python manage.py startapp quizzes          # new app in apps/quizzes
```

## Security notes

- Passwords are hashed (Werkzeug); the session is signed with `SECRET_KEY`.
- CSRF tokens are required on every state-changing POST (login, logout,
  delete, import, review, ...).
- Every deck and card route filters by the current user. Another user's IDs
  return 404, so existence is not leaked.
- Post-login redirects (`?next=`) only follow same-site relative paths;
  control characters, backslashes and absolute URLs are rejected.
- Uploads are capped at 1 MB per request (`MAX_CONTENT_LENGTH`) and 512 KB
  for the JSON file itself; content is parsed, never evaluated, and rendered
  with Jinja autoescaping.
- In production, `SECRET_KEY` is required (the app refuses to start with the
  development key) and session cookies are `Secure`, `HttpOnly` and `SameSite=Lax`.

Known gaps (see Roadmap): no login rate limiting yet, and email validation
is a basic `@` check.

## Testing

```bash
python manage.py test
```

The suite uses an in-memory SQLite database and disables CSRF by default;
one test turns it back on to verify token-less POSTs are rejected.

## Deployment

```bash
APP_ENV=production SECRET_KEY=... DATABASE_URL=... gunicorn wsgi:app
```

or with Docker:

```bash
docker build -t qubiq .
docker run -e SECRET_KEY=... -e DATABASE_URL=... -p 8000:8000 qubiq
```

Use a persistent database via `DATABASE_URL`. The default SQLite file lives
inside the container and is lost when it is rebuilt. Run `python manage.py migrate`
against the production database before the first start, and serve the app
over HTTPS (secure cookies are not sent over plain HTTP).

## Roadmap

- [ ] Export decks to JSON (round-trips with import)
- [ ] Quizzes: multiple choice generated from a deck, graded server-side
- [ ] Public decks that other users can study
- [ ] Login rate limiting; stricter email validation
- [ ] Keyboard shortcuts on the study screen
- [ ] GitHub Actions workflow running the test suite

## License

Add a license of your choice (for example MIT) before sharing the code publicly.
