"""Deterministic ghost movement & personality targeting AI."""

from __future__ import annotations

import random

from pacmind.config import MAZE_COLS, MAZE_ROWS
from pacmind.game.entities import Ghost, PacMan
from pacmind.game.maze import DIRECTIONS, Maze, OPPOSITE_DIR


def _clamp_tile(col: int, row: int) -> tuple[int, int]:
    return (max(0, min(MAZE_COLS - 1, col)), max(0, min(MAZE_ROWS - 1, row)))


def compute_ghost_target(
    ghost: Ghost,
    pacman: PacMan,
    maze: Maze,
    mode_phase: str,
    hunter_ghost: Ghost | None = None,
) -> tuple[int, int]:
    """Choose the target tile for a ghost based on its personality and state."""
    g_tile = (ghost.col, ghost.row)

    # Eaten ghosts return straight to ghost house
    if ghost.eaten:
        return (13, 14)

    # Still inside ghost house -> exit through gate (13, 11)
    if g_tile in maze.ghost_house or g_tile in maze.gates:
        return (13, 11)

    if mode_phase == "scatter":
        return ghost.scatter_corner

    p_tile = (pacman.col, pacman.row)
    p_dc, p_dr = DIRECTIONS.get(pacman.direction, (0, 0))

    if ghost.personality == "hunter":
        # Aggressive direct chase
        return p_tile

    if ghost.personality == "strategist":
        # Predict 4 tiles ahead of Pac-Man's current heading
        return _clamp_tile(p_tile[0] + p_dc * 4, p_tile[1] + p_dr * 4)

    if ghost.personality == "trickster":
        # Flanking vector using Hunter (or chaotic offset if far)
        ahead = (p_tile[0] + p_dc * 2, p_tile[1] + p_dr * 2)
        if hunter_ghost is not None:
            hx, hy = hunter_ghost.col, hunter_ghost.row
            tx = ahead[0] + (ahead[0] - hx)
            ty = ahead[1] + (ahead[1] - hy)
            return _clamp_tile(tx, ty)
        return _clamp_tile(ahead[0] + random.randint(-3, 3), ahead[1] + random.randint(-3, 3))

    if ghost.personality == "guardian":
        # Protects power-pellet zones & keeps a tactical perimeter if close
        dist_sq = (g_tile[0] - p_tile[0]) ** 2 + (g_tile[1] - p_tile[1]) ** 2
        if dist_sq > 64:
            return p_tile
        if maze.power_pellets:
            # Guard closest remaining power pellet to Pac-Man
            return min(
                maze.power_pellets,
                key=lambda pp: (pp[0] - p_tile[0]) ** 2 + (pp[1] - p_tile[1]) ** 2,
            )
        return ghost.scatter_corner

    return p_tile


def choose_ghost_direction(
    ghost: Ghost,
    pacman: PacMan,
    maze: Maze,
    mode_phase: str,
    hunter_ghost: Ghost | None = None,
) -> str:
    """Select next valid direction for an AI ghost without reversing unless forced."""
    g_tile = (ghost.col, ghost.row)
    allow_gate = ghost.eaten or g_tile in maze.ghost_house or g_tile in maze.gates
    neighbors = maze.neighbors(ghost.col, ghost.row, allow_gate=allow_gate)
    if not neighbors:
        return ghost.direction

    opposite = OPPOSITE_DIR.get(ghost.direction)
    candidates = [item for item in neighbors if item[0] != opposite]
    if not candidates:
        candidates = neighbors

    if ghost.is_frightened:
        return random.choice(candidates)[0]

    target = compute_ghost_target(ghost, pacman, maze, mode_phase, hunter_ghost=hunter_ghost)

    # Use BFS for exiting house or returning eaten eyes so they never loop
    if ghost.eaten or g_tile in maze.ghost_house or g_tile in maze.gates:
        bfs_dir, _ = maze.bfs_next_step(g_tile, target, allow_gate=True)
        if bfs_dir:
            return bfs_dir

    # Trickster occasionally picks a mischievous turn at 4-way intersections
    if ghost.personality == "trickster" and len(candidates) >= 3 and random.random() < 0.14:
        return random.choice(candidates)[0]

    best_dir = candidates[0][0]
    best_dist = float("inf")
    for dname, (nc, nr) in candidates:
        dist = (nc - target[0]) ** 2 + (nr - target[1]) ** 2
        if dist < best_dist:
            best_dist = dist
            best_dir = dname
    return best_dir
