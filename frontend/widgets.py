"""Reusable Pygame UI widgets, sprites, logo, and unified dark neon-arcade backdrop."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any

import pygame

from pacmind.config import WINDOW_HEIGHT, WINDOW_WIDTH


def draw_ghost_sprite(
    surface: pygame.Surface,
    cx: int,
    cy: int,
    radius: int,
    color: tuple[int, int, int],
    look_dir: str = "RIGHT",
    frightened: bool = False,
    eaten: bool = False,
    tick: float = 0.0,
) -> None:
    """Draw a crisp arcade ghost sprite with animated skirt and directional eyes."""
    if not eaten:
        body_color = (50, 95, 255) if frightened else color
        pygame.draw.circle(surface, body_color, (cx, cy - 2), radius)
        pygame.draw.rect(surface, body_color, (cx - radius, cy - 2, radius * 2, radius + 2))
        bump_r = max(3, radius // 3)
        wave_offset = 1 if int(tick * 6) % 2 == 0 else -1
        for i in range(-1, 2):
            bx = cx + i * (radius * 2 // 3)
            by = cy + radius + (wave_offset if i % 2 == 0 else -wave_offset)
            pygame.draw.circle(surface, body_color, (bx, by), bump_r)

    if frightened:
        eye_c = (255, 235, 235)
        pygame.draw.circle(surface, eye_c, (cx - radius // 3, cy - 2), max(2, radius // 5))
        pygame.draw.circle(surface, eye_c, (cx + radius // 3, cy - 2), max(2, radius // 5))
        mouth_y = cy + radius // 3
        pts = [
            (cx - radius // 2, mouth_y),
            (cx - radius // 4, mouth_y - 3),
            (cx, mouth_y),
            (cx + radius // 4, mouth_y - 3),
            (cx + radius // 2, mouth_y),
        ]
        pygame.draw.lines(surface, eye_c, False, pts, 2)
        return

    ox, oy = {"LEFT": (-2, 0), "RIGHT": (2, 0), "UP": (0, -2), "DOWN": (0, 2)}.get(look_dir, (0, 0))
    eye_r = max(3, radius // 3)
    pupil_r = max(2, radius // 6)
    for side in (-1, 1):
        ex = cx + side * (radius // 2 - 1)
        ey = cy - 3
        pygame.draw.circle(surface, (255, 255, 255), (ex, ey), eye_r)
        pygame.draw.circle(surface, (22, 42, 130), (ex + ox, ey + oy), pupil_r)


def draw_pacman_sprite(
    surface: pygame.Surface,
    cx: int,
    cy: int,
    radius: int,
    color: tuple[int, int, int],
    direction: str = "RIGHT",
    mouth_angle: float = 0.45,
    outline_color: tuple[int, int, int] | None = None,
    outline_width: int = 2,
) -> None:
    """Draw animated Pac-Man with directional wedge mouth and optional crisp outline."""
    base_deg = {"RIGHT": 0, "UP": 90, "LEFT": 180, "DOWN": 270}.get(direction, 0)
    mouth_deg = max(4, min(48, int(mouth_angle * 65)))
    points = [(cx, cy)]
    start_a = base_deg + mouth_deg
    end_a = base_deg + 360 - mouth_deg
    for deg in range(start_a, end_a + 1, 10):
        rad = math.radians(deg)
        px = cx + math.cos(rad) * radius
        py = cy - math.sin(rad) * radius
        points.append((px, py))
    if len(points) >= 3:
        pygame.draw.polygon(surface, color, points)
        if outline_color is not None:
            pygame.draw.polygon(surface, outline_color, points, width=outline_width)
    else:
        pygame.draw.circle(surface, color, (cx, cy), radius)
        if outline_color is not None:
            pygame.draw.circle(surface, outline_color, (cx, cy), radius, width=outline_width)


def draw_pacmind_logo(surface: pygame.Surface, center_x: int, center_y: int, tick: float) -> None:
    """Render the colorful PAC-MIND logo with Pac-Man 'C' and Pink Ghost 'D'."""
    logo_font = pygame.font.SysFont("consolas", 72, bold=True)
    specs = [
        ("P", (255, 204, 58)),
        ("A", (255, 194, 50)),
        ("PAC_C", (255, 214, 48)),
        ("-", (255, 132, 46)),
        ("M", (245, 58, 68)),
        ("I", (48, 178, 255)),
        ("N", (255, 168, 44)),
        ("GHOST_D", (248, 114, 186)),
    ]
    slot_w = 54
    start_x = center_x - (len(specs) * slot_w) // 2 + slot_w // 2

    for idx, (token, col) in enumerate(specs):
        lx = start_x + idx * slot_w
        ly = center_y + int(math.sin(tick * 2.5 + idx * 0.5) * 2)
        if token == "PAC_C":
            pygame.draw.circle(surface, (16, 12, 34), (lx + 3, ly + 4), 25)
            draw_pacman_sprite(surface, lx, ly, 25, col, "RIGHT", 0.42 + 0.12 * math.sin(tick * 5))
        elif token == "GHOST_D":
            pygame.draw.circle(surface, (16, 12, 34), (lx + 3, ly + 3), 24)
            draw_ghost_sprite(surface, lx, ly + 1, 22, col, "LEFT", tick=tick)
        else:
            shadow = logo_font.render(token, True, (16, 12, 34))
            glyph = logo_font.render(token, True, col)
            surface.blit(shadow, shadow.get_rect(center=(lx + 3, ly + 4)))
            surface.blit(glyph, glyph.get_rect(center=(lx, ly)))


@dataclass
class ArcadeButton:
    rect: pygame.Rect
    label: str
    bg_color: tuple[int, int, int]
    border_color: tuple[int, int, int]
    text_color: tuple[int, int, int] = (18, 22, 38)
    icon_type: str = ""
    sublabel: str = ""

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        sub_font: pygame.font.Font | None,
        hovered: bool,
        tick: float,
    ) -> None:
        lift = -2 if hovered else 0
        r = self.rect.move(0, lift)
        shadow = r.move(0, 4)
        pygame.draw.rect(surface, (8, 10, 22), shadow, border_radius=11)
        fill = tuple(min(255, c + (18 if hovered else 0)) for c in self.bg_color)
        pygame.draw.rect(surface, fill, r, border_radius=11)
        pygame.draw.rect(surface, (14, 18, 38), r.inflate(3, 3), width=2, border_radius=13)
        pygame.draw.rect(surface, self.border_color, r, width=2, border_radius=11)

        text_x = r.centerx
        if self.icon_type == "pacman":
            badge_cx, badge_cy = r.left + 40, r.centery
            pygame.draw.circle(surface, (20, 25, 45), (badge_cx, badge_cy), 21)
            pygame.draw.circle(surface, (52, 66, 108), (badge_cx, badge_cy), 21, width=2)
            draw_pacman_sprite(
                surface,
                badge_cx,
                badge_cy,
                13,
                (255, 242, 0),
                "RIGHT",
                0.35 + 0.2 * abs(math.sin(tick * 5)),
                outline_color=(15, 23, 42),
                outline_width=1,
            )
            text_x = r.centerx + 14
        elif self.icon_type == "ghost":
            badge_cx, badge_cy = r.left + 40, r.centery
            pygame.draw.circle(surface, (20, 25, 45), (badge_cx, badge_cy), 21)
            pygame.draw.circle(surface, (52, 66, 108), (badge_cx, badge_cy), 21, width=2)
            draw_ghost_sprite(surface, badge_cx, badge_cy - 1, 11, (255, 52, 66), "RIGHT", tick=tick)
            text_x = r.centerx + 14
        elif self.icon_type == "arcade":
            pygame.draw.rect(surface, (28, 34, 70), (r.left + 27, r.centery - 15, 26, 30), border_radius=5)
            pygame.draw.rect(surface, (110, 220, 255), (r.left + 31, r.centery - 11, 18, 12), border_radius=2)
            pygame.draw.circle(surface, (255, 210, 60), (r.left + 40, r.centery + 8), 4)
            text_x = r.centerx + 14

        lbl_surf = font.render(self.label, True, self.text_color)
        lbl_rect = lbl_surf.get_rect(center=(text_x, r.centery - (8 if self.sublabel else 0)))
        surface.blit(lbl_surf, lbl_rect)
        if self.sublabel and sub_font:
            sub_surf = sub_font.render(self.sublabel, True, self.text_color)
            sub_rect = sub_surf.get_rect(center=(text_x, r.centery + 14))
            surface.blit(sub_surf, sub_rect)


class NightBackdrop:
    """Unified dark neon-arcade backdrop with stars, neon horizon grid, and subtle maze skyline."""

    def __init__(self) -> None:
        rng = random.Random(42)
        self.stars = [
            (rng.randint(20, WINDOW_WIDTH - 20), rng.randint(60, 480), rng.uniform(0.6, 2.0), rng.uniform(0, 6.28))
            for _ in range(90)
        ]

    def draw(self, surface: pygame.Surface, tick: float, theme: dict[str, Any], scenic: bool = False) -> None:
        top_c = theme["bg"]
        bot_c = (
            min(255, top_c[0] + 10),
            min(255, top_c[1] + 16),
            min(255, top_c[2] + 34),
        )
        for y in range(0, WINDOW_HEIGHT, 8):
            t = y / WINDOW_HEIGHT
            c = (
                int(top_c[0] * (1 - t) + bot_c[0] * t),
                int(top_c[1] * (1 - t) + bot_c[1] * t),
                int(top_c[2] * (1 - t) + bot_c[2] * t),
            )
            pygame.draw.rect(surface, c, (0, y, WINDOW_WIDTH, 8))

        # Subtle twinkling starfield
        for sx, sy, size, phase in self.stars:
            alpha = 0.45 + 0.55 * math.sin(tick * 2.0 + phase)
            brightness = int(130 + 95 * alpha)
            pygame.draw.circle(surface, (brightness, brightness, min(255, brightness + 25)), (sx, sy), int(size))

        # Perspective neon-arcade floor grid at the bottom
        horizon_y = WINDOW_HEIGHT - 165
        grid_c = (
            min(255, theme["wall"][0] // 3 + 12),
            min(255, theme["wall"][1] // 3 + 18),
            min(255, theme["wall"][2] // 3 + 42),
        )
        for i in range(7):
            y = horizon_y + int((i / 6) ** 1.6 * (WINDOW_HEIGHT - horizon_y))
            pygame.draw.line(surface, grid_c, (0, y), (WINDOW_WIDTH, y), 1)
        cx = WINDOW_WIDTH // 2
        for offset in range(-8, 9):
            top_x = cx + offset * 70
            bot_x = cx + offset * 175
            pygame.draw.line(surface, grid_c, (top_x, horizon_y), (bot_x, WINDOW_HEIGHT), 1)

        if scenic:
            # Subtle symmetrical neon-maze skyline glow along the horizon
            maze_traces = [
                [(40, horizon_y), (40, horizon_y - 54), (130, horizon_y - 54), (130, horizon_y - 24), (210, horizon_y - 24), (210, horizon_y)],
                [(785, horizon_y), (785, horizon_y - 34), (865, horizon_y - 34), (865, horizon_y - 68), (960, horizon_y - 68), (960, horizon_y)],
            ]
            glow_c = (
                max(20, theme["wall"][0] // 2),
                max(30, theme["wall"][1] // 2),
                max(60, theme["wall"][2] // 2),
            )
            for pts in maze_traces:
                pygame.draw.lines(surface, glow_c, False, pts, 4)
                pygame.draw.lines(surface, theme["wall_glow"], False, pts, 1)
