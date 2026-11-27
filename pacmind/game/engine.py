"""Core Pygame game engine for PAC-MIND (Play Classic, Ghost Mode, Quick Arcade)."""

from __future__ import annotations

import math
import random
import time
from typing import Any

import pygame

from pacmind.ai.ghost_ai import choose_ghost_direction
from pacmind.ai.ollama_client import OllamaDialogueManager
from pacmind.ai.pacman_ai import choose_pacman_ai_direction
from pacmind.config import (
    DEFAULT_OLLAMA_MODEL,
    FRUIT_SCORE,
    GHOST_EAT_BASE_SCORE,
    GHOST_MODE_ASSIST_SCORE,
    GHOST_MODE_CAPTURE_SCORE,
    GHOST_ORDER,
    GHOST_PERSONALITIES,
    HUD_TOP_HEIGHT,
    LEVEL_CLEAR_BONUS,
    MAZE_COLS,
    MAZE_ROWS,
    MAZE_WIDTH,
    MODE_CLASSIC,
    MODE_GHOST,
    MODE_LABELS,
    MODE_QUICK,
    PELLET_SCORE,
    POWER_PELLET_SCORE,
    SIDE_PANEL_WIDTH,
    TILE_SIZE,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from pacmind.database.db import record_match
from pacmind.game.entities import BonusFruit, Ghost, PacMan
from pacmind.game.maze import DIRECTIONS, Maze
from pacmind.game.sound import SoundManager
from frontend.screens import MenuController
from frontend.widgets import (
    ArcadeButton,
    draw_ghost_sprite,
    draw_pacman_sprite,
)


KEY_DIR_MAP = {
    pygame.K_UP: "UP",
    pygame.K_w: "UP",
    pygame.K_DOWN: "DOWN",
    pygame.K_s: "DOWN",
    pygame.K_LEFT: "LEFT",
    pygame.K_a: "LEFT",
    pygame.K_RIGHT: "RIGHT",
    pygame.K_d: "RIGHT",
}


class PacMindSession:
    """Runs one playable match (potentially across multiple levels) until Game Over or Exit."""

    def __init__(
        self,
        screen: pygame.Surface,
        clock: pygame.time.Clock,
        menu: MenuController,
        sound: SoundManager,
        mode: str,
        player_ghost_personality: str | None = None,
    ) -> None:
        self.screen = screen
        self.clock = clock
        self.menu = menu
        self.sound = sound
        self.sound.enabled = menu.is_sound_enabled()
        self.mode = mode
        self.player_ghost_personality = player_ghost_personality or "hunter"
        self.theme = menu.current_theme()

        user = menu.active_user
        model = user["ollama_model"] if user else DEFAULT_OLLAMA_MODEL
        self.dialogue_mgr = OllamaDialogueManager(
            enabled=menu.is_ollama_enabled(),
            model=model,
        )

        self.font_hud = pygame.font.SysFont("consolas", 22, bold=True)
        self.font_md = pygame.font.SysFont("consolas", 18, bold=True)
        self.font_sm = pygame.font.SysFont("consolas", 14)
        self.font_lg = pygame.font.SysFont("consolas", 36, bold=True)

        self.level = 1
        self.score = 0
        self.lives = 3
        self.survival_seconds = 0.0
        self.pellets_eaten = 0
        self.ghosts_eaten = 0
        self.pacman_caught = 0
        self.paused = False
        self.game_over = False
        self.outcome = "completed"
        self.banner_text = "READY!"
        self.banner_timer = 1.6

        # Live Ollama dialogue feed (most recent at top)
        self.dialogue_feed: list[tuple[str, str, bool]] = []
        self._trickster_cooldown = 0.0
        self._waka_toggle = False
        self._step_counter = 0
        self._tick = 0.0
        self._phase_timer = 0.0
        self._mode_phase = "scatter"
        self._fruit: BonusFruit | None = None
        self._fruit_spawned_for_level = False

        side_x = MAZE_WIDTH + 18
        side_w = SIDE_PANEL_WIDTH - 36
        self.btn_exit_sidebar = ArcadeButton(
            pygame.Rect(side_x, 732, side_w, 46),
            "EXIT MATCH",
            (165, 42, 68),
            (255, 130, 150),
            text_color=(255, 245, 248),
        )
        self.btn_resume_pause = ArcadeButton(
            pygame.Rect(MAZE_WIDTH // 2 - 125, WINDOW_HEIGHT // 2 - 10, 250, 48),
            "RESUME MATCH",
            (62, 168, 255),
            (150, 218, 255),
            text_color=(14, 22, 42),
        )
        self.btn_exit_pause = ArcadeButton(
            pygame.Rect(MAZE_WIDTH // 2 - 125, WINDOW_HEIGHT // 2 + 52, 250, 50),
            "EXIT MATCH",
            (165, 42, 68),
            (255, 130, 150),
            text_color=(255, 245, 248),
        )

        self._load_level(self.level)

        focus_ghost = self.player_ghost_personality if self.mode == MODE_GHOST else "hunter"
        self._push_event_dialogue(
            focus_ghost,
            "match_start",
            f"Mode={self.mode}, Level={self.level}. Match starting!",
        )

    def _load_level(self, level: int) -> None:
        self.maze = Maze(level=level)
        speed_boost = 1.14 if self.mode == MODE_QUICK else 1.0
        self.pacman = PacMan(self.maze.pacman_spawn[0], self.maze.pacman_spawn[1], speed_tiles=7.2 * speed_boost)

        delays = {"hunter": 0.0, "strategist": 1.6, "trickster": 3.2, "guardian": 4.8}
        self.ghosts: list[Ghost] = []
        for p_key in GHOST_ORDER:
            # In Ghost Mode, player's chosen ghost starts outside the gate ready to hunt
            if self.mode == MODE_GHOST and p_key == self.player_ghost_personality:
                sx, sy = self.maze.ghost_outside_spawn
                delay = 0.0
            elif self.mode == MODE_GHOST and p_key == "hunter" and self.player_ghost_personality != "hunter":
                sx, sy = (13, 14)
                delay = 1.8
            else:
                sx, sy = self.maze.ghost_spawns[p_key]
                delay = delays[p_key]

            g = Ghost(p_key, sx, sy, release_delay=delay, speed_tiles=6.6 * speed_boost)
            if self.mode == MODE_GHOST and p_key == self.player_ghost_personality:
                g.is_player = True
            self.ghosts.append(g)

        self._phase_timer = 0.0
        self._mode_phase = "scatter"
        self._fruit = None
        self._fruit_spawned_for_level = False
        self.banner_text = f"LEVEL {level} - READY!"
        self.banner_timer = 1.5

    def _on_dialogue_ready(self, personality: str, text: str, from_ollama: bool) -> None:
        self.dialogue_feed.insert(0, (personality, text, from_ollama))
        self.dialogue_feed = self.dialogue_feed[:4]

    def _push_event_dialogue(self, personality: str, event_type: str, context: str, cooldown: float = 4.5) -> None:
        self.dialogue_mgr.trigger_reaction(
            personality,
            event_type,
            context,
            self._on_dialogue_ready,
            cooldown=cooldown,
        )

    def _player_ghost(self) -> Ghost | None:
        for g in self.ghosts:
            if g.is_player:
                return g
        return None

    def _reset_positions(self) -> None:
        self.pacman.reset_position()
        self.pacman.power_timer = 0.0
        for g in self.ghosts:
            g.reset_position()
        self.banner_text = "READY!"
        self.banner_timer = 1.3

    def run(self) -> str:
        """Execute main gameplay loop. Returns 'menu' or 'quit'."""
        try:
            while True:
                dt = min(0.05, self.clock.tick(60) / 1000.0)
                self._tick += dt

                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        return "quit"
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not self.game_over:
                        mpos = event.pos
                        if self.btn_exit_sidebar.rect.collidepoint(mpos):
                            self.sound.play("click")
                            return "menu"
                        if self.paused:
                            if self.btn_exit_pause.rect.collidepoint(mpos):
                                self.sound.play("click")
                                return "menu"
                            if self.btn_resume_pause.rect.collidepoint(mpos):
                                self.sound.play("click")
                                self.paused = False
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE or event.key == pygame.K_p:
                            if not self.game_over:
                                self.paused = not self.paused
                        elif event.key == pygame.K_m:
                            self.sound.enabled = not self.sound.enabled
                            if not self.sound.enabled:
                                self.sound.set_moving(False)
                        elif event.key in KEY_DIR_MAP and not self.paused and not self.game_over:
                            chosen_dir = KEY_DIR_MAP[event.key]
                            if self.mode == MODE_GHOST:
                                pg = self._player_ghost()
                                if pg:
                                    pg.next_direction = chosen_dir
                            else:
                                self.pacman.next_direction = chosen_dir
                        elif event.key == pygame.K_SPACE and self.mode == MODE_GHOST and not self.paused and not self.game_over:
                            pg = self._player_ghost()
                            if pg and pg.personality == "trickster" and self._trickster_cooldown <= 0:
                                pg.phase_burst_timer = 2.5
                                self._trickster_cooldown = 7.0
                                self.sound.play("power")
                                self._push_event_dialogue("trickster", "near_pacman", "Activated Phase Shift speed burst!")

                if self.game_over:
                    self.sound.set_moving(False)
                    action = self._run_game_over_overlay()
                    return action

                if self.paused:
                    self.sound.set_moving(False)
                else:
                    self._update(dt)

                self._render()
                pygame.display.flip()
        finally:
            self.sound.set_moving(False)
            self.dialogue_mgr.stop()

    def _update(self, dt: float) -> None:
        if self.banner_timer > 0:
            self.sound.set_moving(False)
            self.banner_timer -= dt
            return

        self.survival_seconds += dt
        self._trickster_cooldown = max(0.0, self._trickster_cooldown - dt)

        # Scatter / Chase wave cycling
        self._phase_timer += dt
        if self._mode_phase == "scatter" and self._phase_timer >= 7.0:
            self._mode_phase = "chase"
            self._phase_timer = 0.0
        elif self._mode_phase == "chase" and self._phase_timer >= 20.0:
            self._mode_phase = "scatter"
            self._phase_timer = 0.0

        # Power pellet timer
        if self.pacman.power_timer > 0:
            self.pacman.power_timer = max(0.0, self.pacman.power_timer - dt)

        # Update Pac-Man
        self.pacman.update_animation(dt)
        if self.mode == MODE_GHOST:
            # AI Pac-Man picks next direction cleanly at tile centers or intersections
            cx, cy = self.pacman.tile_center(self.pacman.col, self.pacman.row)
            if abs(self.pacman.px - cx) <= 2.2 and abs(self.pacman.py - cy) <= 2.2:
                self.pacman.next_direction = choose_pacman_ai_direction(self.pacman, self.ghosts, self.maze)

        pac_speed_mult = min(1.22, 1.0 + (self.level - 1) * 0.03)
        if self.mode == MODE_GHOST and self.player_ghost_personality == "guardian":
            # Guardian sentinel aura slows AI Pac-Man slightly near power pellets
            pg = self._player_ghost()
            if pg and any((pg.col - pp[0]) ** 2 + (pg.row - pp[1]) ** 2 <= 16 for pp in self.maze.power_pellets):
                pac_speed_mult *= 0.88

        prev_pac_x, prev_pac_y = self.pacman.px, self.pacman.py
        entered_tile = self.pacman.step_move(self.maze, dt, speed_mult=pac_speed_mult)
        player_moved = (abs(self.pacman.px - prev_pac_x) + abs(self.pacman.py - prev_pac_y)) > 0.05 if self.mode != MODE_GHOST else False

        if entered_tile or (self.pacman.col, self.pacman.row) in (self.maze.pellets | self.maze.power_pellets):
            eaten = self.maze.eat_at(self.pacman.col, self.pacman.row)
            if eaten == "pellet":
                self.pellets_eaten += 1
                if self.mode != MODE_GHOST:
                    mult = 1.25 if self.mode == MODE_QUICK else 1.0
                    self.score += int(PELLET_SCORE * mult)
                    self.sound.play("chomp")
            elif eaten == "power":
                self.pellets_eaten += 1
                fright_dur = max(3.5, 7.5 - self.level * 0.5)
                self.pacman.power_timer = fright_dur
                self.pacman.eat_combo = 0
                for g in self.ghosts:
                    if not g.eaten:
                        g.frightened_timer = fright_dur
                if self.mode != MODE_GHOST:
                    self.score += POWER_PELLET_SCORE
                self.sound.play("power")
                focus = self.player_ghost_personality if self.mode == MODE_GHOST else random.choice(GHOST_ORDER)
                self._push_event_dialogue(focus, "power_pellet", "Pac-Man ate a Power Pellet!", cooldown=2.0)

        # Spawn bonus fruit midway through pellets
        eaten_ratio = 1.0 - (self.maze.remaining_pellets() / max(1, self.maze.initial_pellet_count))
        if not self._fruit_spawned_for_level and eaten_ratio >= 0.35:
            self._fruit_spawned_for_level = True
            fc, fr = self.maze.fruit_spawn
            self._fruit = BonusFruit(fc, fr, "Cherry", (255, 65, 90), FRUIT_SCORE, timer=11.0)
        if self._fruit:
            self._fruit.timer -= dt
            if (self.pacman.col, self.pacman.row) == (self._fruit.col, self._fruit.row):
                if self.mode != MODE_GHOST:
                    self.score += self._fruit.points
                    self.sound.play("fruit")
                self._fruit = None
            elif self._fruit.timer <= 0:
                self._fruit = None

        # Update Ghosts
        hunter_ghost = next((g for g in self.ghosts if g.personality == "hunter"), None)
        for g in self.ghosts:
            if g.release_timer > 0:
                g.release_timer = max(0.0, g.release_timer - dt)
                continue
            if g.frightened_timer > 0:
                g.frightened_timer = max(0.0, g.frightened_timer - dt)
            if g.phase_burst_timer > 0:
                g.phase_burst_timer = max(0.0, g.phase_burst_timer - dt)

            in_house = (g.col, g.row) in self.maze.ghost_house or (g.col, g.row) in self.maze.gates
            if g.eaten and (g.col, g.row) == (13, 14):
                g.eaten = False
                g.frightened_timer = 0.0

            if not g.is_player:
                cx, cy = g.tile_center(g.col, g.row)
                if abs(g.px - cx) <= 2.2 and abs(g.py - cy) <= 2.2:
                    g.next_direction = choose_ghost_direction(
                        g, self.pacman, self.maze, self._mode_phase, hunter_ghost=hunter_ghost
                    )
            prev_gx, prev_gy = g.px, g.py
            g.step_move(self.maze, dt, speed_mult=g.effective_speed_mult(self.level, in_house=in_house))
            if g.is_player and (abs(g.px - prev_gx) + abs(g.py - prev_gy)) > 0.05:
                player_moved = True

        self.sound.set_moving(player_moved)

        # Periodic closeness taunt
        focus_g = self._player_ghost() if self.mode == MODE_GHOST else hunter_ghost
        if focus_g and not focus_g.is_frightened:
            dist_sq = (focus_g.col - self.pacman.col) ** 2 + (focus_g.row - self.pacman.row) ** 2
            if dist_sq <= 16:
                self._push_event_dialogue(
                    focus_g.personality,
                    "near_pacman",
                    f"Distance to Pac-Man is {int(math.sqrt(dist_sq))} tiles.",
                    cooldown=6.5,
                )

        # Collisions between Pac-Man and Ghosts
        self._handle_collisions()

        # Check level clear
        if self.maze.remaining_pellets() == 0 and not self.game_over:
            if self.mode == MODE_GHOST:
                # AI Pac-Man cleared the maze -> Ghost player loses
                self.outcome = "loss"
                self._finish_match()
            else:
                self.sound.play("win")
                self.score += LEVEL_CLEAR_BONUS
                self.level += 1
                self._load_level(self.level)

    def _handle_collisions(self) -> None:
        hit_dist = TILE_SIZE * 0.72
        for g in self.ghosts:
            if g.eaten or g.release_timer > 0:
                continue
            dx = g.px - self.pacman.px
            dy = g.py - self.pacman.py
            if dx * dx + dy * dy <= hit_dist * hit_dist:
                if g.frightened_timer > 0.0:
                    # Pac-Man can only eat ghosts while frightened_timer > 0
                    g.eaten = True
                    g.frightened_timer = 0.0
                    self.pacman.eat_combo += 1
                    pts = GHOST_EAT_BASE_SCORE * (2 ** (self.pacman.eat_combo - 1))
                    if self.mode != MODE_GHOST:
                        self.score += pts
                        self.ghosts_eaten += 1
                    self.sound.play("eat_ghost")
                    self._push_event_dialogue(g.personality, "ghost_eaten", "Ghost was eaten by powered-up Pac-Man!", cooldown=2.0)
                    return
                else:
                    # Whenever frightened_timer == 0, ghosts always defeat Pac-Man (3 lives total)
                    self.lives -= 1
                    if self.mode == MODE_GHOST:
                        self.pacman_caught += 1
                        self.score += GHOST_MODE_CAPTURE_SCORE if g.is_player else GHOST_MODE_ASSIST_SCORE
                        self.sound.play("win" if self.lives <= 0 else "eat_ghost")
                        self._push_event_dialogue(
                            self.player_ghost_personality,
                            "pacman_caught",
                            f"Pac-Man caught! Remaining Pac-Man lives: {self.lives}",
                            cooldown=1.0,
                        )
                        if self.lives <= 0:
                            self.score += LEVEL_CLEAR_BONUS
                            self.outcome = "win"
                            self._finish_match()
                        else:
                            self._reset_positions()
                        return
                    else:
                        self.sound.play("death")
                        self._push_event_dialogue(g.personality, "pacman_caught", f"Caught Pac-Man! Lives left: {self.lives}", cooldown=1.5)
                        if self.lives <= 0:
                            self.outcome = "win" if self.level >= 2 else "loss"
                            self._finish_match()
                        else:
                            self._reset_positions()
                        return

    def _finish_match(self) -> None:
        self.game_over = True
        user = self.menu.active_user
        _, self._unlocked_achievements = record_match(
            user_id=user["id"] if user else None,
            mode=self.mode,
            score=self.score,
            level_reached=self.level,
            survival_seconds=self.survival_seconds,
            pellets_eaten=self.pellets_eaten,
            ghosts_eaten=self.ghosts_eaten,
            pacman_caught=self.pacman_caught,
            ghost_personality=self.player_ghost_personality if self.mode == MODE_GHOST else None,
            outcome=self.outcome,
            guest_name="Guest",
        )

    def _run_game_over_overlay(self) -> str:
        btn_retry = ArcadeButton(pygame.Rect(MAZE_WIDTH // 2 - 150, 440, 300, 52), "PLAY AGAIN", (255, 194, 56), (255, 232, 130))
        btn_menu = ArcadeButton(pygame.Rect(MAZE_WIDTH // 2 - 150, 510, 300, 52), "MAIN MENU", (62, 168, 255), (150, 218, 255))

        while True:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            self._tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "quit"
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return "menu"
                    if event.key == pygame.K_RETURN:
                        return "retry"
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_retry.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return "retry"
                    if btn_menu.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return "menu"

            self._render()
            overlay = pygame.Surface((MAZE_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((6, 8, 18, 200))
            self.screen.blit(overlay, (0, 0))

            card = pygame.Rect(MAZE_WIDTH // 2 - 210, 175, 420, 420)
            pygame.draw.rect(self.screen, self.theme["panel_bg"], card, border_radius=18)
            pygame.draw.rect(self.screen, self.theme["accent"], card, width=3, border_radius=18)

            hdr = "VICTORY!" if self.outcome == "win" else "GAME OVER"
            hdr_c = (110, 245, 165) if self.outcome == "win" else (255, 95, 115)
            h_s = self.font_lg.render(hdr, True, hdr_c)
            self.screen.blit(h_s, h_s.get_rect(center=(card.centerx, card.top + 48)))

            stats_lines = [
                f"Mode: {MODE_LABELS.get(self.mode, self.mode)}",
                f"Final Score: {self.score}",
                f"Level Reached: {self.level}",
                f"Time: {int(self.survival_seconds)}s",
            ]
            for i, line in enumerate(stats_lines):
                s = self.font_md.render(line, True, self.theme["text"])
                self.screen.blit(s, s.get_rect(center=(card.centerx, card.top + 112 + i * 32)))

            if getattr(self, "_unlocked_achievements", None):
                ach_title = ", ".join(a["title"] for a in self._unlocked_achievements[:2])
                ach_s = self.font_sm.render(f"Unlocked: {ach_title}", True, (255, 220, 95))
                self.screen.blit(ach_s, ach_s.get_rect(center=(card.centerx, card.top + 245)))

            btn_retry.draw(self.screen, self.font_md, None, btn_retry.rect.collidepoint(mouse_pos), self._tick)
            btn_menu.draw(self.screen, self.font_md, None, btn_menu.rect.collidepoint(mouse_pos), self._tick)
            pygame.display.flip()

    def _render(self) -> None:
        self.screen.fill(self.theme["bg"])
        self._draw_top_hud()
        self._draw_maze()
        self._draw_entities()
        self._draw_side_panel()

        if self.banner_timer > 0 and not self.game_over:
            b_surf = self.font_lg.render(self.banner_text, True, (255, 224, 72))
            bg_rect = b_surf.get_rect(center=(MAZE_WIDTH // 2, HUD_TOP_HEIGHT + 13 * TILE_SIZE + 12)).inflate(30, 14)
            pygame.draw.rect(self.screen, (10, 14, 30), bg_rect, border_radius=10)
            pygame.draw.rect(self.screen, self.theme["accent"], bg_rect, width=2, border_radius=10)
            self.screen.blit(b_surf, b_surf.get_rect(center=bg_rect.center))

        if self.paused and not self.game_over:
            overlay = pygame.Surface((MAZE_WIDTH, WINDOW_HEIGHT - HUD_TOP_HEIGHT), pygame.SRCALPHA)
            overlay.fill((8, 10, 24, 190))
            self.screen.blit(overlay, (0, HUD_TOP_HEIGHT))
            ps = self.font_lg.render("PAUSED (P / ESC)", True, self.theme["accent"])
            self.screen.blit(ps, ps.get_rect(center=(MAZE_WIDTH // 2, WINDOW_HEIGHT // 2 - 66)))
            mpos = pygame.mouse.get_pos()
            self.btn_resume_pause.draw(self.screen, self.font_md, None, self.btn_resume_pause.rect.collidepoint(mpos), self._tick)
            self.btn_exit_pause.draw(self.screen, self.font_md, None, self.btn_exit_pause.rect.collidepoint(mpos), self._tick)

    def _frightened_remaining(self) -> float:
        return max([self.pacman.power_timer] + [g.frightened_timer for g in self.ghosts if not g.eaten])

    def _draw_top_hud(self) -> None:
        pygame.draw.rect(self.screen, self.theme["panel_bg"], (0, 0, MAZE_WIDTH, HUD_TOP_HEIGHT))
        pygame.draw.line(self.screen, self.theme["panel_border"], (0, HUD_TOP_HEIGHT - 1), (MAZE_WIDTH, HUD_TOP_HEIGHT - 1), 2)

        mins = int(self.survival_seconds) // 60
        secs = int(self.survival_seconds) % 60
        hud_items = [
            (f"SCORE {self.score:05d}", self.theme["accent"], 14),
            (f"LVL {self.level}", self.theme["text"], 172),
            (f"TIME {mins:02d}:{secs:02d}", self.theme["text"], 264),
            (f"{'PAC LIVES' if self.mode == MODE_GHOST else 'LIVES'}: {self.lives}", (255, 130, 150) if self.mode == MODE_GHOST else self.theme["pacman"], 404),
        ]
        for txt, col, x in hud_items:
            self.screen.blit(self.font_hud.render(txt, True, col), (x, 16))

        fright_left = self._frightened_remaining()
        if fright_left > 0.0:
            secs_left = max(1, math.ceil(fright_left))
            pulse_red = int(175 + 75 * abs(math.sin(self._tick * 8)))
            badge_rect = pygame.Rect(MAZE_WIDTH - 122, 11, 110, 34)
            pygame.draw.rect(self.screen, (110, 18, 32), badge_rect, border_radius=8)
            pygame.draw.rect(self.screen, (pulse_red, 95, 115), badge_rect, width=2, border_radius=8)
            lbl = self.font_sm.render(f"FRIGHT {secs_left}s", True, (255, 232, 120))
            self.screen.blit(lbl, lbl.get_rect(center=badge_rect.center))

    def _draw_rounded_contour(
        self,
        tile_set: set[tuple[int, int]],
        membership: set[tuple[int, int]],
        ox: int,
        oy: int,
        pad: int,
        radius: int,
        color: tuple[int, int, int],
        width: int = 3,
    ) -> None:
        """Trace only exterior boundary between wall tiles and open paths with quarter-circle arcs."""
        t = TILE_SIZE
        span = pad + radius
        arc_d = radius * 2
        con_d = pad * 2

        for c, r in tile_set:
            x = ox + c * t
            y = oy + r * t

            has_n = (c, r - 1) in membership
            has_s = (c, r + 1) in membership
            has_w = (c - 1, r) in membership
            has_e = (c + 1, r) in membership
            has_nw = (c - 1, r - 1) in membership
            has_ne = (c + 1, r - 1) in membership
            has_sw = (c - 1, r + 1) in membership
            has_se = (c + 1, r + 1) in membership

            x0 = x + (span if not has_w else 0)
            x1 = x + t - (span if not has_e else 0)
            y0 = y + (span if not has_n else 0)
            y1 = y + t - (span if not has_s else 0)

            if not has_n and x1 > x0:
                pygame.draw.line(self.screen, color, (x0, y + pad), (x1, y + pad), width)
            if not has_s and x1 > x0:
                pygame.draw.line(self.screen, color, (x0, y + t - 1 - pad), (x1, y + t - 1 - pad), width)
            if not has_w and y1 > y0:
                pygame.draw.line(self.screen, color, (x + pad, y0), (x + pad, y1), width)
            if not has_e and y1 > y0:
                pygame.draw.line(self.screen, color, (x + t - 1 - pad, y0), (x + t - 1 - pad, y1), width)

            # Convex outer corners
            if not has_n and not has_w:
                pygame.draw.arc(self.screen, color, (x + pad, y + pad, arc_d, arc_d), math.pi / 2, math.pi, width)
            if not has_n and not has_e:
                pygame.draw.arc(self.screen, color, (x + t - pad - arc_d, y + pad, arc_d, arc_d), 0, math.pi / 2, width)
            if not has_s and not has_w:
                pygame.draw.arc(self.screen, color, (x + pad, y + t - pad - arc_d, arc_d, arc_d), math.pi, 1.5 * math.pi, width)
            if not has_s and not has_e:
                pygame.draw.arc(self.screen, color, (x + t - pad - arc_d, y + t - pad - arc_d, arc_d, arc_d), 1.5 * math.pi, 2 * math.pi, width)

            # Concave inner T/L-junction corners
            if has_n and has_w and not has_nw:
                pygame.draw.arc(self.screen, color, (x - pad, y - pad, con_d, con_d), 1.5 * math.pi, 2 * math.pi, width)
            if has_n and has_e and not has_ne:
                pygame.draw.arc(self.screen, color, (x + t - pad, y - pad, con_d, con_d), math.pi, 1.5 * math.pi, width)
            if has_s and has_w and not has_sw:
                pygame.draw.arc(self.screen, color, (x - pad, y + t - pad, con_d, con_d), 0, math.pi / 2, width)
            if has_s and has_e and not has_se:
                pygame.draw.arc(self.screen, color, (x + t - pad, y + t - pad, con_d, con_d), math.pi / 2, math.pi, width)

    def _ghost_color(self, personality: str) -> tuple[int, int, int]:
        theme_ghosts = self.theme.get("ghost_colors", {})
        if personality in theme_ghosts:
            return theme_ghosts[personality]
        return GHOST_PERSONALITIES[personality]["color"]

    def _draw_maze(self) -> None:
        ox, oy = 0, HUD_TOP_HEIGHT
        # Solid black (#000000) maze playfield & wall interiors (zero internal grid lines)
        pygame.draw.rect(self.screen, (0, 0, 0), (ox, oy, MAZE_WIDTH, MAZE_ROWS * TILE_SIZE))

        walls = self.maze.walls
        neon_blue = self.theme["wall"]
        outer_blue = (
            max(16, (neon_blue[0] * 3) // 4),
            max(16, (neon_blue[1] * 3) // 4),
            max(40, (neon_blue[2] * 3) // 4),
        )
        gate_c = self.theme["gate"]

        ghost_house_walls = {(c, r) for (c, r) in walls if 10 <= c <= 17 and 12 <= r <= 16}
        island_walls = walls - ghost_house_walls

        # 1. Single 3px rounded-tube neon-blue stroke for all maze walls (sole outer map edge)
        self._draw_rounded_contour(island_walls, walls, ox, oy, pad=6, radius=6, color=neon_blue, width=3)

        # 2. Central Ghost House double-line neon-blue border + horizontal pink gate bar
        gx0 = ox + 10 * TILE_SIZE + 2
        gy0 = oy + 12 * TILE_SIZE + 2
        gx1 = ox + 18 * TILE_SIZE - 2
        gy1 = oy + 17 * TILE_SIZE - 2
        gate_x0 = ox + 13 * TILE_SIZE
        gate_x1 = ox + 15 * TILE_SIZE

        # Outer ghost house line (opening cleanly at top gate)
        pygame.draw.lines(
            self.screen,
            neon_blue,
            False,
            [(gate_x0, gy0), (gx0, gy0), (gx0, gy1), (gx1, gy1), (gx1, gy0), (gate_x1, gy0)],
            3,
        )
        # Inner ghost house line
        igx0, igy0, igx1, igy1 = gx0 + 6, gy0 + 6, gx1 - 6, gy1 - 6
        pygame.draw.lines(
            self.screen,
            outer_blue,
            False,
            [(gate_x0, igy0), (igx0, igy0), (igx0, igy1), (igx1, igy1), (igx1, igy0), (gate_x1, igy0)],
            3,
        )
        # Vertical end-caps connecting outer & inner ghost house lines at the gate
        pygame.draw.line(self.screen, neon_blue, (gate_x0, gy0), (gate_x0, igy0), 3)
        pygame.draw.line(self.screen, neon_blue, (gate_x1, gy0), (gate_x1, igy0), 3)

        # Horizontal pink gate bar across the top of the ghost house
        gate_y = oy + 12 * TILE_SIZE + 4
        pygame.draw.rect(self.screen, gate_c, (gate_x0 + 2, gate_y, gate_x1 - gate_x0 - 4, 5), border_radius=2)

        # Brighter, higher-contrast pellets
        for c, r in self.maze.pellets:
            cx = ox + c * TILE_SIZE + TILE_SIZE // 2
            cy = oy + r * TILE_SIZE + TILE_SIZE // 2
            pygame.draw.circle(self.screen, self.theme["pellet"], (cx, cy), 4)
            pygame.draw.circle(self.screen, (255, 252, 230), (cx, cy), 2)

        # Unmissable pulsing 4-corner Power Pellets (radius 8-9px with bright white/gold glow)
        pulse_wave = 0.5 + 0.5 * math.sin(self._tick * 6.5)
        power_r = 8 if pulse_wave < 0.5 else 9
        glow_r = power_r + 3
        for c, r in self.maze.power_pellets:
            cx = ox + c * TILE_SIZE + TILE_SIZE // 2
            cy = oy + r * TILE_SIZE + TILE_SIZE // 2
            if self.mode == MODE_GHOST and self.player_ghost_personality == "guardian":
                pygame.draw.circle(self.screen, (255, 168, 52), (cx, cy), 14, width=1)
            pygame.draw.circle(self.screen, (255, 224, 110), (cx, cy), glow_r, width=2)
            pygame.draw.circle(self.screen, (255, 210, 58), (cx, cy), power_r)
            pygame.draw.circle(self.screen, (255, 255, 245), (cx, cy), 4)

        if self._fruit:
            fx = ox + self._fruit.col * TILE_SIZE + TILE_SIZE // 2
            fy = oy + self._fruit.row * TILE_SIZE + TILE_SIZE // 2
            pygame.draw.circle(self.screen, self._fruit.color, (fx - 3, fy + 3), 6)
            pygame.draw.circle(self.screen, self._fruit.color, (fx + 4, fy + 4), 5)
            pygame.draw.line(self.screen, (90, 220, 110), (fx - 2, fy - 1), (fx + 1, fy - 7), 2)

        # Strategist radar prediction in Ghost Mode
        if self.mode == MODE_GHOST and self.player_ghost_personality == "strategist":
            dc, dr = DIRECTIONS.get(self.pacman.direction, (0, 0))
            tx = max(1, min(MAZE_COLS - 2, self.pacman.col + dc * 4))
            ty = max(1, min(MAZE_ROWS - 2, self.pacman.row + dr * 4))
            rx = ox + tx * TILE_SIZE + TILE_SIZE // 2
            ry = oy + ty * TILE_SIZE + TILE_SIZE // 2
            pygame.draw.circle(self.screen, self._ghost_color("strategist"), (rx, ry), 10, width=2)

    def _draw_entities(self) -> None:
        ox, oy = 0, HUD_TOP_HEIGHT
        pac_x = int(ox + self.pacman.px)
        pac_y = int(oy + self.pacman.py)
        if self._frightened_remaining() > 0.0:
            aura_r = TILE_SIZE // 2 + 5 + int(2 * abs(math.sin(self._tick * 9)))
            aura_col = (255, 232, 95) if int(self._tick * 10) % 2 == 0 else (90, 235, 255)
            pygame.draw.circle(self.screen, aura_col, (pac_x, pac_y), aura_r, width=3)
            pygame.draw.circle(self.screen, (255, 255, 240), (pac_x, pac_y), TILE_SIZE // 2 + 2, width=1)

        draw_pacman_sprite(
            self.screen,
            pac_x,
            pac_y,
            TILE_SIZE // 2 - 1,
            self.theme["pacman"],
            self.pacman.direction,
            self.pacman.mouth_angle,
        )

        for g in self.ghosts:
            gx = int(ox + g.px)
            gy = int(oy + g.py)
            draw_ghost_sprite(
                self.screen,
                gx,
                gy,
                TILE_SIZE // 2 - 1,
                self._ghost_color(g.personality),
                g.direction,
                frightened=g.is_frightened,
                eaten=g.eaten,
                tick=self._tick,
            )
            if g.is_player:
                pygame.draw.circle(self.screen, (255, 255, 255), (gx, gy), TILE_SIZE // 2 + 3, width=2)

    def _draw_side_panel(self) -> None:
        panel_x = MAZE_WIDTH
        pygame.draw.rect(self.screen, self.theme["panel_bg"], (panel_x, 0, SIDE_PANEL_WIDTH, WINDOW_HEIGHT))
        pygame.draw.line(self.screen, self.theme["panel_border"], (panel_x, 0), (panel_x, WINDOW_HEIGHT), 2)

        x = panel_x + 18
        w = SIDE_PANEL_WIDTH - 36
        user = self.menu.active_user
        player_lbl = user["display_name"] if user else "Guest Player"
        self.screen.blit(self.font_hud.render("PAC-MIND", True, self.theme["accent"]), (x, 16))
        self.screen.blit(self.font_sm.render(f"Player: {player_lbl}", True, self.theme["text"]), (x, 48))
        self.screen.blit(self.font_sm.render(f"Mode: {MODE_LABELS.get(self.mode, self.mode)}", True, self.theme["muted"]), (x, 68))

        # Active Ghost / Personality Showcase Card (2x2 grid prevents clipped names)
        card_y = 96
        card_h = 148
        pygame.draw.rect(self.screen, self.theme["bg"], (x, card_y, w, card_h), border_radius=12)
        pygame.draw.rect(self.screen, self.theme["panel_border"], (x, card_y, w, card_h), width=2, border_radius=12)

        if self.mode == MODE_GHOST:
            info = GHOST_PERSONALITIES[self.player_ghost_personality]
            g_col = self._ghost_color(self.player_ghost_personality)
            draw_ghost_sprite(self.screen, x + 30, card_y + 38, 16, g_col, "RIGHT", tick=self._tick)
            self.screen.blit(self.font_md.render(f"YOU: {info['name'].upper()}", True, g_col), (x + 58, card_y + 18))
            self.screen.blit(self.font_sm.render(info["title"], True, self.theme["accent"]), (x + 58, card_y + 42))
            self._draw_wrapped_text(info["ability"], x + 14, card_y + 78, w - 28, self.theme["text"])
        else:
            self.screen.blit(self.font_md.render("GHOST PERSONALITIES", True, self.theme["accent"]), (x + 14, card_y + 12))
            for idx, p_key in enumerate(GHOST_ORDER):
                info = GHOST_PERSONALITIES[p_key]
                g_col = self._ghost_color(p_key)
                col_i = idx % 2
                row_i = idx // 2
                gx = x + 28 + col_i * 150
                gy = card_y + 62 + row_i * 48
                draw_ghost_sprite(self.screen, gx, gy, 12, g_col, "DOWN", tick=self._tick)
                lbl = self.font_sm.render(info["name"], True, g_col)
                self.screen.blit(lbl, (gx + 20, gy - lbl.get_height() // 2))

        # Ollama AI Ghost Dialogue Feed
        ai_y = 258
        ai_h = 282
        pygame.draw.rect(self.screen, self.theme["bg"], (x, ai_y, w, ai_h), border_radius=12)
        pygame.draw.rect(self.screen, self.theme["panel_border"], (x, ai_y, w, ai_h), width=2, border_radius=12)

        ai_status = "OLLAMA AI DIALOGUE" if self.dialogue_mgr.enabled else "GHOST AI DIALOGUE"
        self.screen.blit(self.font_md.render(ai_status, True, self.theme["accent"]), (x + 14, ai_y + 12))
        pygame.draw.line(self.screen, self.theme["panel_border"], (x + 12, ai_y + 40), (x + w - 12, ai_y + 40), 1)

        cur_y = ai_y + 50
        fright_left = self._frightened_remaining()
        if fright_left > 0.0:
            secs_left = max(1, math.ceil(fright_left))
            warn_rect = pygame.Rect(x + 10, ai_y + 46, w - 20, 28)
            warn_border = (255, 215, 75) if int(self._tick * 8) % 2 == 0 else (255, 80, 105)
            pygame.draw.rect(self.screen, (115, 18, 34), warn_rect, border_radius=7)
            pygame.draw.rect(self.screen, warn_border, warn_rect, width=2, border_radius=7)
            warn_txt = self.font_sm.render(f"FRIGHTENED ({secs_left}s) - AVOID PAC-MAN!", True, (255, 240, 175))
            self.screen.blit(warn_txt, warn_txt.get_rect(center=warn_rect.center))
            cur_y = ai_y + 82
        for p_key, msg, from_ollama in self.dialogue_feed:
            info = GHOST_PERSONALITIES.get(p_key, GHOST_PERSONALITIES["hunter"])
            tag = f"{info['name']} ({'Ollama' if from_ollama else 'AI'}):"
            self.screen.blit(self.font_sm.render(tag, True, info["color"]), (x + 14, cur_y))
            cur_y += 18
            cur_y = self._draw_wrapped_text(msg, x + 14, cur_y, w - 28, self.theme["text"]) + 8
            if cur_y > ai_y + ai_h - 24:
                break

        # Controls Legend + Mid-Game EXIT MATCH button at bottom of sidebar
        ctrl_y = 554
        ctrl_h = 166
        pygame.draw.rect(self.screen, self.theme["bg"], (x, ctrl_y, w, ctrl_h), border_radius=12)
        pygame.draw.rect(self.screen, self.theme["panel_border"], (x, ctrl_y, w, ctrl_h), width=2, border_radius=12)
        self.screen.blit(self.font_md.render("CONTROLS", True, self.theme["accent"]), (x + 14, ctrl_y + 10))
        controls = [
            "Move: Arrow Keys / WASD",
            "Pause: P or ESC",
            "Mute Sound: M",
        ]
        if self.mode == MODE_GHOST and self.player_ghost_personality == "trickster":
            cd = max(0, int(math.ceil(self._trickster_cooldown)))
            controls.append(f"Phase Burst (SPACE): {'READY' if cd == 0 else f'{cd}s'}")
        else:
            controls.append(f"Phase: {self._mode_phase.upper()}")
        controls.append(f"Pellets left: {self.maze.remaining_pellets()}")
        for idx, line in enumerate(controls):
            self.screen.blit(self.font_sm.render(line, True, self.theme["text"]), (x + 14, ctrl_y + 38 + idx * 23))

        self.btn_exit_sidebar.draw(
            self.screen,
            self.font_md,
            None,
            self.btn_exit_sidebar.rect.collidepoint(pygame.mouse.get_pos()),
            self._tick,
        )

    def _draw_wrapped_text(self, text: str, x: int, y: int, max_width: int, color: tuple[int, int, int]) -> int:
        words = text.split()
        line = ""
        cy = y
        for w in words:
            test = f"{line} {w}".strip()
            if self.font_sm.size(test)[0] <= max_width:
                line = test
            else:
                self.screen.blit(self.font_sm.render(line, True, color), (x, cy))
                cy += 17
                line = w
        if line:
            self.screen.blit(self.font_sm.render(line, True, color), (x, cy))
            cy += 17
        return cy


def launch_pygame_app(initial_username: str | None = None, initial_mode: str | None = None, initial_personality: str | None = None) -> None:
    """Initialize Pygame window and run PAC-MIND menu + gameplay loop."""
    from pacmind.database.db import get_user_by_username, init_db

    init_db()
    pygame.init()
    pygame.display.set_caption("PAC-MIND — The maze has two sides. Choose yours.")
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    clock = pygame.time.Clock()

    sound = SoundManager(enabled=True)
    menu = MenuController(screen, sound)
    if initial_username:
        user = get_user_by_username(initial_username)
        if user:
            menu.active_user = user
            sound.enabled = bool(user.get("sound_enabled", 1))

    try:
        pending_launch: dict[str, Any] | None = (
            {"mode": initial_mode, "personality": initial_personality}
            if initial_mode in (MODE_CLASSIC, MODE_GHOST, MODE_QUICK)
            else None
        )
        while True:
            selection = pending_launch or menu.run_main_menu(clock)
            pending_launch = None
            if selection is None:
                break

            while True:
                session = PacMindSession(
                    screen=screen,
                    clock=clock,
                    menu=menu,
                    sound=sound,
                    mode=selection["mode"],
                    player_ghost_personality=selection.get("personality"),
                )
                result = session.run()
                if result == "retry":
                    continue
                if result == "quit":
                    return
                break
    finally:
        pygame.quit()
