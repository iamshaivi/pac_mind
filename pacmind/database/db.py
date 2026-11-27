"""SQLite persistence layer for PAC-MIND users, matches, leaderboards, and achievements."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from werkzeug.security import check_password_hash, generate_password_hash

from pacmind.config import DB_PATH, DEFAULT_OLLAMA_MODEL, DEFAULT_THEME, THEMES
from pacmind.database.achievements import ACHIEVEMENTS, evaluate_match_achievements


def _resolve_db_path(db_path: Path | str | None) -> Path:
    path = Path(db_path) if db_path is not None else Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_connection(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    path = _resolve_db_path(db_path)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str | None = None) -> None:
    """Initialize SQLite schema if it does not already exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                email TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                display_name TEXT NOT NULL,
                preferred_theme TEXT NOT NULL DEFAULT 'classic_neon',
                ollama_enabled INTEGER NOT NULL DEFAULT 1,
                ollama_model TEXT NOT NULL DEFAULT 'qwen2.5:3b',
                sound_enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                guest_name TEXT DEFAULT 'Guest',
                mode TEXT NOT NULL,
                ghost_personality TEXT,
                score INTEGER NOT NULL DEFAULT 0,
                level_reached INTEGER NOT NULL DEFAULT 1,
                survival_seconds REAL NOT NULL DEFAULT 0,
                pellets_eaten INTEGER NOT NULL DEFAULT 0,
                ghosts_eaten INTEGER NOT NULL DEFAULT 0,
                pacman_caught INTEGER NOT NULL DEFAULT 0,
                outcome TEXT NOT NULL DEFAULT 'completed',
                played_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                achievement_key TEXT NOT NULL,
                unlocked_at TEXT NOT NULL,
                UNIQUE(user_id, achievement_key)
            );

            CREATE INDEX IF NOT EXISTS idx_matches_user_id ON matches(user_id);
            CREATE INDEX IF NOT EXISTS idx_matches_mode_score ON matches(mode, score DESC);
            CREATE INDEX IF NOT EXISTS idx_matches_played_at ON matches(played_at DESC);
            """
        )


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def create_user(
    username: str,
    password: str,
    email: str | None = None,
    display_name: str | None = None,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Create a new user account and return the user dict."""
    clean_username = username.strip()
    if len(clean_username) < 3:
        raise ValueError("Username must be at least 3 characters long.")
    if len(password) < 4:
        raise ValueError("Password must be at least 4 characters long.")

    clean_email = email.strip() if email and email.strip() else None
    clean_display = display_name.strip() if display_name and display_name.strip() else clean_username
    pw_hash = generate_password_hash(password)
    created_at = _now_iso()

    with get_connection(db_path) as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO users (
                    username, email, password_hash, display_name,
                    preferred_theme, ollama_enabled, ollama_model, sound_enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, 1, ?, 1, ?)
                """,
                (
                    clean_username,
                    clean_email,
                    pw_hash,
                    clean_display,
                    DEFAULT_THEME,
                    DEFAULT_OLLAMA_MODEL,
                    created_at,
                ),
            )
            user_id = cur.lastrowid
        except sqlite3.IntegrityError as exc:
            raise ValueError("Username or email already exists.") from exc

    user = get_user_by_id(user_id, db_path=db_path)
    assert user is not None
    return user


def authenticate_user(
    username: str,
    password: str,
    db_path: Path | str | None = None,
) -> dict[str, Any] | None:
    """Verify credentials and return user dict if valid, else None."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip(),),
        ).fetchone()
        if row is None:
            return None
        if not check_password_hash(row["password_hash"], password):
            return None
        return dict(row)


def get_user_by_id(user_id: int, db_path: Path | str | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


def get_user_by_username(username: str, db_path: Path | str | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip(),),
        ).fetchone()
        return dict(row) if row else None


