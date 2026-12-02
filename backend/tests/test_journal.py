"""Journal CRUD and ownership rules."""


def test_create_and_get_entry(client, auth_headers):
    r = client.post("/journal", json={"content": "I have been feeling stressed about upcoming exams."}, headers=auth_headers)
    assert r.status_code == 201
    entry = r.json()
    assert entry["analysis"]["primary_emotion"] == "Fear"
    assert entry["analysis"]["is_demo"] is True
    got = client.get(f"/journal/{entry['id']}", headers=auth_headers)
    assert got.status_code == 200 and got.json()["content"].startswith("I have been")


def test_create_without_analysis(client, auth_headers):
    r = client.post("/journal", json={"content": "A quiet day.", "analyze": False}, headers=auth_headers)
    assert r.status_code == 201 and r.json()["analysis"] is None


def test_list_entries(client, auth_headers):
    for text in ["First entry here.", "Second entry here.", "Third entry here."]:
        client.post("/journal", json={"content": text}, headers=auth_headers)
    body = client.get("/journal?limit=2", headers=auth_headers).json()
    assert body["total"] == 3 and len(body["items"]) == 2


def test_empty_entry_rejected(client, auth_headers):
    assert client.post("/journal", json={"content": "   "}, headers=auth_headers).status_code == 422
    assert client.post("/journal", json={}, headers=auth_headers).status_code == 422


def test_validation_error_does_not_echo_content(client, auth_headers):
    r = client.post("/journal", json={"content": "x" * 20001}, headers=auth_headers)
    assert r.status_code == 422
    assert "xxxxxxxxxx" not in r.text


def test_requires_authentication(client):
    assert client.get("/journal").status_code == 401
    assert client.post("/journal", json={"content": "hello there"}).status_code == 401


def test_other_user_cannot_access(client, auth_headers, other_headers):
    entry_id = client.post("/journal", json={"content": "Private thoughts."}, headers=auth_headers).json()["id"]
    assert client.get(f"/journal/{entry_id}", headers=other_headers).status_code == 404
    assert client.delete(f"/journal/{entry_id}", headers=other_headers).status_code == 404
    assert client.get("/journal", headers=other_headers).json()["total"] == 0


def test_therapist_cannot_use_journal(client, therapist_headers):
    assert client.get("/journal", headers=therapist_headers).status_code == 403


def test_delete_entry(client, auth_headers):
    entry_id = client.post("/journal", json={"content": "To be deleted."}, headers=auth_headers).json()["id"]
    assert client.delete(f"/journal/{entry_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/journal/{entry_id}", headers=auth_headers).status_code == 404
