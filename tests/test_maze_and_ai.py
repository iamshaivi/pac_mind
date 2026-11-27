"""Tests for maze connectivity, Ghost AI, Pac-Man AI, and Ollama fallback."""

import os

from pacmind.ai.ghost_ai import choose_ghost_direction, compute_ghost_target
from pacmind.ai.ollama_client import OllamaDialogueManager
from pacmind.ai.pacman_ai import choose_pacman_ai_direction
from pacmind.config import GHOST_ORDER
from pacmind.game.entities import Ghost, PacMan
from pacmind.game.maze import Maze


def test_all_pellets_reachable_in_both_layouts() -> None:
    for level in (1, 2):
        maze = Maze(level=level)
        dists = maze.bfs_distances_from([maze.pacman_spawn], allow_gate=False)
        unreachable_pellets = [p for p in maze.pellets if p not in dists]
        unreachable_power = [p for p in maze.power_pellets if p not in dists]
        assert not unreachable_pellets, f"Level {level} unreachable pellets: {unreachable_pellets}"
        assert not unreachable_power, f"Level {level} unreachable power pellets: {unreachable_power}"


def test_ghost_house_exit_is_reachable() -> None:
    maze = Maze(level=1)
    for p_key, spawn in maze.ghost_spawns.items():
        dname, dist = maze.bfs_next_step(spawn, (13, 11), allow_gate=True)
        if spawn != (13, 11):
            assert dname is not None and dist < 20, f"{p_key} cannot exit ghost house from {spawn}"


def test_tunnel_wrap_walkable() -> None:
    maze = Maze(level=1)
    neighbors_left = dict(maze.neighbors(0, maze.tunnel_row))
    assert "LEFT" in neighbors_left
    assert neighbors_left["LEFT"] == (27, maze.tunnel_row)


def test_ghost_personalities_and_pacman_ai() -> None:
    maze = Maze(level=1)
    pacman = PacMan(*maze.pacman_spawn)
    ghosts = [Ghost(p_key, *maze.ghost_spawns[p_key]) for p_key in GHOST_ORDER]
    hunter = ghosts[0]

    for g in ghosts:
        target = compute_ghost_target(g, pacman, maze, "chase", hunter_ghost=hunter)
        assert 0 <= target[0] < 28 and 0 <= target[1] < 31
        d = choose_ghost_direction(g, pacman, maze, "chase", hunter_ghost=hunter)
        assert d in ("UP", "DOWN", "LEFT", "RIGHT")

    p_dir = choose_pacman_ai_direction(pacman, ghosts, maze)
    assert p_dir in ("UP", "DOWN", "LEFT", "RIGHT")


def test_ollama_dialogue_fallback_when_disabled() -> None:
    from pacmind.config import DEFAULT_OLLAMA_MODEL

    assert DEFAULT_OLLAMA_MODEL == "qwen2.5:3b"
    mgr = OllamaDialogueManager(enabled=False)
    captured: list[tuple[str, str, bool]] = []
    mgr.trigger_reaction(
        "strategist",
        "match_start",
        "Testing disabled mode",
        lambda p, t, live: captured.append((p, t, live)),
    )
    mgr.stop()
    assert len(captured) == 1
    assert captured[0][0] == "strategist"
    assert len(captured[0][1]) > 0
    assert captured[0][2] is False


def test_maze_validation_zero_dead_ends_and_tunnels() -> None:
    for level in (1, 2):
        maze = Maze(level=level)
        maze.validate_maze()


def test_pygame_headless_session_smoke(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setattr("pacmind.database.db.DB_PATH", tmp_path / "smoke.db")

    import pygame

    from frontend.screens import MenuController
    from pacmind.database.db import init_db
    from pacmind.game.engine import PacMindSession
    from pacmind.game.sound import SoundManager

    init_db()
    pygame.init()
    try:
        sound_test = SoundManager(enabled=True)
        assert sound_test.ready is True
        assert {"move_loop", "chomp", "power", "eat_ghost", "click"}.issubset(sound_test.sounds.keys())

        screen = pygame.display.set_mode((1012, 800))
        clock = pygame.time.Clock()
        sound = SoundManager(enabled=False)
        menu = MenuController(screen, sound)
        menu.guest_ollama = False

        for mode, personality in (("classic", None), ("ghost", "strategist")):
            session = PacMindSession(screen, clock, menu, sound, mode=mode, player_ghost_personality=personality)
            try:
                session.banner_timer = 0.0
                session.pacman.power_timer = 4.0
                for g in session.ghosts:
                    g.frightened_timer = 4.0
                for _ in range(10):
                    session._update(0.016)
                session._render()
            finally:
                session.dialogue_mgr.stop()
    finally:
        pygame.quit()


def test_collision_three_lives_and_frightened_rule(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setattr("pacmind.database.db.DB_PATH", tmp_path / "collision.db")

    import pygame

    from frontend.screens import MenuController
    from pacmind.database.db import init_db
    from pacmind.game.engine import PacMindSession
    from pacmind.game.sound import SoundManager

    init_db()
    pygame.init()
    try:
        sound_test = SoundManager(enabled=True)
        assert sound_test.ready is True
        assert {"move_loop", "chomp", "power", "eat_ghost", "click"}.issubset(sound_test.sounds.keys())

        screen = pygame.display.set_mode((1012, 800))
        clock = pygame.time.Clock()
        sound = SoundManager(enabled=False)
        menu = MenuController(screen, sound)
        menu.guest_ollama = False

        for mode, expected_final_outcome in (("classic", "loss"), ("ghost", "win")):
            session = PacMindSession(screen, clock, menu, sound, mode=mode, player_ghost_personality="hunter")
            try:
                assert session.lives == 3
                g = session.ghosts[0]
                g.release_timer = 0.0

                # While frightened_timer > 0, Pac-Man eats ghost without losing a life
                g.frightened_timer = 3.0
                g.px, g.py = session.pacman.px, session.pacman.py
                session._handle_collisions()
                assert g.eaten is True
                assert session.lives == 3

                # While frightened_timer == 0, ghost defeats Pac-Man across 3 contacts
                for remaining_expected in (2, 1, 0):
                    g.eaten = False
                    g.frightened_timer = 0.0
                    g.release_timer = 0.0
                    g.px, g.py = session.pacman.px, session.pacman.py
                    session._handle_collisions()
                    assert session.lives == remaining_expected

                assert session.game_over is True
                assert session.outcome == expected_final_outcome
            finally:
                session.dialogue_mgr.stop()
    finally:
        pygame.quit()
