"""Registration, login, token validation and logout."""


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "healthy"
    assert body["service"] == "EmotiTrack"


def test_register_and_login(client):
    r = client.post("/auth/register", json={"username": "carol", "email": "carol@example.com", "password": "Password123"})
    assert r.status_code == 201
    assert "password" not in r.text and "password_hash" not in r.text
    login = client.post("/auth/login", json={"username": "carol", "password": "Password123"})
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    # login by email also works
    assert client.post("/auth/login", json={"username": "carol@example.com", "password": "Password123"}).status_code == 200


def test_password_is_hashed(client):
    from app.auth.security import hash_password, verify_password

    hashed = hash_password("Password123")
    assert hashed != "Password123" and hashed.startswith("$2")
    assert verify_password("Password123", hashed)
    assert not verify_password("wrong-pass1", hashed)
    long_password = "a1" * 100  # beyond bcrypt's 72-byte limit
    assert verify_password(long_password, hash_password(long_password))
    assert not verify_password(long_password[:-1], hash_password(long_password))


def test_duplicate_registration_rejected(client, auth_headers):
    r = client.post("/auth/register", json={"username": "alice", "email": "x@example.com", "password": "Password123"})
    assert r.status_code == 409


def test_weak_password_rejected(client):
    r = client.post("/auth/register", json={"username": "dave", "email": "dave@example.com", "password": "short"})
    assert r.status_code == 422
    r = client.post("/auth/register", json={"username": "dave", "email": "dave@example.com", "password": "lettersonly"})
    assert r.status_code == 422


def test_wrong_password(client, auth_headers):
    r = client.post("/auth/login", json={"username": "alice", "password": "WrongPass999"})
    assert r.status_code == 401
    assert r.json()["success"] is False


def test_me_requires_auth(client, auth_headers):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    me = client.get("/auth/me", headers=auth_headers)
    assert me.status_code == 200 and me.json()["username"] == "alice"


def test_expired_token_rejected(client, auth_headers):
    import jwt

    from app.config import get_settings

    settings = get_settings()
    expired = jwt.encode({"sub": "1", "role": "user", "jti": "x", "type": "access", "exp": 1}, settings.jwt_secret,
                         algorithm=settings.JWT_ALGORITHM)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_logout_revokes_token(client, auth_headers):
    assert client.post("/auth/logout", headers=auth_headers).status_code == 200
    assert client.get("/auth/me", headers=auth_headers).status_code == 401
