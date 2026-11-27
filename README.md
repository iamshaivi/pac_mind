# PAC-MIND — A Modern Pac-Man Gaming Experience

> **“The maze has two sides. Choose yours.”**

PAC-MIND is a dual-perspective Pac-Man gaming platform built with **Python + Pygame**, a separated **HTML/CSS/JavaScript + Chart.js** frontend, **Flask + Flask-Login**, **SQLite**, and an optional **Ollama** AI reaction layer.

## Project Structure

```text
pacman/
├── main.py                      # Desktop Pygame GUI launcher (also supports --web / --with-web)
├── run_web.py                   # Dedicated Flask backend launcher
├── requirements.txt             # Python dependencies
├── frontend/                    # Separated Frontend (Python GUI + Web Assets)
│   ├── widgets.py               # Reusable Pygame UI widgets, sprites & night backdrop
│   ├── screens.py               # Python Pygame GUI screens (Landing, Ghost Picker, Profile, History, Achievements, Leaderboard, Themes)
│   └── web/
│       ├── templates/           # Jinja2 HTML pages (landing, auth, profile, leaderboard, etc.)
│       └── static/
│           ├── css/style.css    # Retro-modern arcade styling
│           └── js/main.js       # REST API calls & Chart.js statistics graphs
├── pacmind/                     # Core Python Engine & Backend
│   ├── config.py                # Themes, Ghost Personalities, scoring, Ollama & DB config
│   ├── database/
│   │   ├── db.py                # SQLite schema, users, matches, leaderboards, settings
│   │   └── achievements.py      # Achievement rules & evaluation
│   ├── ai/
│   │   ├── ghost_ai.py          # Deterministic targeting for Hunter, Strategist, Trickster, Guardian
│   │   ├── pacman_ai.py         # BFS-powered AI Pac-Man for Ghost Mode
│   │   └── ollama_client.py     # Non-blocking Ollama dialogue worker + personality fallbacks
│   ├── game/
│   │   ├── maze.py              # 28×31 mazes, pellets, warp tunnels, BFS helpers
│   │   ├── entities.py          # PacMan, Ghost, BonusFruit with buffered grid movement
│   │   ├── sound.py             # Procedural chiptune sound synthesis via NumPy
│   │   └── engine.py            # Core Pygame game loop (Play Classic, Ghost Mode, Quick Arcade)
│   └── web/
│       └── app.py               # Flask + Flask-Login backend serving frontend/web/ & JSON API
└── tests/                       # Automated pytest suite
```

## Quick Start

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Desktop GUI Game**:
   ```bash
   python main.py
   ```
   Or start both the Pygame GUI and the Web Portal together:
   ```bash
   python main.py --with-web
   ```

3. **Run only the Web Portal (Frontend + Flask Backend)**:
   ```bash
   python run_web.py
   ```
   Then open `http://127.0.0.1:5000` in your browser.

4. **Optional — Enable Live Ollama AI Ghost Dialogue**:
   Start Ollama locally and pull a lightweight model (e.g. `ollama pull llama3.2`). If Ollama is offline, PAC-MIND automatically uses built-in personality-driven dialogue with zero gameplay lag.

## Controls

- **Move**: `Arrow Keys` or `W / A / S / D`
- **Trickster Special (Ghost Mode)**: `Space` (Phase Speed Burst)
- **Pause / Resume**: `P` or `Esc`
- **Toggle Sound**: `M`
