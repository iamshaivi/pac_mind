"""Game entities (PacMan, Ghost, BonusFruit) with smooth grid-aligned movement."""

from __future__ import annotations

from dataclasses import dataclass

from pacmind.config import GHOST_PERSONALITIES, MAZE_COLS, TILE_SIZE
from pacmind.game.maze import DIRECTIONS, Maze, OPPOSITE_DIR


@dataclass
class BonusFruit:
    col: int
    row: int
    name: str
    color: tuple[int, int, int]
    points: int
    timer: float = 10.0


class GridMover:
    """Base entity that moves smoothly along the 28x31 tile grid."""

    def __init__(self, col: int, row: int, direction: str = "LEFT", speed_tiles: float = 6.5) -> None:
        self.spawn_col = col
        self.spawn_row = row
        self.spawn_dir = direction
        self.col = col
        self.row = row
        self.px = col * TILE_SIZE + TILE_SIZE / 2.0
        self.py = row * TILE_SIZE + TILE_SIZE / 2.0
        self.direction = direction
        self.next_direction = direction
        self.base_speed_tiles = speed_tiles
        self.allow_gate = False

    def reset_position(self) -> None:
        self.col = self.spawn_col
        self.row = self.spawn_row
        self.px = self.col * TILE_SIZE + TILE_SIZE / 2.0
        self.py = self.row * TILE_SIZE + TILE_SIZE / 2.0
        self.direction = self.spawn_dir
        self.next_direction = self.spawn_dir

    def tile_center(self, col: int, row: int) -> tuple[float, float]:
        return (col * TILE_SIZE + TILE_SIZE / 2.0, row * TILE_SIZE + TILE_SIZE / 2.0)

    def current_tile(self) -> tuple[int, int]:
        c = int(self.px // TILE_SIZE) % MAZE_COLS
        r = int(self.py // TILE_SIZE)
        return (c, r)

    def can_move(self, maze: Maze, direction: str) -> bool:
        dc, dr = DIRECTIONS[direction]
        nc = self.col + dc
        nr = self.row + dr
        if nr == maze.tunnel_row and (nc < 0 or nc >= MAZE_COLS):
            nc = maze.wrap_col(nc)
        return maze.is_walkable(nc, nr, allow_gate=self.allow_gate)

    def step_move(self, maze: Maze, dt: float, speed_mult: float = 1.0) -> bool:
        """Advance entity along grid, snapping cleanly at tile centers. Returns True if entered a new tile."""
        speed_px = self.base_speed_tiles * speed_mult * TILE_SIZE
        remaining = speed_px * dt
        entered_new_tile = False

        for _ in range(8):
            if remaining <= 0.001:
                break

            cx, cy = self.tile_center(self.col, self.row)
            # Instant 180-degree reversal is always responsive
            if self.next_direction == OPPOSITE_DIR.get(self.direction) and self.can_move(maze, self.next_direction):
                self.direction = self.next_direction

            dx_to_center = cx - self.px
            dy_to_center = cy - self.py
            dist_to_center = abs(dx_to_center) + abs(dy_to_center)

            dc, dr = DIRECTIONS[self.direction]
            moving_toward_center = (
                (dc != 0 and dx_to_center * dc > 0)
                or (dr != 0 and dy_to_center * dr > 0)
            )

            if dist_to_center <= 1.2:
                self.px = cx
                self.py = cy
                # At tile center: try buffered turn first
                if self.next_direction != self.direction and self.can_move(maze, self.next_direction):
                    self.direction = self.next_direction
                if not self.can_move(maze, self.direction):
                    break
                dc, dr = DIRECTIONS[self.direction]
                step = min(remaining, TILE_SIZE / 2.0 - 0.5)
                self.px += dc * step
                self.py += dr * step
                remaining -= step
            elif moving_toward_center:
                step = min(remaining, dist_to_center)
                self.px += dc * step
                self.py += dr * step
                remaining -= step
            else:
                if not self.can_move(maze, self.direction):
                    self.px = cx
                    self.py = cy
                    break
                half = TILE_SIZE / 2.0
                dist_to_edge = half - (abs(self.px - cx) + abs(self.py - cy))
                if dist_to_edge <= 0.5:
                    # Step cleanly into next tile
                    nc = self.col + dc
                    nr = self.row + dr
                    if nr == maze.tunnel_row and (nc < 0 or nc >= MAZE_COLS):
                        nc = maze.wrap_col(nc)
                        self.px = nc * TILE_SIZE + (TILE_SIZE - 2.0 if dc < 0 else 2.0)
                    else:
                        self.px += dc * 1.0
                        self.py += dr * 1.0
                    self.col = nc
                    self.row = nr
                    entered_new_tile = True
                    remaining = max(0.0, remaining - 1.0)
                else:
                    step = min(remaining, dist_to_edge)
                    self.px += dc * step
                    self.py += dr * step
                    remaining -= step

        return entered_new_tile


class PacMan(GridMover):
    """Player- or AI-controlled Pac-Man."""

    def __init__(self, col: int, row: int, speed_tiles: float = 7.2) -> None:
        super().__init__(col, row, direction="LEFT", speed_tiles=speed_tiles)
        self.allow_gate = False
        self.mouth_angle = 0.25
        self.mouth_opening = True
        self.power_timer = 0.0
        self.eat_combo = 0

    def update_animation(self, dt: float) -> None:
        delta = dt * 3.8
        if self.mouth_opening:
            self.mouth_angle += delta
            if self.mouth_angle >= 0.72:
                self.mouth_angle = 0.72
                self.mouth_opening = False
        else:
            self.mouth_angle -= delta
            if self.mouth_angle <= 0.08:
                self.mouth_angle = 0.08
                self.mouth_opening = True


class Ghost(GridMover):
    """Ghost entity with personality traits, frightened/eaten states, and release timer."""

    def __init__(
        self,
        personality: str,
        col: int,
        row: int,
        release_delay: float = 0.0,
        speed_tiles: float = 6.6,
    ) -> None:
        super().__init__(col, row, direction="UP", speed_tiles=speed_tiles)
        self.personality = personality
        info = GHOST_PERSONALITIES[personality]
        self.name = info["name"]
        self.color = info["color"]
        self.accent = info["accent"]
        self.personality_speed_mult = info["speed_mult"]
        self.scatter_corner = info["scatter_corner"]

        self.allow_gate = True
        self.release_delay = release_delay
        self.release_timer = release_delay
        self.frightened_timer = 0.0
        self.eaten = False
        self.is_player = False
        self.phase_burst_timer = 0.0

    def reset_position(self) -> None:
        super().reset_position()
        self.release_timer = self.release_delay
        self.frightened_timer = 0.0
        self.eaten = False
        self.phase_burst_timer = 0.0

    @property
    def is_frightened(self) -> bool:
        return self.frightened_timer > 0.0 and not self.eaten

    def effective_speed_mult(self, level: int, in_house: bool) -> float:
        level_scale = min(1.30, 1.0 + (level - 1) * 0.04)
        if self.eaten:
            return 1.65
        if in_house:
            return 0.75
        if self.is_frightened:
            return 0.58 * level_scale
        base = self.personality_speed_mult if self.is_player else 1.0
        if self.is_player and self.personality == "trickster" and self.phase_burst_timer > 0:
            base *= 1.18
        return base * level_scale
