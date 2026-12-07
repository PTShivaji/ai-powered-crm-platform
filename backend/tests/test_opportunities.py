def _create_opp(client, headers, customer_id, **overrides):
    payload = {"title": "Big deal", "customer_id": customer_id, "value": "10000", "stage": "new"} | overrides
    r = client.post("/api/opportunities", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_opportunity_crud_and_stage_updates(client, admin_headers, make_customer):
    customer = make_customer()
    opp = _create_opp(client, admin_headers, customer["id"], expected_close_date="2027-01-31")
    assert opp["customer"]["id"] == customer["id"]
    assert opp["closed_at"] is None

    r = client.put(f"/api/opportunities/{opp['id']}", json={"stage": "proposal", "value": "15000"}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["stage"] == "proposal"
    assert r.json()["value"] == "15000.00"
    assert r.json()["closed_at"] is None

    r = client.put(f"/api/opportunities/{opp['id']}", json={"stage": "won"}, headers=admin_headers)
    assert r.json()["closed_at"] is not None

    # Re-opening a deal clears closed_at
    r = client.put(f"/api/opportunities/{opp['id']}", json={"stage": "negotiation"}, headers=admin_headers)
    assert r.json()["closed_at"] is None

    r = client.get("/api/opportunities", params={"stage": "negotiation"}, headers=admin_headers)
    assert [o["id"] for o in r.json()] == [opp["id"]]

    assert client.delete(f"/api/opportunities/{opp['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/api/opportunities/{opp['id']}", headers=admin_headers).status_code == 404


def test_opportunity_validation(client, admin_headers, make_customer):
    customer = make_customer()
    base = {"title": "Deal", "customer_id": customer["id"]}
    assert client.post("/api/opportunities", json=base | {"stage": "closed"}, headers=admin_headers).status_code == 422
    assert client.post("/api/opportunities", json=base | {"value": "-1"}, headers=admin_headers).status_code == 422
    assert client.post("/api/opportunities", json=base | {"customer_id": 999}, headers=admin_headers).status_code == 422
    assert client.post("/api/opportunities", json={"customer_id": customer["id"]}, headers=admin_headers).status_code == 422


def test_pipeline_summary(client, admin_headers, make_customer):
    customer = make_customer()
    _create_opp(client, admin_headers, customer["id"], stage="proposal", value="1000")
    _create_opp(client, admin_headers, customer["id"], stage="negotiation", value="2000")
    _create_opp(client, admin_headers, customer["id"], stage="won", value="5000")
    r = client.get("/api/opportunities/summary", headers=admin_headers)
    assert r.status_code == 200
    s = r.json()
    assert s["open_count"] == 2
    assert s["open_value"] == "3000.00"
    assert s["weighted_forecast"] == "2000.00"  # 1000*0.5 + 2000*0.75
    assert s["won_value"] == "5000.00"


def test_deleting_customer_cascades_to_opportunities(client, admin_headers, make_customer):
    customer = make_customer()
    opp = _create_opp(client, admin_headers, customer["id"])
    assert client.delete(f"/api/customers/{customer['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/api/opportunities/{opp['id']}", headers=admin_headers).status_code == 404
