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