def update_user_settings(
    user_id: int,
    preferred_theme: str | None = None,
    ollama_enabled: bool | None = None,
    ollama_model: str | None = None,
    sound_enabled: bool | None = None,
    display_name: str | None = None,
    db_path: Path | str | None = None,
) -> dict[str, Any] | None:
    """Update a user's visual theme, AI, and audio settings."""
    user = get_user_by_id(user_id, db_path=db_path)
    if not user:
        return None

    theme = preferred_theme if preferred_theme in THEMES else user["preferred_theme"]
    ai_on = int(ollama_enabled) if ollama_enabled is not None else user["ollama_enabled"]
    model = ollama_model.strip() if ollama_model and ollama_model.strip() else user["ollama_model"]
    sound_on = int(sound_enabled) if sound_enabled is not None else user["sound_enabled"]
    disp = display_name.strip() if display_name and display_name.strip() else user["display_name"]

    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE users
            SET preferred_theme = ?, ollama_enabled = ?, ollama_model = ?,
                sound_enabled = ?, display_name = ?
            WHERE id = ?
            """,
            (theme, ai_on, model, sound_on, disp, user_id),
        )
    return get_user_by_id(user_id, db_path=db_path)


def record_match(
    *,
    user_id: int | None,
    mode: str,
    score: int,
    level_reached: int = 1,
    survival_seconds: float = 0.0,
    pellets_eaten: int = 0,
    ghosts_eaten: int = 0,
    pacman_caught: int = 0,
    ghost_personality: str | None = None,
    outcome: str = "completed",
    guest_name: str = "Guest",
    played_at: str | None = None,
    db_path: Path | str | None = None,
) -> tuple[int, list[dict[str, str]]]:
    """Save a finished match and unlock any earned achievements for logged-in users."""
    timestamp = played_at or _now_iso()
    unlocked_payload: list[dict[str, str]] = []

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO matches (
                user_id, guest_name, mode, ghost_personality, score,
                level_reached, survival_seconds, pellets_eaten,
                ghosts_eaten, pacman_caught, outcome, played_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                guest_name,
                mode,
                ghost_personality,
                int(score),
                int(level_reached),
                round(float(survival_seconds), 2),
                int(pellets_eaten),
                int(ghosts_eaten),
                int(pacman_caught),
                outcome,
                timestamp,
            ),
        )
        match_id = int(cur.lastrowid)

        if user_id is not None:
            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM matches WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            total_matches = int(count_row["cnt"]) if count_row else 1

            existing_rows = conn.execute(
                "SELECT achievement_key FROM user_achievements WHERE user_id = ?",
                (user_id,),
            ).fetchall()
            already_unlocked = {row["achievement_key"] for row in existing_rows}

            newly = evaluate_match_achievements(
                {
                    "mode": mode,
                    "ghost_personality": ghost_personality,
                    "score": score,
                    "level_reached": level_reached,
                    "survival_seconds": survival_seconds,
                    "ghosts_eaten": ghosts_eaten,
                    "pacman_caught": pacman_caught,
                    "outcome": outcome,
                },
                total_matches=total_matches,
                already_unlocked=already_unlocked,
            )
            for ach in newly:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO user_achievements (user_id, achievement_key, unlocked_at)
                    VALUES (?, ?, ?)
                    """,
                    (user_id, ach.key, timestamp),
                )
                unlocked_payload.append(
                    {
                        "key": ach.key,
                        "title": ach.title,
                        "description": ach.description,
                        "icon": ach.icon,
                    }
                )

    return match_id, unlocked_payload


