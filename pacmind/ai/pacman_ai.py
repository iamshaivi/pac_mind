"""Smart AI-driven Pac-Man for Ghost Mode (pellet collection, evasion, power-up hunting)."""

from __future__ import annotations

from pacmind.game.entities import Ghost, PacMan
from pacmind.game.maze import Maze, OPPOSITE_DIR


def choose_pacman_ai_direction(
    pacman: PacMan,
    ghosts: list[Ghost],
    maze: Maze,
) -> str:
    """Decide Pac-Man's next direction using BFS ghost danger maps and pellet heuristics."""
    p_tile = (pacman.col, pacman.row)
    neighbors = maze.neighbors(p_tile[0], p_tile[1], allow_gate=False)
    if not neighbors:
        return pacman.direction

    active_threats = [
        (g.col, g.row)
        for g in ghosts
        if not g.eaten and not g.is_frightened and (g.col, g.row) not in maze.ghost_house
    ]
    frightened_targets = [
        (g.col, g.row)
        for g in ghosts
        if g.is_frightened and (g.col, g.row) not in maze.ghost_house
    ]

    threat_dists = maze.bfs_distances_from(active_threats) if active_threats else {}
    nearest_threat = threat_dists.get(p_tile, 999)

    # 1. If powered up and a frightened ghost is reachable quickly, hunt it!
    if pacman.power_timer > 1.5 and frightened_targets:
        best_dir = None
        best_dist = 9999
        for ft in frightened_targets:
            dname, dist = maze.bfs_next_step(p_tile, ft)
            if dname and dist < best_dist:
                best_dist = dist
                best_dir = dname
        if best_dir and best_dist <= 14:
            return best_dir

    # 2. If threatened within 6 tiles, prioritize fleeing or grabbing a nearby power pellet
    if nearest_threat <= 6:
        if maze.power_pellets:
            for pp in sorted(
                maze.power_pellets,
                key=lambda pos: abs(pos[0] - p_tile[0]) + abs(pos[1] - p_tile[1]),
            ):
                dname, dist = maze.bfs_next_step(p_tile, pp)
                if dname and dist <= 6 and threat_dists.get(pp, 999) >= dist:
                    return dname

        # Pick neighbor that maximizes distance from threats (with slight bonus for pellets)
        best_dir = neighbors[0][0]
        best_score = -9999.0
        for dname, nxt in neighbors:
            safety = threat_dists.get(nxt, 30)
            pellet_bonus = 0.6 if nxt in maze.pellets else (1.5 if nxt in maze.power_pellets else 0.0)
            # Small penalty for dead-end / reversing unnecessarily when safe
            openness = len(maze.neighbors(nxt[0], nxt[1])) * 0.35
            score = safety * 2.5 + pellet_bonus + openness
            if score > best_score:
                best_score = score
                best_dir = dname
        return best_dir

    # 3. Normal foraging: head toward closest safe pellet / power pellet via BFS
    all_targets = maze.pellets | maze.power_pellets
    if all_targets:
        pellet_dists = maze.bfs_distances_from([p_tile])
        # Find nearest pellet that isn't right next to a threat
        best_pellet = min(
            all_targets,
            key=lambda pos: pellet_dists.get(pos, 999) + (12 if threat_dists.get(pos, 99) <= 2 else 0),
        )
        dname, _ = maze.bfs_next_step(p_tile, best_pellet)
        if dname:
            return dname

    # Fallback: keep going forward if possible
    opposite = OPPOSITE_DIR.get(pacman.direction)
    non_reverse = [d for d, _ in neighbors if d != opposite]
    return non_reverse[0] if non_reverse else neighbors[0][0]
