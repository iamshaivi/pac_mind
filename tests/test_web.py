"""Tests for the Flask backend and separated frontend routes."""

from pacmind.database.db import record_match
from pacmind.web.app import create_app


def test_web_routes_and_auth_flow(tmp_path) -> None:
    db_file = tmp_path / "web.db"
    app = create_app(db_path=db_file)
    app.config["TESTING"] = True
    client = app.test_client()

    # Public landing & leaderboard
    assert client.get("/").status_code == 200
    assert client.get("/leaderboard").status_code == 200
    assert client.get("/api/leaderboard").status_code == 200

    # Register & auto-login
    resp = client.post(
        "/register",
        data={
            "username": "shaivi_web",
            "display_name": "Shaivi",
            "email": "shaivi_web@example.com",
            "password": "password123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Shaivi" in resp.data

    # Record a match and check profile/history/achievements/settings
    record_match(
        user_id=1,
        mode="ghost",
        ghost_personality="hunter",
        score=1850,
        level_reached=2,
        survival_seconds=74.0,
        pacman_caught=3,
        outcome="win",
        db_path=db_file,
    )

    assert client.get("/profile").status_code == 200
    assert client.get("/history").status_code == 200
    assert client.get("/achievements").status_code == 200
    assert client.get("/api/profile/stats").get_json()["high_score"] == 1850

    settings_resp = client.post(
        "/settings",
        data={
            "display_name": "Shaivi Pro",
            "preferred_theme": "crimson_inferno",
            "ollama_model": "llama3.2",
            "ollama_enabled": "on",
            "sound_enabled": "on",
        },
        follow_redirects=True,
    )
    assert settings_resp.status_code == 200
    assert b"Settings saved" in settings_resp.data
