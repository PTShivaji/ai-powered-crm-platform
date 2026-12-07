LEAD = {
    "name": "Lena Park",
    "company": "Globex",
    "email": "lena@globex.example",
    "phone": "+1 555 0199",
    "source": "referral",
    "estimated_value": "25000.00",
}


def _create_lead(client, headers, **overrides):
    r = client.post("/api/leads", json=LEAD | overrides, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_lead_crud_and_assignment(client, admin_headers, rep_user):
    lead = _create_lead(client, admin_headers)
    assert lead["status"] == "new"

    r = client.put(
        f"/api/leads/{lead['id']}", json={"status": "contacted", "assigned_to_id": rep_user.id}, headers=admin_headers
    )
    assert r.status_code == 200
    assert r.json()["status"] == "contacted"
    assert r.json()["assigned_to"]["id"] == rep_user.id

    r = client.get("/api/leads", params={"status": "contacted"}, headers=admin_headers)
    assert len(r.json()) == 1
    r = client.get("/api/leads", params={"search": "globex"}, headers=admin_headers)
    assert len(r.json()) == 1
    r = client.get("/api/leads", params={"assigned_to_id": rep_user.id}, headers=admin_headers)
    assert len(r.json()) == 1

    assert client.delete(f"/api/leads/{lead['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/api/leads/{lead['id']}", headers=admin_headers).status_code == 404


def test_lead_invalid_input(client, admin_headers):
    assert client.post("/api/leads", json=LEAD | {"status": "hot"}, headers=admin_headers).status_code == 422
    assert client.post("/api/leads", json=LEAD | {"estimated_value": "-5"}, headers=admin_headers).status_code == 422
    assert client.post("/api/leads", json=LEAD | {"source": "tv"}, headers=admin_headers).status_code == 422


def test_lead_status_cannot_be_set_to_converted_directly(client, admin_headers):
    lead = _create_lead(client, admin_headers)
    r = client.put(f"/api/leads/{lead['id']}", json={"status": "converted"}, headers=admin_headers)
    assert r.status_code == 422


def test_lead_conversion_creates_customer_and_opportunity(client, admin_headers, rep_user):
    lead = _create_lead(client, admin_headers, status="qualified", assigned_to_id=rep_user.id)
    r = client.post(
        f"/api/leads/{lead['id']}/convert",
        json={"create_opportunity": True, "opportunity_title": "Globex rollout", "industry": "Energy"},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["customer_created"] is True
    assert body["lead"]["status"] == "converted"
    assert body["lead"]["converted_customer_id"] == body["customer"]["id"]
    assert body["customer"]["email"] == LEAD["email"]
    assert body["customer"]["industry"] == "Energy"
    assert body["customer"]["owner_id"] == rep_user.id
    assert body["opportunity"]["title"] == "Globex rollout"
    assert body["opportunity"]["stage"] == "qualified"
    assert body["opportunity"]["value"] == "25000.00"

    # Converting twice is a conflict
    assert client.post(f"/api/leads/{lead['id']}/convert", headers=admin_headers).status_code == 409


def test_lead_conversion_reuses_existing_customer(client, admin_headers, make_customer):
    existing = make_customer(email=LEAD["email"])
    lead = _create_lead(client, admin_headers)
    r = client.post(f"/api/leads/{lead['id']}/convert", json={"create_opportunity": False}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["customer_created"] is False
    assert r.json()["customer"]["id"] == existing["id"]
    assert r.json()["opportunity"] is None


def test_unqualified_lead_cannot_be_converted(client, admin_headers):
    lead = _create_lead(client, admin_headers, status="unqualified")
    assert client.post(f"/api/leads/{lead['id']}/convert", headers=admin_headers).status_code == 409
