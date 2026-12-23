"""Sign-in (APP_PASSWORD + signed session cookie), the refusal to start unprotected, and serving the
built web app. No model calls."""
import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import store
from backend.api import auth, main
from backend.api.routes import signin

SECRET = "x" * 40


@pytest.fixture
def protected(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_PASSWORD", "correct horse")
    monkeypatch.setenv("SESSION_SECRET", SECRET)
    monkeypatch.setenv("AGENTS_FAKE", "1")
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite")
    monkeypatch.setattr(signin, "WRONG_PASSWORD_DELAY_SECONDS", 0)
    monkeypatch.setattr(signin, "_failures", {})        # each test starts with no failed attempts
    return TestClient(main.app, base_url="https://testserver")


def test_refuses_to_start_without_a_password(monkeypatch):
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    monkeypatch.delenv("ALLOW_NO_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="APP_PASSWORD"):
        auth.check_settings()
    with pytest.raises(RuntimeError, match="APP_PASSWORD"), TestClient(main.app):
        pass  # the lifespan check stops start-up
    monkeypatch.setenv("ALLOW_NO_PASSWORD", "1")
    auth.check_settings()  # local development


def test_a_password_needs_a_long_session_secret(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "pw")
    monkeypatch.setenv("SESSION_SECRET", "short")
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        auth.check_settings()
    monkeypatch.setenv("SESSION_SECRET", SECRET)
    auth.check_settings()


def test_api_needs_sign_in_except_health_and_login(protected):
    assert protected.get("/api/cases").status_code == 401
    assert protected.get("/api/rules").status_code == 401
    assert protected.get("/api/cases/CF-0001/stream").status_code == 401
    health = protected.get("/api/health")
    assert health.status_code == 200
    assert health.json()["password_required"] is True and health.json()["signed_in"] is False


def test_sign_in_and_out(protected):
    wrong = protected.post("/api/login", json={"password": "wrong"})
    assert wrong.status_code == 401 and wrong.json()["detail"] == "That password is not right."
    assert "set-cookie" not in wrong.headers

    ok = protected.post("/api/login", json={"password": "correct horse"})
    assert ok.status_code == 204
    cookie = ok.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
    assert protected.get("/api/cases").status_code == 200
    assert protected.get("/api/health").json()["signed_in"] is True

    assert protected.post("/api/logout").status_code == 204
    assert protected.get("/api/cases").status_code == 401


def test_forged_expired_or_old_tokens_are_refused(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "pw")
    monkeypatch.setenv("SESSION_SECRET", SECRET)
    token = auth.new_token(now=1_000)
    assert auth.token_ok(token, now=1_001)
    assert not auth.token_ok(token, now=1_000 + auth.MAX_AGE_SECONDS + 1)  # expired
    expires, _, signature = token.partition(".")
    assert not auth.token_ok(f"{int(expires) + 999}.{signature}", now=1_001)  # longer life, same signature
    assert not auth.token_ok("garbage", now=1_001) and not auth.token_ok(None) and not auth.token_ok("1.é")
    monkeypatch.setenv("APP_PASSWORD", "new password")
    assert not auth.token_ok(token, now=1_001)  # a new password signs everyone out
    monkeypatch.setenv("APP_PASSWORD", "pw")
    monkeypatch.setenv("SESSION_SECRET", "y" * 40)
    assert not auth.token_ok(token, now=1_001)  # so does a new secret


def test_cookie_from_the_browser_is_checked(protected):
    protected.cookies.set(auth.COOKIE, "9999999999.forged")
    assert protected.get("/api/cases").status_code == 401


def test_serves_the_built_web_app(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>app</title>")
    (dist / "assets" / "index-abc.js").write_text("console.log(1)")
    (dist / "favicon.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("not for the web")
    web = FastAPI()

    @web.get("/api/health")
    def health():
        return {"ok": True}

    main.serve_frontend(web, dist)
    client = TestClient(web)
    for path in ("/", "/cases", "/cases/CF-0001/drafts/insurer_complaint"):
        r = client.get(path)
        assert r.status_code == 200 and "<title>app</title>" in r.text
        assert r.headers["cache-control"] == "no-cache"
    assert client.get("/assets/index-abc.js").text == "console.log(1)"
    assert client.get("/favicon.svg").text == "<svg/>"
    assert client.get("/api/health").json() == {"ok": True}
    assert client.get("/api/nothing-here").status_code == 404
    assert "not for the web" not in client.get("/..%2Fsecret.txt").text


# ---------- audit B6: guessing the password is limited ----------
RIGHT, WRONG = {"password": "correct horse"}, {"password": "wrong"}


def _from(ip: str) -> dict:
    """On Cloud Run, Google's front end adds the caller's address as the last X-Forwarded-For entry."""
    return {"X-Forwarded-For": f"203.0.113.77, {ip}"}


@pytest.fixture
def on_cloud_run(protected, monkeypatch):
    monkeypatch.setenv("K_SERVICE", "claim-fighter")
    return protected


def test_five_wrong_passwords_lock_that_client_out(on_cloud_run):
    for _ in range(signin.MAX_FAILS_PER_CLIENT):
        assert on_cloud_run.post("/api/login", json=WRONG, headers=_from("198.51.100.1")).status_code == 401
    locked = on_cloud_run.post("/api/login", json=RIGHT, headers=_from("198.51.100.1"))
    assert locked.status_code == 429 and int(locked.headers["retry-after"]) > 0   # even the right password
    assert "set-cookie" not in locked.headers
    assert on_cloud_run.post("/api/login", json=RIGHT, headers=_from("198.51.100.2")).status_code == 204


def test_a_made_up_forwarded_for_entry_does_not_reset_the_count(on_cloud_run):
    for n in range(signin.MAX_FAILS_PER_CLIENT):
        headers = {"X-Forwarded-For": f"10.0.0.{n}, 198.51.100.1"}     # the caller types the first entry
        on_cloud_run.post("/api/login", json=WRONG, headers=headers)
    assert on_cloud_run.post("/api/login", json=RIGHT, headers=_from("198.51.100.1")).status_code == 429


def test_forwarded_for_is_ignored_off_cloud_run(protected, monkeypatch):
    """Without Google's front end anyone can type the header, so the connection's address counts."""
    monkeypatch.delenv("K_SERVICE", raising=False)
    for n in range(signin.MAX_FAILS_PER_CLIENT):
        protected.post("/api/login", json=WRONG, headers=_from(f"198.51.100.{n}"))
    assert protected.post("/api/login", json=RIGHT, headers=_from("198.51.100.99")).status_code == 429


def test_many_wrong_passwords_from_many_clients_lock_everyone(on_cloud_run, monkeypatch):
    monkeypatch.setattr(signin, "MAX_FAILS_TOTAL", 6)
    for n in range(6):
        on_cloud_run.post("/api/login", json=WRONG, headers=_from(f"198.51.100.{n}"))
    assert on_cloud_run.post("/api/login", json=RIGHT, headers=_from("192.0.2.200")).status_code == 429


def test_the_lock_ends_after_its_window(on_cloud_run, monkeypatch):
    clock = [1_000_000.0]
    monkeypatch.setattr(signin, "_now", lambda: clock[0])
    for _ in range(signin.MAX_FAILS_PER_CLIENT):
        on_cloud_run.post("/api/login", json=WRONG, headers=_from("198.51.100.1"))
    assert on_cloud_run.post("/api/login", json=RIGHT, headers=_from("198.51.100.1")).status_code == 429
    clock[0] += signin.CLIENT_WINDOW_SECONDS + 1
    assert on_cloud_run.post("/api/login", json=RIGHT, headers=_from("198.51.100.1")).status_code == 204


def test_signing_in_clears_that_clients_failures(on_cloud_run):
    ip = _from("198.51.100.1")
    for _ in range(signin.MAX_FAILS_PER_CLIENT - 1):
        on_cloud_run.post("/api/login", json=WRONG, headers=ip)
    assert on_cloud_run.post("/api/login", json=RIGHT, headers=ip).status_code == 204
    for _ in range(signin.MAX_FAILS_PER_CLIENT - 1):
        assert on_cloud_run.post("/api/login", json=WRONG, headers=ip).status_code == 401


# ---------- audit B12: before sign-in, health says only what the sign-in page needs ----------
PRIVATE_HEALTH = ("model_strong", "model_fast", "storage", "storage_temporary", "fake_agents",
                  "simulated_today_allowed", "simulated_today_setting")


def test_health_before_sign_in_names_no_models_or_storage(protected):
    body = protected.get("/api/health").json()
    assert body["ok"] is True and body["password_required"] is True and body["signed_in"] is False
    assert all(body.get(k) is None for k in PRIVATE_HEALTH), {k: body.get(k) for k in PRIVATE_HEALTH}


def test_health_after_sign_in_shows_the_settings(protected):
    protected.post("/api/login", json=RIGHT)
    body = protected.get("/api/health").json()
    assert body["signed_in"] is True and body["model_fast"] and body["storage"] in ("sqlite", "postgres")
    assert body["fake_agents"] is True
