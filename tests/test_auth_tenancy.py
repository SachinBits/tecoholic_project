from tests.conftest import signup


def test_signup_me_logout(client):
    me = signup(client)
    assert me["role"] == "owner" and me["org"]["name"] == "Acme Contracting"
    assert client.get("/api/auth/me").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_duplicate_email_and_weak_password(client):
    signup(client)
    r = client.post("/api/auth/signup", json={"company": "Xyz Ltd", "name": "Y",
                                              "email": "owner@acme-contracting.com", "password": "Str0ng-pass!"})
    assert r.status_code == 409
    r = client.post("/api/auth/signup", json={"company": "Xyz Ltd", "name": "Y",
                                              "email": "new@example-x.com", "password": "short"})
    assert r.status_code == 422


def test_login_and_rate_limit(client):
    signup(client, email="rl@acme-contracting.com")
    client.post("/api/auth/logout")
    for _ in range(8):
        assert client.post("/api/auth/login", json={"email": "rl@acme-contracting.com",
                                                    "password": "wrong-pass1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "rl@acme-contracting.com",
                                                "password": "Str0ng-pass!"}).status_code == 429


def test_csrf_header_required(client):
    signup(client)
    del client.headers["x-siteguard-csrf"]
    assert client.post("/api/sites", json={"name": "S"}).status_code == 403


def test_tenant_isolation(client):
    signup(client, "Company A", "a@company-a.com")
    site = client.post("/api/sites", json={"name": "A tower"}).json()
    client.post("/api/auth/logout")
    signup(client, "Company B", "b@company-b.com")
    assert client.get("/api/sites").json() == []
    assert client.get(f"/api/sites/{site['id']}").status_code == 404
    assert client.post("/api/audits", json={"site_id": site["id"]}).status_code == 404


def test_invite_roles_and_viewer_is_read_only(client):
    signup(client)
    inv = client.post("/api/org/invites", json={"email": "viewer@acme-contracting.com", "role": "viewer"}).json()
    token = inv["link"].rsplit("/", 1)[1]
    client.post("/api/auth/logout")
    info = client.get(f"/api/auth/links/{token}").json()
    assert info["company"] == "Acme Contracting" and not info["account_exists"]
    me = client.post(f"/api/auth/links/{token}/accept",
                     json={"name": "Vee", "password": "Viewer-pass1"}).json()
    assert me["role"] == "viewer"
    assert client.post("/api/sites", json={"name": "S"}).status_code == 403
    assert client.get("/api/sites").status_code == 200
    # link is single-use
    assert client.get(f"/api/auth/links/{token}").status_code == 404


def test_last_owner_cannot_be_demoted(client):
    signup(client)
    me = client.get("/api/org/members").json()[0]
    r = client.patch(f"/api/org/members/{me['id']}", json={"role": "admin"})
    assert r.status_code == 409


def test_reset_link_signs_out_and_sets_password(client):
    signup(client)
    inv = client.post("/api/org/invites", json={"email": "off@acme-contracting.com", "role": "officer"}).json()
    owner_cookies = dict(client.cookies)
    client.cookies.clear()
    client.post(f"/api/auth/links/{inv['link'].rsplit('/', 1)[1]}/accept",
                json={"name": "Off", "password": "Officer-pass1"})
    client.cookies.clear()
    client.cookies.update(owner_cookies)
    member = next(m for m in client.get("/api/org/members").json()
                  if m["user"]["email"] == "off@acme-contracting.com")
    link = client.post(f"/api/org/members/{member['id']}/reset-link").json()["link"]
    client.cookies.clear()
    r = client.post(f"/api/auth/links/{link.rsplit('/', 1)[1]}/accept",
                    json={"password": "New-officer-pass2"})
    assert r.status_code == 200
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"email": "off@acme-contracting.com",
                                                "password": "New-officer-pass2"}).status_code == 200
