"""Tests for SQLite database persistence, leaderboards, and achievements."""

from datetime import datetime, timedelta, timezone

import pytest

from pacmind.database.db import (
    authenticate_user,
    create_user,
    get_leaderboard,
    get_user_achievements,
    get_user_history,
    get_user_stats,
    init_db,
    record_match,
    update_user_settings,
)


def test_user_lifecycle_and_settings(tmp_path) -> None:
    db_file = tmp_path / "test.db"
    init_db(db_file)

    user = create_user("shaivi", "secret123", email="shaivi@example.com", display_name="Shaivi", db_path=db_file)
    assert user["username"] == "shaivi"
    assert authenticate_user("shaivi", "secret123", db_path=db_file) is not None
    assert authenticate_user("shaivi", "wrong", db_path=db_file) is None

    with pytest.raises(ValueError):
        create_user("shaivi", "another", db_path=db_file)

    updated = update_user_settings(
        user["id"],
        preferred_theme="cyber_emerald",
        ollama_enabled=False,
        ollama_model="mistral",
        sound_enabled=False,
        db_path=db_file,
    )
    assert updated is not None
    assert updated["preferred_theme"] == "cyber_emerald"
    assert updated["ollama_enabled"] == 0
    assert updated["ollama_model"] == "mistral"
    assert updated["sound_enabled"] == 0


def test_matches_achievements_and_leaderboards(tmp_path) -> None:
    db_file = tmp_path / "test.db"
    init_db(db_file)

    u1 = create_user("player1", "pass1", db_path=db_file)
    now = datetime.now(timezone.utc)
    old_date = (now - timedelta(days=45)).strftime("%Y-%m-%d %H:%M:%S")

    # Classic win with high score
    _, unlocked = record_match(
        user_id=u1["id"],
        mode="classic",
        score=5400,
        level_reached=3,
        survival_seconds=135.0,
        pellets_eaten=220,
        ghosts_eaten=4,
        outcome="win",
        db_path=db_file,
    )
    unlocked_keys = {a["key"] for a in unlocked}
    assert {"first_bite", "score_1000", "score_5000", "ghost_buster", "level_3", "survivor_120"}.issubset(unlocked_keys)

    # Ghost mode win as strategist
    _, unlocked_ghost = record_match(
        user_id=u1["id"],
        mode="ghost",
        ghost_personality="strategist",
        score=2100,
        level_reached=2,
        survival_seconds=65.0,
        pacman_caught=3,
        outcome="win",
        db_path=db_file,
    )
    ghost_keys = {a["key"] for a in unlocked_ghost}
    assert "ghost_awakening" in ghost_keys
    assert "master_tactician" in ghost_keys

    # Old guest match (outside weekly/monthly)
    record_match(
        user_id=None,
        guest_name="RetroGuest",
        mode="quick",
        score=9999,
        level_reached=4,
        survival_seconds=90.0,
        played_at=old_date,
        db_path=db_file,
    )

    all_board = get_leaderboard(timeframe="all", mode="all", db_path=db_file)
    weekly_board = get_leaderboard(timeframe="weekly", mode="all", db_path=db_file)
    assert all_board[0]["player_name"] == "RetroGuest"
    assert all(row["player_name"] != "RetroGuest" for row in weekly_board)

    stats = get_user_stats(u1["id"], db_path=db_file)
    assert stats["total_matches"] == 2
    assert stats["high_score"] == 5400
    assert stats["win_rate"] == 100.0
    assert len(get_user_history(u1["id"], db_path=db_file)) == 2
    assert any(a["unlocked"] for a in get_user_achievements(u1["id"], db_path=db_file))
