import io
import json
import re

import pytest


def _signup(c, email):
    c.post("/accounts/register", data={"email": email, "password": "s3cret-pass"})


@pytest.fixture
def alice(client):
    _signup(client, "alice@example.com")
    return client


@pytest.fixture
def bob(client):
    other = client.application.test_client()
    _signup(other, "bob@example.com")
    return other


def _make_deck(c, title="Spanish"):
    r = c.post("/decks/new", data={"title": title, "description": ""})
    assert r.status_code == 302
    return int(r.headers["Location"].rstrip("/").split("/")[-1])


def _make_card(c, deck_id, front="hola", back="hello"):
    r = c.post(f"/decks/{deck_id}/cards/new", data={"front": front, "back": back})
    assert r.status_code == 302
    html = c.get(f"/decks/{deck_id}").get_data(as_text=True)
    return int(re.findall(rf"/decks/{deck_id}/cards/(\d+)/edit", html)[-1])


def test_decks_require_login(client):
    for url in ("/decks/", "/decks/new", "/decks/1"):
        r = client.get(url)
        assert r.status_code == 302
        assert "/accounts/login" in r.headers["Location"]


def test_create_and_list_deck(alice):
    _make_deck(alice, "Spanish")
    assert b"Spanish" in alice.get("/decks/").data


def test_deck_title_required(alice):
    r = alice.post("/decks/new", data={"title": "   ", "description": ""})
    assert r.status_code == 200


def test_edit_deck(alice):
    deck_id = _make_deck(alice)
    r = alice.post(
        f"/decks/{deck_id}/edit", data={"title": "Español", "description": "x"}
    )
    assert r.status_code == 302
    assert "Español" in alice.get(f"/decks/{deck_id}").get_data(as_text=True)


def test_delete_deck_requires_post(alice):
    deck_id = _make_deck(alice)
    assert alice.get(f"/decks/{deck_id}/delete").status_code == 405


def test_delete_deck(alice):
    deck_id = _make_deck(alice)
    _make_card(alice, deck_id)
    assert alice.post(f"/decks/{deck_id}/delete").status_code == 302
    assert alice.get(f"/decks/{deck_id}").status_code == 404


def test_card_add_edit_delete(alice):
    deck_id = _make_deck(alice)
    card_id = _make_card(alice, deck_id)
    r = alice.post(
        f"/decks/{deck_id}/cards/{card_id}/edit", data={"front": "adiós", "back": "bye"}
    )
    assert r.status_code == 302
    assert "adiós" in alice.get(f"/decks/{deck_id}").get_data(as_text=True)
    assert alice.post(f"/decks/{deck_id}/cards/{card_id}/delete").status_code == 302
    assert "adiós" not in alice.get(f"/decks/{deck_id}").get_data(as_text=True)


def test_other_user_cannot_touch_deck(alice, bob):
    deck_id = _make_deck(alice)
    card_id = _make_card(alice, deck_id)

    assert bob.get(f"/decks/{deck_id}").status_code == 404
    assert (
        bob.post(f"/decks/{deck_id}/edit", data={"title": "pwned"}).status_code == 404
    )
    assert bob.post(f"/decks/{deck_id}/delete").status_code == 404
    assert (
        bob.post(
            f"/decks/{deck_id}/cards/new", data={"front": "a", "back": "b"}
        ).status_code
        == 404
    )
    assert (
        bob.post(
            f"/decks/{deck_id}/cards/{card_id}/edit", data={"front": "a", "back": "b"}
        ).status_code
        == 404
    )
    assert bob.post(f"/decks/{deck_id}/cards/{card_id}/delete").status_code == 404

    assert alice.get(f"/decks/{deck_id}").status_code == 200  # untouched


def test_card_must_belong_to_deck(alice):
    deck_a = _make_deck(alice, "A")
    deck_b = _make_deck(alice, "B")
    card_id = _make_card(alice, deck_a)
    assert alice.get(f"/decks/{deck_b}/cards/{card_id}/edit").status_code == 404


def test_study_requires_login(client):
    assert client.get("/decks/1/study").status_code == 302


def test_study_empty_deck(alice):
    deck_id = _make_deck(alice)
    assert b"All caught up" in alice.get(f"/decks/{deck_id}/study").data


def test_study_shows_new_card_then_schedules_it(alice):
    deck_id = _make_deck(alice)
    card_id = _make_card(alice, deck_id, front="hola", back="hello")
    assert b"hola" in alice.get(f"/decks/{deck_id}/study").data

    r = alice.post(f"/decks/{deck_id}/cards/{card_id}/review", data={"grade": "good"})
    assert r.status_code == 302
    page = alice.get(f"/decks/{deck_id}/study").data
    assert b"hola" not in page and b"All caught up" in page  # due tomorrow now


def test_review_rejects_bad_grade(alice):
    deck_id = _make_deck(alice)
    card_id = _make_card(alice, deck_id)
    for grade in ("999", "", "perfect"):
        r = alice.post(
            f"/decks/{deck_id}/cards/{card_id}/review", data={"grade": grade}
        )
        assert r.status_code == 400


