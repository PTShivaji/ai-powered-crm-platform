from datetime import UTC, datetime, timedelta


def test_dashboard_empty_database(client, admin_headers):
    r = client.get("/api/dashboard/summary", headers=admin_headers)
    assert r.status_code == 200
    s = r.json()
    assert s["total_customers"] == 0
    assert s["conversion_rate"] == 0.0
    assert s["win_rate"] == 0.0
    assert s["recent_activities"] == []


def test_dashboard_calculations(client, admin_headers, make_customer):
    c1 = make_customer(status="active")
    make_customer(status="prospect")

    leads = []
    for i, status in enumerate(["new", "contacted", "qualified", "unqualified"]):
        r = client.post(
            "/api/leads",
            json={"name": f"L{i}", "email": f"l{i}@example.com", "status": status, "estimated_value": "100"},
            headers=admin_headers,
        )
        leads.append(r.json())
    client.post(f"/api/leads/{leads[2]['id']}/convert", json={"create_opportunity": False}, headers=admin_headers)

    for stage, value in [("proposal", "1000"), ("won", "4000"), ("won", "6000"), ("lost", "500")]:
        client.post(
            "/api/opportunities",
            json={"title": f"{stage} deal", "customer_id": c1["id"], "stage": stage, "value": value},
            headers=admin_headers,
        )

    past = (datetime.now(UTC) - timedelta(days=3)).isoformat()
    client.post("/api/activities", json={"title": "Overdue", "due_date": past, "customer_id": c1["id"]}, headers=admin_headers)

    s = client.get("/api/dashboard/summary", headers=admin_headers).json()
    # converting the lead created one more customer
    assert s["total_customers"] == 3
    assert s["active_customers"] == 2
    assert s["total_leads"] == 4
    assert s["open_leads"] == 2  # new + contacted
    assert s["conversion_rate"] == 25.0  # 1 of 4 converted
    assert s["active_opportunities"] == 1
    assert s["pipeline_value"] == "1000.00"
    assert s["won_deals"] == 2
    assert s["won_value"] == "10000.00"
    assert s["lost_deals"] == 1
    assert s["win_rate"] == 66.7
    assert s["overdue_activities"] == 1
    dist = {d["status"]: d["count"] for d in s["lead_status_distribution"]}
    assert dist == {"new": 1, "contacted": 1, "qualified": 0, "unqualified": 1, "converted": 1}
    assert s["recent_activities"][0]["customer_name"] == c1["name"]

    sales = client.get("/api/dashboard/sales", params={"months": 3}, headers=admin_headers).json()
    assert len(sales["months"]) == 3
    current = sales["months"][-1]
    assert current["month"] == datetime.now(UTC).strftime("%Y-%m")
    assert current["won_value"] == "10000.00"
    assert current["won_count"] == 2
    assert current["lost_count"] == 1
    assert sales["total_won_value"] == "10000.00"


def test_dashboard_sales_months_validation(client, admin_headers):
    assert client.get("/api/dashboard/sales", params={"months": 0}, headers=admin_headers).status_code == 422
    assert client.get("/api/dashboard/sales", params={"months": 25}, headers=admin_headers).status_code == 422
