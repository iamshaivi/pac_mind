"""Main entry point for PAC-MIND (Desktop Pygame GUI + optional Flask Web Portal)."""

from __future__ import annotations

import argparse
import threading
import webbrowser

from pacmind.database.db import init_db
from pacmind.game.engine import launch_pygame_app


def main() -> None:
    parser = argparse.ArgumentParser(description="PAC-MIND — A Modern Pac-Man Gaming Experience")
    parser.add_argument("--web", action="store_true", help="Run the Flask web portal instead of the Pygame GUI")
    parser.add_argument("--with-web", action="store_true", help="Start the Flask web portal in the background alongside Pygame")
    parser.add_argument("--port", type=int, default=5000, help="Port for the Flask web server (default: 5000)")
    parser.add_argument("--user", type=str, default=None, help="Auto-sign-in username for desktop session")
    parser.add_argument("--mode", type=str, default=None, choices=["classic", "ghost", "quick"], help="Launch directly into a mode")
    parser.add_argument("--ghost", type=str, default=None, choices=["hunter", "strategist", "trickster", "guardian"], help="Ghost personality for Ghost Mode")
    args = parser.parse_args()

    init_db()

    if args.web:
        from pacmind.web.app import create_app

        app = create_app()
        app.run(host="127.0.0.1", port=args.port, debug=False)
        return

    if args.with_web:
        from pacmind.web.app import create_app

        app = create_app()
        t = threading.Thread(
            target=lambda: app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False),
            daemon=True,
        )
        t.start()
        webbrowser.open(f"http://127.0.0.1:{args.port}")

    launch_pygame_app(
        initial_username=args.user,
        initial_mode=args.mode,
        initial_personality=args.ghost,
    )


if __name__ == "__main__":
    main()
