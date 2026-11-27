"""Configuration, visual themes, ghost personalities, and gameplay constants."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path(os.environ.get("PACMIND_DB_PATH", str(DATA_DIR / "pacmind.db")))

# Window & Maze geometry
TILE_SIZE = 24
MAZE_COLS = 28
MAZE_ROWS = 31
MAZE_WIDTH = MAZE_COLS * TILE_SIZE      # 672
MAZE_HEIGHT = MAZE_ROWS * TILE_SIZE     # 744
SIDE_PANEL_WIDTH = 340
HUD_TOP_HEIGHT = 56
WINDOW_WIDTH = MAZE_WIDTH + SIDE_PANEL_WIDTH  # 1012
WINDOW_HEIGHT = MAZE_HEIGHT + HUD_TOP_HEIGHT  # 800
FPS = 60

# Game modes
MODE_CLASSIC = "classic"
MODE_GHOST = "ghost"
MODE_QUICK = "quick"

MODE_LABELS = {
    MODE_CLASSIC: "Play Classic",
    MODE_GHOST: "Ghost Mode",
    MODE_QUICK: "Quick Arcade",
}

# Ghost Personalities (aligned with PAC-MIND design spec)
GHOST_PERSONALITIES = {
    "hunter": {
        "name": "Hunter",
        "code": "hunter",
        "title": "The Relentless Chaser",
        "color": (225, 48, 52),
        "accent": (255, 128, 132),
        "description": "Aggressive — chases Pac-Man directly.",
        "ability": "Adrenaline Surge: +10% base chase speed in Ghost Mode.",
        "speed_mult": 1.10,
        "scatter_corner": (25, 0),
        "system_prompt": (
            "You are HUNTER, an aggressive, fearless red ghost in PAC-MIND. "
            "You speak in short, fierce, competitive arcade one-liners (max 18 words)."
        ),
    },
    "strategist": {
        "name": "Strategist",
        "code": "strategist",
        "title": "The Predictive Tactician",
        "color": (18, 165, 205),
        "accent": (125, 225, 250),
        "description": "Predicts Pac-Man's next move to intercept.",
        "ability": "Tactical Radar: Displays Pac-Man's predicted path ahead.",
        "speed_mult": 1.02,
        "scatter_corner": (2, 0),
        "system_prompt": (
            "You are STRATEGIST, a cold, calculating teal ghost in PAC-MIND. "
            "You analyze patterns and speak in clever, analytical one-liners (max 18 words)."
        ),
    },
    "trickster": {
        "name": "Trickster",
        "code": "trickster",
        "title": "The Unpredictable Phantom",
        "color": (242, 92, 166),
        "accent": (255, 175, 215),
        "description": "Unpredictable — ambushes, misdirects.",
        "ability": "Phase Shift: Periodic burst speed & erratic flanking bonus.",
        "speed_mult": 1.04,
        "scatter_corner": (27, 30),
        "system_prompt": (
            "You are TRICKSTER, a mischievous, chaotic pink ghost in PAC-MIND. "
            "You tease Pac-Man with witty, playful, unpredictable one-liners (max 18 words)."
        ),
    },
    "guardian": {
        "name": "Guardian",
        "code": "guardian",
        "title": "The Corridor Sentinel",
        "color": (248, 152, 34),
        "accent": (255, 208, 125),
        "description": "Protects key routes of the maze.",
        "ability": "Sentinel Ward: Bonus points & slow aura near Power Pellets.",
        "speed_mult": 1.00,
        "scatter_corner": (0, 30),
        "system_prompt": (
            "You are GUARDIAN, a stoic, noble orange ghost in PAC-MIND who guards the maze. "
            "You speak in disciplined, watchful, resolute one-liners (max 18 words)."
        ),
    },
}

GHOST_ORDER = ["hunter", "strategist", "trickster", "guardian"]

# Visual Themes
THEMES = {
    "classic_neon": {
        "name": "Classic Neon",
        "bg": (6, 6, 14),
        "panel_bg": (14, 14, 28),
        "panel_border": (40, 70, 190),
        "wall": (33, 66, 255),
        "wall_glow": (90, 135, 255),
        "pellet": (255, 184, 151),
        "power_pellet": (255, 220, 180),
        "pacman": (255, 255, 0),
        "text": (245, 248, 255),
        "muted": (145, 155, 190),
        "accent": (56, 217, 255),
        "gate": (255, 184, 255),
    },
    "twilight_night": {
        "name": "Twilight Arcade",
        "bg": (10, 14, 34),
        "panel_bg": (16, 22, 50),
        "panel_border": (55, 80, 155),
        "wall": (45, 95, 235),
        "wall_glow": (95, 155, 255),
        "pellet": (255, 225, 160),
        "power_pellet": (255, 200, 70),
        "pacman": (255, 218, 45),
        "text": (240, 245, 255),
        "muted": (150, 168, 210),
        "accent": (255, 188, 56),
        "gate": (255, 150, 215),
    },
    "cyber_emerald": {
        "name": "Cyber Emerald",
        "bg": (7, 20, 18),
        "panel_bg": (12, 32, 29),
        "panel_border": (38, 145, 118),
        "wall": (24, 190, 140),
        "wall_glow": (100, 245, 195),
        "pellet": (210, 255, 230),
        "power_pellet": (255, 235, 90),
        "pacman": (255, 230, 60),
        "text": (232, 255, 245),
        "muted": (135, 195, 175),
        "accent": (46, 235, 175),
        "gate": (175, 255, 225),
    },
    "crimson_inferno": {
        "name": "Crimson Inferno",
        "bg": (22, 8, 14),
        "panel_bg": (36, 14, 24),
        "panel_border": (170, 50, 85),
        "wall": (220, 52, 88),
        "wall_glow": (255, 120, 145),
        "pellet": (255, 208, 175),
        "power_pellet": (255, 235, 110),
        "pacman": (255, 215, 45),
        "text": (255, 240, 244),
        "muted": (200, 145, 165),
        "accent": (255, 95, 125),
        "gate": (255, 175, 195),
    },
}

DEFAULT_THEME = "classic_neon"

# Ollama configuration
OLLAMA_URL = os.environ.get("PACMIND_OLLAMA_URL", "http://127.0.0.1:11434")
DEFAULT_OLLAMA_MODEL = os.environ.get("PACMIND_OLLAMA_MODEL", "qwen2.5:3b")

# Scoring
PELLET_SCORE = 10
POWER_PELLET_SCORE = 50
GHOST_EAT_BASE_SCORE = 200
FRUIT_SCORE = 300
GHOST_MODE_CAPTURE_SCORE = 500
GHOST_MODE_ASSIST_SCORE = 200
LEVEL_CLEAR_BONUS = 1000
