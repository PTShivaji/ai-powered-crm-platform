def test_login_success_and_me(client, admin_user):
    r = client.post("/api/auth/login", json={"email": "admin@test.dev", "password": "Secret123!"})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role"] == "admin"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "admin@test.dev"


def test_login_wrong_password(client, admin_user):
    r = client.post("/api/auth/login", json={"email": "admin@test.dev", "password": "nope"})
    assert r.status_code == 401


def test_protected_routes_require_token(client):
    assert client.get("/api/customers").status_code == 401
    assert client.get("/api/customers", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_sales_rep_cannot_delete_customer(client, rep_headers, make_customer):
    customer = make_customer()
    r = client.delete(f"/api/customers/{customer['id']}", headers=rep_headers)
    assert r.status_code == 403
