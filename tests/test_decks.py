def test_decks_index(client):
    assert client.get("/decks/").status_code == 200