def get_user_stats(user_id: int, db_path: Path | str | None = None) -> dict[str, Any]:
    """Aggregate player statistics and Chart.js series data."""
    with get_connection(db_path) as conn:
        agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_matches,
                COALESCE(MAX(score), 0) AS high_score,
                COALESCE(ROUND(AVG(score), 1), 0) AS avg_score,
                COALESCE(SUM(score), 0) AS total_score,
                COALESCE(MAX(level_reached), 0) AS max_level,
                COALESCE(ROUND(SUM(survival_seconds), 1), 0) AS total_survival,
                COALESCE(SUM(CASE WHEN outcome = 'win' THEN 1 ELSE 0 END), 0) AS wins,
                COALESCE(SUM(pellets_eaten), 0) AS total_pellets,
                COALESCE(SUM(ghosts_eaten), 0) AS total_ghosts_eaten,
                COALESCE(SUM(pacman_caught), 0) AS total_pacman_caught
            FROM matches
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        mode_rows = conn.execute(
            """
            SELECT mode, COUNT(*) AS cnt, COALESCE(MAX(score), 0) AS best_score
            FROM matches
            WHERE user_id = ?
            GROUP BY mode
            """,
            (user_id,),
        ).fetchall()

        recent_rows = conn.execute(
            """
            SELECT id, mode, score, level_reached, survival_seconds, outcome, played_at
            FROM matches
            WHERE user_id = ?
            ORDER BY played_at DESC, id DESC
            LIMIT 12
            """,
            (user_id,),
        ).fetchall()

        ach_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM user_achievements WHERE user_id = ?",
            (user_id,),
        ).fetchone()

    recent_list = [dict(r) for r in reversed(recent_rows)]
    mode_breakdown = {r["mode"]: {"count": r["cnt"], "best_score": r["best_score"]} for r in mode_rows}
    total_matches = int(agg["total_matches"]) if agg else 0
    wins = int(agg["wins"]) if agg else 0
    win_rate = round((wins / total_matches) * 100, 1) if total_matches > 0 else 0.0

    return {
        "total_matches": total_matches,
        "high_score": int(agg["high_score"]) if agg else 0,
        "avg_score": float(agg["avg_score"]) if agg else 0.0,
        "total_score": int(agg["total_score"]) if agg else 0,
        "max_level": int(agg["max_level"]) if agg else 0,
        "total_survival": float(agg["total_survival"]) if agg else 0.0,
        "wins": wins,
        "win_rate": win_rate,
        "total_pellets": int(agg["total_pellets"]) if agg else 0,
        "total_ghosts_eaten": int(agg["total_ghosts_eaten"]) if agg else 0,
        "total_pacman_caught": int(agg["total_pacman_caught"]) if agg else 0,
        "achievements_unlocked": int(ach_count["cnt"]) if ach_count else 0,
        "achievements_total": len(ACHIEVEMENTS),
        "mode_breakdown": mode_breakdown,
        "recent_matches": recent_list,
    }


def get_user_history(
    user_id: int,
    limit: int = 50,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM matches
            WHERE user_id = ?
            ORDER BY played_at DESC, id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def get_leaderboard(
    timeframe: str = "all",
    mode: str = "all",
    limit: int = 20,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Return top scores filtered by timeframe ('weekly', 'monthly', 'all') and mode."""
    clauses: list[str] = []
    params: list[Any] = []

    now = datetime.now(timezone.utc)
    if timeframe == "weekly":
        cutoff = (now - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
        clauses.append("m.played_at >= ?")
        params.append(cutoff)
    elif timeframe == "monthly":
        cutoff = (now - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
        clauses.append("m.played_at >= ?")
        params.append(cutoff)

    if mode in ("classic", "ghost", "quick"):
        clauses.append("m.mode = ?")
        params.append(mode)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)

    query = f"""
        SELECT
            m.id,
            COALESCE(u.display_name, u.username, m.guest_name, 'Guest') AS player_name,
            u.username AS username,
            m.mode,
            m.ghost_personality,
            m.score,
            m.level_reached,
            m.survival_seconds,
            m.outcome,
            m.played_at
        FROM matches m
        LEFT JOIN users u ON m.user_id = u.id
        {where_sql}
        ORDER BY m.score DESC, m.level_reached DESC, m.survival_seconds ASC
        LIMIT ?
    """
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_user_achievements(
    user_id: int,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Return all achievements annotated with unlocked status for a user."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT achievement_key, unlocked_at FROM user_achievements WHERE user_id = ?",
            (user_id,),
        ).fetchall()
    unlocked_map = {r["achievement_key"]: r["unlocked_at"] for r in rows}

    result: list[dict[str, Any]] = []
    for ach in ACHIEVEMENTS:
        unlocked_at = unlocked_map.get(ach.key)
        result.append(
            {
                "key": ach.key,
                "title": ach.title,
                "description": ach.description,
                "icon": ach.icon,
                "category": ach.category,
                "unlocked": unlocked_at is not None,
                "unlocked_at": unlocked_at,
            }
        )
    return result
