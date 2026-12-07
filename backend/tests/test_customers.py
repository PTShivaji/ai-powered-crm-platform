def test_customer_crud(client, admin_headers, make_customer):
    created = make_customer(name="Jane Doe", email="jane@example.com")
    cid = created["id"]
    assert created["status"] == "active"

    r = client.get(f"/api/customers/{cid}", headers=admin_headers)
    assert r.status_code == 200
    detail = r.json()
    assert detail["name"] == "Jane Doe"
    assert detail["opportunity_count"] == 0

    r = client.put(f"/api/customers/{cid}", json={"status": "inactive", "location": "Austin, TX"}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["status"] == "inactive"
    assert r.json()["location"] == "Austin, TX"
    assert r.json()["name"] == "Jane Doe"  # untouched fields are preserved

    assert client.delete(f"/api/customers/{cid}", headers=admin_headers).status_code == 204
    assert client.get(f"/api/customers/{cid}", headers=admin_headers).status_code == 404


def test_customer_search_and_filter(client, admin_headers, make_customer):
    make_customer(name="Alice Smith", company="Northwind", industry="Retail")
    make_customer(name="Bob Jones", company="Contoso", industry="Technology", status="prospect")

    r = client.get("/api/customers", params={"search": "north"}, headers=admin_headers)
    assert [c["name"] for c in r.json()] == ["Alice Smith"]
    assert r.headers["X-Total-Count"] == "1"

    r = client.get("/api/customers", params={"status": "prospect"}, headers=admin_headers)
    assert [c["name"] for c in r.json()] == ["Bob Jones"]

    r = client.get("/api/customers", params={"industry": "Retail"}, headers=admin_headers)
    assert len(r.json()) == 1

    # LIKE wildcards in user input are treated literally
    r = client.get("/api/customers", params={"search": "%"}, headers=admin_headers)
    assert r.json() == []


def test_customer_duplicate_email_conflict(client, admin_headers, make_customer):
    make_customer(email="dup@example.com")
    r = client.post("/api/customers", json={"name": "Other", "email": "DUP@example.com"}, headers=admin_headers)
    assert r.status_code == 409


def test_customer_invalid_input(client, admin_headers):
    bad = [
        {"name": "", "email": "a@example.com"},
        {"name": "X", "email": "not-an-email"},
        {"name": "X", "email": "x@example.com", "status": "vip"},
        {"name": "X", "email": "x@example.com", "phone": "call me maybe"},
    ]
    for payload in bad:
        assert client.post("/api/customers", json=payload, headers=admin_headers).status_code == 422, payload


def test_customer_cannot_null_required_field(client, admin_headers, make_customer):
    c = make_customer()
    r = client.put(f"/api/customers/{c['id']}", json={"name": None}, headers=admin_headers)
    assert r.status_code == 422


def test_customer_not_found(client, admin_headers):
    assert client.get("/api/customers/999", headers=admin_headers).status_code == 404
    assert client.put("/api/customers/999", json={"name": "x"}, headers=admin_headers).status_code == 404
    assert client.delete("/api/customers/999", headers=admin_headers).status_code == 404


def test_customer_unknown_owner_rejected(client, admin_headers):
    r = client.post("/api/customers", json={"name": "X", "email": "x@example.com", "owner_id": 9999}, headers=admin_headers)
    assert r.status_code == 422
