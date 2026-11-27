"""Flask + Flask-Login backend serving the separated PAC-MIND frontend and REST API."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)

from pacmind.config import (
    BASE_DIR,
    DB_PATH,
    GHOST_ORDER,
    GHOST_PERSONALITIES,
    MODE_CLASSIC,
    MODE_GHOST,
    MODE_LABELS,
    MODE_QUICK,
    THEMES,
)
from pacmind.database.db import (
    authenticate_user,
    create_user,
    get_leaderboard,
    get_user_achievements,
    get_user_by_id,
    get_user_history,
    get_user_stats,
    init_db,
    update_user_settings,
)

FRONTEND_DIR = BASE_DIR / "frontend" / "web"
TEMPLATE_DIR = FRONTEND_DIR / "templates"
STATIC_DIR = FRONTEND_DIR / "static"


class WebUser(UserMixin):
    """Flask-Login wrapper around SQLite user dict."""

    def __init__(self, row: dict[str, Any]) -> None:
        self.id = str(row["id"])
        self.int_id = int(row["id"])
        self.username = row["username"]
        self.email = row.get("email")
        self.display_name = row["display_name"]
        raw_theme = row.get("preferred_theme", "classic_neon")
        self.preferred_theme = raw_theme if raw_theme in THEMES else "classic_neon"
        self.ollama_enabled = bool(row.get("ollama_enabled", 1))
        self.ollama_model = row.get("ollama_model", "qwen2.5:3b")
        self.sound_enabled = bool(row.get("sound_enabled", 1))
        self.created_at = row.get("created_at", "")


def create_app(db_path: Path | str | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(TEMPLATE_DIR),
        static_folder=str(STATIC_DIR),
    )
    app.secret_key = os.environ.get("PACMIND_SECRET_KEY", "pacmind-dev-secret-key-2026")
    resolved_db = Path(db_path) if db_path is not None else DB_PATH
    app.config["PACMIND_DB_PATH"] = resolved_db

    init_db(resolved_db)

    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str) -> WebUser | None:
        try:
            row = get_user_by_id(int(user_id), db_path=resolved_db)
        except ValueError:
            return None
        return WebUser(row) if row else None

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        return {
            "mode_labels": MODE_LABELS,
            "ghost_personalities": GHOST_PERSONALITIES,
            "ghost_order": GHOST_ORDER,
            "themes": THEMES,
        }

    # --- Page Routes ---
    @app.get("/")
    def index() -> str:
        top_scores = get_leaderboard(timeframe="all", mode="all", limit=5, db_path=resolved_db)
        return render_template("index.html", top_scores=top_scores)

    @app.route("/login", methods=["GET", "POST"])
    def login() -> Any:
        if current_user.is_authenticated:
            return redirect(url_for("profile"))
        if request.method == "POST":
            username = request.form.get("username", "")
            password = request.form.get("password", "")
            row = authenticate_user(username, password, db_path=resolved_db)
            if row:
                login_user(WebUser(row))
                flash(f"Welcome back, {row['display_name']}!", "success")
                return redirect(url_for("profile"))
            flash("Invalid username or password.", "error")
        return render_template("login.html")

    @app.route("/register", methods=["GET", "POST"])
    def register() -> Any:
        if current_user.is_authenticated:
            return redirect(url_for("profile"))
        if request.method == "POST":
            username = request.form.get("username", "")
            email = request.form.get("email", "")
            display_name = request.form.get("display_name", "")
            password = request.form.get("password", "")
            try:
                row = create_user(
                    username=username,
                    password=password,
                    email=email,
                    display_name=display_name,
                    db_path=resolved_db,
                )
                login_user(WebUser(row))
                flash("Account created! Choose your side of the maze.", "success")
                return redirect(url_for("profile"))
            except ValueError as exc:
                flash(str(exc), "error")
        return render_template("register.html")

    @app.get("/logout")
    @login_required
    def logout() -> Any:
        logout_user()
        flash("Signed out. You can still play in Guest Mode.", "info")
        return redirect(url_for("index"))

    @app.get("/profile")
    @login_required
    def profile() -> str:
        stats = get_user_stats(current_user.int_id, db_path=resolved_db)
        return render_template("profile.html", stats=stats)

    @app.get("/history")
    @login_required
    def history() -> str:
        matches = get_user_history(current_user.int_id, limit=50, db_path=resolved_db)
        return render_template("history.html", matches=matches)

    @app.get("/leaderboard")
    def leaderboard() -> str:
        timeframe = request.args.get("timeframe", "all")
        mode = request.args.get("mode", "all")
        if timeframe not in ("weekly", "monthly", "all"):
            timeframe = "all"
        if mode not in ("all", MODE_CLASSIC, MODE_GHOST, MODE_QUICK):
            mode = "all"
        rows = get_leaderboard(timeframe=timeframe, mode=mode, limit=25, db_path=resolved_db)
        return render_template("leaderboard.html", rows=rows, timeframe=timeframe, mode=mode)

    @app.get("/achievements")
    @login_required
    def achievements() -> str:
        items = get_user_achievements(current_user.int_id, db_path=resolved_db)
        unlocked_count = sum(1 for item in items if item["unlocked"])
        return render_template("achievements.html", items=items, unlocked_count=unlocked_count)

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings() -> Any:
        if request.method == "POST":
            preferred_theme = request.form.get("preferred_theme", "classic_neon")
            ollama_enabled = request.form.get("ollama_enabled") == "on"
            ollama_model = request.form.get("ollama_model", "qwen2.5:3b")
            sound_enabled = request.form.get("sound_enabled") == "on"
            display_name = request.form.get("display_name", current_user.display_name)
            update_user_settings(
                current_user.int_id,
                preferred_theme=preferred_theme,
                ollama_enabled=ollama_enabled,
                ollama_model=ollama_model,
                sound_enabled=sound_enabled,
                display_name=display_name,
                db_path=resolved_db,
            )
            flash("Settings saved and synced with desktop game!", "success")
            return redirect(url_for("settings"))
        return render_template("settings.html")

    # --- JSON API Endpoints for Separated Frontend JS & Chart.js ---
    @app.get("/api/leaderboard")
    def api_leaderboard() -> Any:
        timeframe = request.args.get("timeframe", "all")
        mode = request.args.get("mode", "all")
        rows = get_leaderboard(timeframe=timeframe, mode=mode, limit=25, db_path=resolved_db)
        return jsonify({"timeframe": timeframe, "mode": mode, "rows": rows})

    @app.get("/api/profile/stats")
    @login_required
    def api_profile_stats() -> Any:
        stats = get_user_stats(current_user.int_id, db_path=resolved_db)
        return jsonify(stats)

    @app.post("/api/launch")
    def api_launch_game() -> Any:
        payload = request.get_json(silent=True) or {}
        mode = payload.get("mode")
        ghost = payload.get("ghost")

        cmd = [sys.executable, str(BASE_DIR / "main.py")]
        if current_user.is_authenticated:
            cmd.extend(["--user", current_user.username])
        if mode in (MODE_CLASSIC, MODE_GHOST, MODE_QUICK):
            cmd.extend(["--mode", mode])
        if mode == MODE_GHOST and ghost in GHOST_ORDER:
            cmd.extend(["--ghost", ghost])

        try:
            subprocess.Popen(cmd, cwd=str(BASE_DIR))
            return jsonify({"ok": True, "message": "Launched PAC-MIND Desktop GUI!"})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500

    return app
