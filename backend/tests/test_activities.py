from datetime import UTC, datetime, timedelta


def test_activity_crud(client, rep_headers, rep_user, make_customer):
    customer = make_customer()
    due = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    r = client.post(
        "/api/activities",
        json={"title": "Demo call", "type": "call", "customer_id": customer["id"], "due_date": due, "priority": "high"},
        headers=rep_headers,
    )
    assert r.status_code == 201, r.text
    act = r.json()
    assert act["owner_id"] == rep_user.id  # defaults to the current user
    assert act["status"] == "pending"
    assert act["is_overdue"] is False

    r = client.put(f"/api/activities/{act['id']}", json={"status": "completed"}, headers=rep_headers)
    assert r.status_code == 200
    assert r.json()["completed_at"] is not None

    r = client.put(f"/api/activities/{act['id']}", json={"status": "pending"}, headers=rep_headers)
    assert r.json()["completed_at"] is None

    r = client.get("/api/activities", params={"customer_id": customer["id"], "type": "call"}, headers=rep_headers)
    assert len(r.json()) == 1

    assert client.delete(f"/api/activities/{act['id']}", headers=rep_headers).status_code == 204
    assert client.get(f"/api/activities/{act['id']}", headers=rep_headers).status_code == 404


def test_overdue_filter(client, rep_headers):
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    client.post("/api/activities", json={"title": "Late", "due_date": past}, headers=rep_headers)
    client.post("/api/activities", json={"title": "Soon", "due_date": future}, headers=rep_headers)
    client.post("/api/activities", json={"title": "Done", "due_date": past, "status": "completed"}, headers=rep_headers)
    r = client.get("/api/activities", params={"overdue": True}, headers=rep_headers)
    assert [a["title"] for a in r.json()] == ["Late"]
    assert r.json()[0]["is_overdue"] is True


def test_activity_validation(client, rep_headers):
    assert client.post("/api/activities", json={"title": "X", "type": "fax"}, headers=rep_headers).status_code == 422
    assert client.post("/api/activities", json={"title": "X", "priority": "urgent"}, headers=rep_headers).status_code == 422
    assert client.post("/api/activities", json={"title": "", "type": "call"}, headers=rep_headers).status_code == 422
    assert client.post("/api/activities", json={"title": "X", "customer_id": 404}, headers=rep_headers).status_code == 422
