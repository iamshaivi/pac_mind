"""Maze representation, layouts, pellet tracking, and pathfinding helpers."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from pacmind.config import MAZE_COLS, MAZE_ROWS

CLASSIC_LAYOUT = [
    "############################",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#o####.#####.##.#####.####o#",
    "#.####.#####.##.#####.####.#",
    "#..........................#",
    "#.####.##.########.##.####.#",
    "#.####.##.########.##.####.#",
    "#......##....##....##......#",
    "######.##### ## #####.######",
    "######.##### ## #####.######",
    "######.##          ##.######",
    "######.## ###--### ##.######",
    "######.## #GGGGGG# ##.######",
    "      .   #GGGGGG#   .      ",
    "######.## #GGGGGG# ##.######",
    "######.## ######## ##.######",
    "######.##    F     ##.######",
    "######.## ######## ##.######",
    "######.## ######## ##.######",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#.####.#####.##.#####.####.#",
    "#o..##.......P .......##..o#",
    "###.##.##.########.##.##.###",
    "###.##.##.########.##.##.###",
    "#......##....##....##......#",
    "#.##########.##.##########.#",
    "#.##########.##.##########.#",
    "#..........................#",
    "############################",
]

CYBER_LAYOUT = [
    "############################",
    "#o.....##..........##.....o#",
    "#.####.##.########.##.####.#",
    "#.####.##.########.##.####.#",
    "#..........................#",
    "###.##.#####.##.#####.##.###",
    "###.##.#####.##.#####.##.###",
    "#...##.......##.......##...#",
    "#.######.####  ####.######.#",
    "#........####  ####........#",
    "######.##          ##.######",
    "######.## ######## ##.######",
    "######.## ###--### ##.######",
    "######.## #GGGGGG# ##.######",
    "      .   #GGGGGG#   .      ",
    "######.## #GGGGGG# ##.######",
    "######.## ######## ##.######",
    "######.##    F     ##.######",
    "######.## ######## ##.######",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#o..##.......##.......##..o#",
    "###.##.##.########.##.##.###",
    "#......##....P ....##......#",
    "#.####.#####.##.#####.####.#",
    "#.####.#####.##.#####.####.#",
    "#......##....##....##......#",
    "#.####.##.########.##.####.#",
    "#.####.##.########.##.####.#",
    "#o........................o#",
    "############################",
]

DIRECTIONS = {
    "UP": (0, -1),
    "DOWN": (0, 1),
    "LEFT": (-1, 0),
    "RIGHT": (1, 0),
}
OPPOSITE_DIR = {
    "UP": "DOWN",
    "DOWN": "UP",
    "LEFT": "RIGHT",
    "RIGHT": "LEFT",
}


@dataclass(frozen=True)
class TilePos:
    col: int
    row: int


class Maze:
    """28x31 tile grid maze with pellets, power pellets, tunnels, and BFS helpers."""

    def __init__(self, level: int = 1) -> None:
        self.level = level
        raw = CLASSIC_LAYOUT if level % 2 == 1 else CYBER_LAYOUT
        assert len(raw) == MAZE_ROWS
        assert all(len(row) == MAZE_COLS for row in raw)

        self.walls: set[tuple[int, int]] = set()
        self.gates: set[tuple[int, int]] = set()
        self.ghost_house: set[tuple[int, int]] = set()
        self.pellets: set[tuple[int, int]] = set()
        self.power_pellets: set[tuple[int, int]] = set()
        self.pacman_spawn: tuple[int, int] = (13, 23)
        self.fruit_spawn: tuple[int, int] = (13, 17)
        self.ghost_outside_spawn: tuple[int, int] = (13, 11)
        self.ghost_house_spawns: list[tuple[int, int]] = []
        self.tunnel_row: int = 14

        for r, line in enumerate(raw):
            for c, ch in enumerate(line):
                pos = (c, r)
                if ch == "#":
                    self.walls.add(pos)
                elif ch == "-":
                    self.gates.add(pos)
                elif ch == "G":
                    self.ghost_house.add(pos)
                    self.ghost_house_spawns.append(pos)
                elif ch == ".":
                    self.pellets.add(pos)
                elif ch == "o":
                    self.power_pellets.add(pos)
                elif ch == "P":
                    self.pacman_spawn = pos
                elif ch == "F":
                    self.fruit_spawn = pos

        self.initial_pellet_count = len(self.pellets) + len(self.power_pellets)
        # Canonical 4 spawn spots: 1 outside gate, 3 inside ghost house
        self.ghost_spawns = {
            "hunter": (13, 11),
            "strategist": (13, 14),
            "trickster": (11, 14),
            "guardian": (15, 14),
        }

    def is_walkable(self, col: int, row: int, allow_gate: bool = False) -> bool:
        """Check whether a tile is walkable (wraps horizontally on tunnel row)."""
        if row < 0 or row >= MAZE_ROWS:
            return False
        if col < 0 or col >= MAZE_COLS:
            return row == self.tunnel_row
        pos = (col, row)
        if pos in self.walls:
            return False
        if pos in self.gates and not allow_gate:
            return False
        return True

    def wrap_col(self, col: int) -> int:
        return col % MAZE_COLS

    def neighbors(self, col: int, row: int, allow_gate: bool = False) -> list[tuple[str, tuple[int, int]]]:
        """Return valid (direction_name, (nc, nr)) transitions from (col, row)."""
        result: list[tuple[str, tuple[int, int]]] = []
        for name, (dc, dr) in DIRECTIONS.items():
            nc = col + dc
            nr = row + dr
            if nr == self.tunnel_row and (nc < 0 or nc >= MAZE_COLS):
                nc = self.wrap_col(nc)
            if self.is_walkable(nc, nr, allow_gate=allow_gate):
                result.append((name, (nc, nr)))
        return result

    def remaining_pellets(self) -> int:
        return len(self.pellets) + len(self.power_pellets)

    def eat_at(self, col: int, row: int) -> str | None:
        """Consume pellet or power pellet at tile if present. Returns 'pellet', 'power', or None."""
        pos = (col, row)
        if pos in self.pellets:
            self.pellets.remove(pos)
            return "pellet"
        if pos in self.power_pellets:
            self.power_pellets.remove(pos)
            return "power"
        return None

    def bfs_next_step(
        self,
        start: tuple[int, int],
        goal: tuple[int, int],
        allow_gate: bool = False,
        forbidden: set[tuple[int, int]] | None = None,
    ) -> tuple[str | None, int]:
        """Find first direction and distance along shortest path from start to goal."""
        if start == goal:
            return None, 0
        queue: deque[tuple[tuple[int, int], str | None, int]] = deque([(start, None, 0)])
        visited: set[tuple[int, int]] = {start}
        blocked = forbidden or set()

        while queue:
            cur, first_dir, dist = queue.popleft()
            for dname, nxt in self.neighbors(cur[0], cur[1], allow_gate=allow_gate):
                if nxt in visited or nxt in blocked:
                    continue
                step_dir = first_dir or dname
                if nxt == goal:
                    return step_dir, dist + 1
                visited.add(nxt)
                queue.append((nxt, step_dir, dist + 1))
        return None, 9999

    def bfs_distances_from(
        self,
        sources: list[tuple[int, int]],
        allow_gate: bool = False,
    ) -> dict[tuple[int, int], int]:
        """Compute shortest tile distance from any source tile to all reachable tiles."""
        dist_map: dict[tuple[int, int], int] = {}
        queue: deque[tuple[int, int]] = deque()
        for src in sources:
            if src not in dist_map:
                dist_map[src] = 0
                queue.append(src)
        while queue:
            cur = queue.popleft()
            d = dist_map[cur]
            for _, nxt in self.neighbors(cur[0], cur[1], allow_gate=allow_gate):
                if nxt not in dist_map:
                    dist_map[nxt] = d + 1
                    queue.append(nxt)
        return dist_map

    def validate_maze(self) -> None:
        """Verify zero dead ends, 100% pellet flood-fill reachability, and wrap-around tunnels."""
        # 1. Open left-to-right wrap-around tunnel on both outer edges
        if not (self.is_walkable(0, self.tunnel_row) and self.is_walkable(MAZE_COLS - 1, self.tunnel_row)):
            raise ValueError("Tunnel row outer edges must be walkable.")
        left_neighbors = dict(self.neighbors(0, self.tunnel_row))
        right_neighbors = dict(self.neighbors(MAZE_COLS - 1, self.tunnel_row))
        if left_neighbors.get("LEFT") != (MAZE_COLS - 1, self.tunnel_row) or right_neighbors.get("RIGHT") != (0, self.tunnel_row):
            raise ValueError("Side wrap-around tunnel edges do not connect.")

        # 2. Zero dead ends across all walkable corridor tiles outside the ghost house
        dead_ends: list[tuple[int, int]] = []
        for r in range(MAZE_ROWS):
            for c in range(MAZE_COLS):
                pos = (c, r)
                if pos in self.ghost_house or not self.is_walkable(c, r, allow_gate=False):
                    continue
                if len(self.neighbors(c, r, allow_gate=False)) < 2:
                    dead_ends.append(pos)
        if dead_ends:
            raise ValueError(f"Maze contains dead-end tiles: {dead_ends}")

        # 3. 100% flood-fill reachability from Pac-Man's spawn
        dists = self.bfs_distances_from([self.pacman_spawn], allow_gate=False)
        unreachable = [p for p in (self.pellets | self.power_pellets) if p not in dists]
        if unreachable:
            raise ValueError(f"Maze contains unreachable pellets: {unreachable}")
