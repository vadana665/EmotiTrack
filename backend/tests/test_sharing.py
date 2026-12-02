"""Privacy-aware sharing: private by default, explicit confirmation, therapist sees only what was shared."""

import pytest


@pytest.fixture
def seeded(client, auth_headers):
    ids = []
    for text in ["Stressed about exams again.", "Exams make me anxious.", "Exam pressure is stressful.",
                 "A relaxing weekend with friends."]:
        ids.append(client.post("/journal", json={"content": text}, headers=auth_headers).json()["id"])
    return ids


def _share(client, headers, **overrides):
    payload = {"therapist_username": "dr_tan", "insight_types": ["emotion_trends"], "confirm": True}
    payload.update(overrides)
    return client.post("/insights/share", json=payload, headers=headers)


def test_candidates_preview_shares_nothing(client, auth_headers, therapist_headers, seeded):
    body = client.get("/insights", headers=auth_headers).json()
    assert {c["type"] for c in body["candidates"]} == {"emotion_trends", "recurring_themes", "weekly_summary"}
    assert all(c["source"] == "ai_generated" for c in body["candidates"])
    assert len(body["shareable_entries"]) == 4
    assert "content" not in body["shareable_entries"][0]  # previews list ids/titles, not raw text
    assert client.get("/shared-insights", headers=therapist_headers).json() == []


def test_confirmation_required(client, auth_headers, therapist_headers, seeded):
    r = _share(client, auth_headers, confirm=False)
    assert r.status_code == 400 and r.json()["success"] is False
    assert client.get("/shared-insights", headers=therapist_headers).json() == []


def test_target_must_be_therapist(client, auth_headers, other_headers, seeded):
    assert _share(client, auth_headers, therapist_username="bob").status_code == 404
    assert _share(client, auth_headers, therapist_username="nobody_here").status_code == 404


def test_therapist_sees_only_selected_sections(client, auth_headers, therapist_headers, seeded):
    r = _share(client, auth_headers, insight_types=["emotion_trends", "recurring_themes"])
    assert r.status_code == 201, r.text
    shared = client.get("/shared-insights", headers=therapist_headers).json()
    assert len(shared) == 1
    sections = shared[0]["content"]
    assert {s["type"] for s in sections} == {"emotion_trends", "recurring_themes"}
    assert all(s["source"] == "ai_generated" for s in sections)
    assert "Stressed about exams again." not in str(shared)  # no raw journal text


def test_selected_entry_is_user_written(client, auth_headers, therapist_headers, seeded):
    r = _share(client, auth_headers, insight_types=["journal_entry"], journal_entry_ids=[seeded[3]],
               user_note="Please look at this one.")
    assert r.status_code == 201, r.text
    content = client.get("/shared-insights", headers=therapist_headers).json()[0]["content"]
    entries = [s for s in content if s["type"] == "journal_entry"]
    assert len(entries) == 1 and entries[0]["source"] == "user_written"
    assert entries[0]["data"]["content"] == "A relaxing weekend with friends."
    assert "Stressed about exams again." not in str(content)
    assert any(s["type"] == "user_note" and s["source"] == "user_written" for s in content)


def test_journal_entry_selection_validation(client, auth_headers, other_headers, therapist_headers, seeded):
    assert _share(client, auth_headers, insight_types=["journal_entry"]).status_code == 422
    other_id = client.post("/journal", json={"content": "Bob's private entry."}, headers=other_headers).json()["id"]
    assert _share(client, auth_headers, insight_types=["journal_entry"], journal_entry_ids=[other_id]).status_code == 404


def test_other_therapist_sees_nothing(client, auth_headers, therapist_headers, other_therapist_headers, seeded):
    insight_id = _share(client, auth_headers).json()["id"]
    assert client.get("/shared-insights", headers=other_therapist_headers).json() == []
    assert client.get(f"/shared-insights/{insight_id}", headers=other_therapist_headers).status_code == 404
    assert client.get(f"/shared-insights/{insight_id}", headers=therapist_headers).status_code == 200


def test_therapist_cannot_read_journals_or_share(client, therapist_headers, seeded):
    assert client.get("/journal", headers=therapist_headers).status_code == 403
    assert client.get("/insights", headers=therapist_headers).status_code == 403
    assert _share(client, therapist_headers).status_code == 403


def test_revoke_hides_from_therapist(client, auth_headers, other_headers, therapist_headers, seeded):
    insight_id = _share(client, auth_headers).json()["id"]
    assert client.post(f"/shared-insights/{insight_id}/revoke", headers=other_headers).status_code == 404
    r = client.post(f"/shared-insights/{insight_id}/revoke", headers=auth_headers)
    assert r.status_code == 200 and r.json()["revoked"] is True
    assert client.get("/shared-insights", headers=therapist_headers).json() == []
    assert client.get(f"/shared-insights/{insight_id}", headers=therapist_headers).status_code == 404
    assert len(client.get("/shared-insights", headers=auth_headers).json()) == 1  # owner still sees it
