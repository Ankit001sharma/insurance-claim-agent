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