def test_review_requires_post(alice):
    deck_id = _make_deck(alice)
    card_id = _make_card(alice, deck_id)
    assert alice.get(f"/decks/{deck_id}/cards/{card_id}/review").status_code == 405


def test_other_user_cannot_study_or_review(alice, bob):
    deck_id = _make_deck(alice)
    card_id = _make_card(alice, deck_id)
    assert bob.get(f"/decks/{deck_id}/study").status_code == 404
    r = bob.post(f"/decks/{deck_id}/cards/{card_id}/review", data={"grade": "good"})
    assert r.status_code == 404


def test_progress_is_per_user(alice, bob):
    # Same card ids can't be shared across users yet (decks are private),
    # so just check Alice's study history doesn't create rows Bob can see.
    deck_id = _make_deck(alice)
    card_id = _make_card(alice, deck_id)
    alice.post(f"/decks/{deck_id}/cards/{card_id}/review", data={"grade": "easy"})
    assert bob.get(f"/decks/{deck_id}/study").status_code == 404


def _upload(c, deck_id, payload, name="cards.json"):
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return c.post(
        f"/decks/{deck_id}/import",
        data={"file": (io.BytesIO(raw), name)},
        content_type="multipart/form-data",
    )


def _card_count(c, deck_id):
    html = c.get(f"/decks/{deck_id}").get_data(as_text=True)
    return int(re.search(r"Cards \((\d+)\)", html).group(1))


def test_import_requires_login(client):
    assert client.get("/decks/1/import").status_code == 302


def test_import_list_format(alice):
    deck_id = _make_deck(alice)
    r = _upload(
        alice, deck_id, [{"front": "a", "back": "1"}, {"front": "b", "back": "2"}]
    )
    assert r.status_code == 302
    assert _card_count(alice, deck_id) == 2


def test_import_wrapped_format_and_appends(alice):
    deck_id = _make_deck(alice)
    _make_card(alice, deck_id)
    r = _upload(alice, deck_id, {"cards": [{"front": "x", "back": "y"}]})
    assert r.status_code == 302
    assert _card_count(alice, deck_id) == 2


@pytest.mark.parametrize(
    "payload",
    [
        b"not json at all",
        b"\xff\xfe\x00bad utf8",
        b"[]",
        b"{}",
        b'"just a string"',
        b'[{"front": "only front"}]',
        b'[{"front": "a", "back": 5}]',
        b'[{"front": "  ", "back": "b"}]',
        b'["not an object"]',
        b'[{"front": "a", "back": "b"}, {"front": "c"}]',  # good card + bad card
        b"[" * 100000,  # deep nesting
    ],
)
def test_import_rejects_bad_files(alice, payload):
    deck_id = _make_deck(alice)
    r = _upload(alice, deck_id, payload)
    assert r.status_code == 200  # form re-rendered with an error
    assert _card_count(alice, deck_id) == 0  # all-or-nothing


def test_import_rejects_too_many_cards(alice):
    deck_id = _make_deck(alice)
    cards = [{"front": f"q{i}", "back": "a"} for i in range(1001)]
    assert _upload(alice, deck_id, cards).status_code == 200
    assert _card_count(alice, deck_id) == 0


def test_import_rejects_oversized_file(alice):
    deck_id = _make_deck(alice)
    big = b"[" + b" " * (600 * 1024) + b"]"
    assert _upload(alice, deck_id, big).status_code == 200
    assert _card_count(alice, deck_id) == 0


def test_import_rejects_wrong_extension(alice):
    deck_id = _make_deck(alice)
    r = _upload(alice, deck_id, [{"front": "a", "back": "b"}], name="cards.txt")
    assert r.status_code == 200
    assert _card_count(alice, deck_id) == 0


def test_import_escapes_html(alice):
    deck_id = _make_deck(alice)
    _upload(alice, deck_id, [{"front": "<script>alert(1)</script>", "back": "b"}])
    page = alice.get(f"/decks/{deck_id}").data
    assert b"<script>alert(1)</script>" not in page


def test_other_user_cannot_import(alice, bob):
    deck_id = _make_deck(alice)
    assert bob.get(f"/decks/{deck_id}/import").status_code == 404
    assert _upload(bob, deck_id, [{"front": "a", "back": "b"}]).status_code == 404
    assert _card_count(alice, deck_id) == 0


def test_request_over_global_cap_is_rejected(alice):
    deck_id = _make_deck(alice)
    huge = b"[" + b" " * (2 * 1024 * 1024) + b"]"
    assert _upload(alice, deck_id, huge).status_code == 413


def test_csrf_is_enforced(app, client):
    app.config["WTF_CSRF_ENABLED"] = True
    r = client.post(
        "/accounts/login", data={"email": "a@b.co", "password": "whatever1"}
    )
    assert r.status_code == 400
