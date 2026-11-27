"""Pure-Python Pygame GUI Frontend screens for PAC-MIND following the PPT project design."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import pygame

from frontend.widgets import (
    ArcadeButton,
    NightBackdrop,
    draw_ghost_sprite,
    draw_pacmind_logo,
    draw_pacman_sprite,
)
from pacmind.config import (
    GHOST_ORDER,
    GHOST_PERSONALITIES,
    MODE_CLASSIC,
    MODE_GHOST,
    MODE_LABELS,
    MODE_QUICK,
    THEMES,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from pacmind.database.db import (
    authenticate_user,
    create_user,
    get_leaderboard,
    get_user_achievements,
    get_user_history,
    get_user_stats,
    update_user_settings,
)


class MenuController:
    """Complete Python Pygame GUI frontend: Landing, Ghost Picker, Profile, History, Achievements, Leaderboard, Themes."""

    def __init__(self, screen: pygame.Surface, sound: Any, web_url: str = "http://127.0.0.1:5000") -> None:
        self.screen = screen
        self.sound = sound
        self.web_url = web_url
        self.backdrop = NightBackdrop()

        self.font_title = pygame.font.SysFont("consolas", 64, bold=True)
        self.font_h1 = pygame.font.SysFont("consolas", 32, bold=True)
        self.font_btn = pygame.font.SysFont("consolas", 24, bold=True)
        self.font_md = pygame.font.SysFont("consolas", 18, bold=True)
        self.font_sm = pygame.font.SysFont("consolas", 14)

        self.active_user: dict[str, Any] | None = None
        self.guest_theme = "classic_neon"
        self.guest_ollama = True
        self.guest_sound = True

    def current_theme_key(self) -> str:
        if self.active_user:
            saved = self.active_user.get("preferred_theme", "classic_neon")
            return saved if saved in THEMES else "classic_neon"
        return self.guest_theme if self.guest_theme in THEMES else "classic_neon"

    def current_theme(self) -> dict[str, Any]:
        return THEMES.get(self.current_theme_key(), THEMES["classic_neon"])

    def is_ollama_enabled(self) -> bool:
        if self.active_user:
            return bool(self.active_user.get("ollama_enabled", 1))
        return self.guest_ollama

    def is_sound_enabled(self) -> bool:
        if self.active_user:
            return bool(self.active_user.get("sound_enabled", 1))
        return self.guest_sound

    def run_main_menu(self, clock: pygame.time.Clock) -> dict[str, Any] | None:
        """Landing Page: PLAY CLASSIC, GHOST MODE, QUICK ARCADE + Profile/Leaderboard/Achievements/Themes."""
        tick = 0.0
        parade_x = -80.0

        btn_w, btn_h = 370, 62
        cx = WINDOW_WIDTH // 2 - btn_w // 2
        btn_classic = ArcadeButton(
            pygame.Rect(cx, 310, btn_w, btn_h),
            "PLAY CLASSIC",
            (255, 204, 48),
            (255, 238, 138),
            text_color=(15, 23, 42),
            icon_type="pacman",
        )
        btn_ghost = ArcadeButton(
            pygame.Rect(cx, 390, btn_w, btn_h),
            "GHOST MODE",
            (242, 76, 98),
            (255, 155, 170),
            text_color=(255, 248, 250),
            icon_type="ghost",
        )
        btn_quick = ArcadeButton(
            pygame.Rect(cx, 470, btn_w, btn_h),
            "QUICK ARCADE",
            (62, 168, 255),
            (150, 218, 255),
            text_color=(14, 22, 42),
            icon_type="arcade",
        )

        # Top header bar controls (SIGN OUT / SIGN IN in far right corner beside THEME)
        btn_signout = ArcadeButton(
            pygame.Rect(WINDOW_WIDTH - 116, 9, 98, 32),
            "SIGN OUT",
            (36, 48, 92),
            (110, 150, 235),
            text_color=(240, 246, 255),
        )

        # Centered bottom navigation row with exact 28px bottom padding (800 - 40 - 28 = 732)
        sub_y = WINDOW_HEIGHT - 28 - 40
        sub_w, sub_gap = 158, 16
        row_start = (WINDOW_WIDTH - (5 * sub_w + 4 * sub_gap)) // 2
        btn_account = ArcadeButton(pygame.Rect(row_start + 0 * (sub_w + sub_gap), sub_y, sub_w, 40), "PROFILE", (24, 34, 72), (95, 135, 220), text_color=(235, 244, 255))
        btn_history = ArcadeButton(pygame.Rect(row_start + 1 * (sub_w + sub_gap), sub_y, sub_w, 40), "HISTORY", (24, 34, 72), (95, 135, 220), text_color=(235, 244, 255))
        btn_board = ArcadeButton(pygame.Rect(row_start + 2 * (sub_w + sub_gap), sub_y, sub_w, 40), "LEADERBOARD", (24, 34, 72), (95, 135, 220), text_color=(235, 244, 255))
        btn_ach = ArcadeButton(pygame.Rect(row_start + 3 * (sub_w + sub_gap), sub_y, sub_w, 40), "ACHIEVEMENTS", (24, 34, 72), (95, 135, 220), text_color=(235, 244, 255))
        btn_theme = ArcadeButton(pygame.Rect(row_start + 4 * (sub_w + sub_gap), sub_y, sub_w, 40), "THEMES", (24, 34, 72), (95, 135, 220), text_color=(235, 244, 255))

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            parade_x += 125 * dt
            if parade_x > WINDOW_WIDTH + 240:
                parade_x = -240.0

            mouse_pos = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return None
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_1:
                        self.sound.play("click")
                        if self.run_logged_in_gate(clock):
                            return {"mode": MODE_CLASSIC, "personality": None}
                    if event.key == pygame.K_2:
                        self.sound.play("click")
                        chosen = self.run_ghost_selector(clock)
                        if chosen and self.run_logged_in_gate(clock):
                            return {"mode": MODE_GHOST, "personality": chosen}
                    if event.key == pygame.K_3:
                        self.sound.play("click")
                        if self.run_logged_in_gate(clock):
                            return {"mode": MODE_QUICK, "personality": None}
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_signout.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        self.active_user = None
                        self.run_account_screen(clock)
                    if btn_classic.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        if self.run_logged_in_gate(clock):
                            return {"mode": MODE_CLASSIC, "personality": None}
                    if btn_ghost.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        chosen = self.run_ghost_selector(clock)
                        if chosen and self.run_logged_in_gate(clock):
                            return {"mode": MODE_GHOST, "personality": chosen}
                    if btn_quick.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        if self.run_logged_in_gate(clock):
                            return {"mode": MODE_QUICK, "personality": None}
                    if btn_account.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        self.run_account_screen(clock)
                    if btn_history.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        self.run_history_screen(clock)
                    if btn_board.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        self.run_leaderboard_screen(clock)
                    if btn_ach.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        self.run_achievements_screen(clock)
                    if btn_theme.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        self.run_settings_screen(clock)

            theme = self.current_theme()
            self.backdrop.draw(self.screen, tick, theme, scenic=True)

            # Semi-transparent top header bar
            header_surf = pygame.Surface((WINDOW_WIDTH, 50), pygame.SRCALPHA)
            header_surf.fill((8, 12, 28, 210))
            self.screen.blit(header_surf, (0, 0))
            pygame.draw.line(self.screen, theme["panel_border"], (0, 50), (WINDOW_WIDTH, 50), 2)

            player_name = self.active_user["username"] if self.active_user else "Guest"
            player_lbl = self.font_sm.render(f"PLAYER: {player_name}", True, theme["accent"])
            self.screen.blit(player_lbl, (20, 17))

            theme_badge = self.font_sm.render(f"THEME: {theme['name']}", True, theme["muted"])
            theme_x = btn_signout.rect.left - 16 - theme_badge.get_width()
            self.screen.blit(theme_badge, (theme_x, 17))

            btn_signout.label = "SIGN OUT" if self.active_user else "SIGN IN"
            btn_signout.draw(self.screen, self.font_sm, None, btn_signout.rect.collidepoint(mouse_pos), tick)

            # PAC-MIND Logo + dotted 4-ghost showcase
            draw_pacmind_logo(self.screen, WINDOW_WIDTH // 2, 148, tick)

            for dx in (-165, -142, -119, 119, 142, 165):
                pygame.draw.circle(self.screen, (255, 215, 115), (WINDOW_WIDTH // 2 + dx, 232), 3)

            ghost_x_start = WINDOW_WIDTH // 2 - 72
            for idx, key in enumerate(GHOST_ORDER):
                gx = ghost_x_start + idx * 48
                gy = 232 + int(math.sin(tick * 4 + idx) * 3)
                draw_ghost_sprite(self.screen, gx, gy, 13, GHOST_PERSONALITIES[key]["color"], "RIGHT", tick=tick)

            for btn in (btn_classic, btn_ghost, btn_quick):
                btn.draw(self.screen, self.font_btn, None, btn.rect.collidepoint(mouse_pos), tick)

            for btn in (btn_account, btn_history, btn_board, btn_ach, btn_theme):
                btn.draw(self.screen, self.font_sm, None, btn.rect.collidepoint(mouse_pos), tick)

            pygame.display.flip()

    def _draw_subscreen_backdrop(self, tick: float, theme: dict[str, Any]) -> None:
        """Draw dark overlay behind sub-screens so background graphics never bleed behind cards."""
        self.backdrop.draw(self.screen, tick, theme, scenic=False)
        dim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        dim.fill((5, 8, 20, 195))
        self.screen.blit(dim, (0, 0))

    def run_logged_in_gate(self, clock: pygame.time.Clock) -> bool:
        """Flowchart decision node: Logged in? -> Continue OR Guest Mode -> START GAME."""
        if self.active_user is not None:
            return True

        tick = 0.0
        btn_guest = ArcadeButton(
            pygame.Rect(WINDOW_WIDTH // 2 - 170, 352, 340, 56),
            "CONTINUE IN GUEST MODE",
            (62, 168, 255),
            (150, 218, 255),
            text_color=(14, 22, 42),
        )
        btn_signin = ArcadeButton(
            pygame.Rect(WINDOW_WIDTH // 2 - 170, 428, 340, 56),
            "SIGN IN / REGISTER",
            (255, 194, 56),
            (255, 232, 130),
        )
        btn_back = ArcadeButton(pygame.Rect(30, 24, 110, 38), "BACK", (34, 48, 92), (105, 145, 225), text_color=(235, 244, 255))

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return False
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.sound.play("click")
                        return True
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_back.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return False
                    if btn_guest.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return True
                    if btn_signin.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        self.run_account_screen(clock)
                        if self.active_user is not None:
                            return True

            theme = self.current_theme()
            self._draw_subscreen_backdrop(tick, theme)
            btn_back.draw(self.screen, self.font_sm, None, btn_back.rect.collidepoint(mouse_pos), tick)

            card = pygame.Rect(WINDOW_WIDTH // 2 - 270, 200, 540, 332)
            pygame.draw.rect(self.screen, theme["panel_bg"], card, border_radius=18)
            pygame.draw.rect(self.screen, theme["accent"], card, width=3, border_radius=18)

            hdr = self.font_h1.render("LOGGED IN?", True, theme["accent"])
            self.screen.blit(hdr, hdr.get_rect(center=(card.centerx, card.top + 46)))
            sub_1 = self.font_sm.render("Sign in to save your profile & achievements,", True, theme["muted"])
            sub_2 = self.font_sm.render("or play in Guest Mode.", True, theme["muted"])
            self.screen.blit(sub_1, sub_1.get_rect(center=(card.centerx, card.top + 88)))
            self.screen.blit(sub_2, sub_2.get_rect(center=(card.centerx, card.top + 110)))

            btn_guest.draw(self.screen, self.font_md, None, btn_guest.rect.collidepoint(mouse_pos), tick)
            btn_signin.draw(self.screen, self.font_md, None, btn_signin.rect.collidepoint(mouse_pos), tick)
            pygame.display.flip()

    def run_ghost_selector(self, clock: pygame.time.Clock) -> str | None:
        """Ghost Mode personality selection screen."""
        tick = 0.0
        selected_idx = 0
        card_rects = [
            pygame.Rect(85 + (i % 2) * 435, 165 + (i // 2) * 230, 405, 195)
            for i in range(4)
        ]
        btn_start = ArcadeButton(
            pygame.Rect(WINDOW_WIDTH // 2 - 150, 650, 300, 56),
            "START HUNT",
            (242, 76, 98),
            (255, 165, 178),
            text_color=(255, 248, 250),
            icon_type="ghost",
        )
        btn_back = ArcadeButton(pygame.Rect(30, 24, 110, 38), "BACK", (34, 48, 92), (105, 145, 225), text_color=(235, 244, 255))

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return None
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return None
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.sound.play("click")
                        return GHOST_ORDER[selected_idx]
                    if event.key in (pygame.K_RIGHT, pygame.K_d):
                        selected_idx = (selected_idx + 1) % 4
                    if event.key in (pygame.K_LEFT, pygame.K_a):
                        selected_idx = (selected_idx - 1) % 4
                    if event.key in (pygame.K_DOWN, pygame.K_s):
                        selected_idx = (selected_idx + 2) % 4
                    if event.key in (pygame.K_UP, pygame.K_w):
                        selected_idx = (selected_idx - 2) % 4
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_back.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return None
                    if btn_start.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return GHOST_ORDER[selected_idx]
                    for idx, rect in enumerate(card_rects):
                        if rect.collidepoint(mouse_pos):
                            self.sound.play("click")
                            selected_idx = idx

            theme = self.current_theme()
            self._draw_subscreen_backdrop(tick, theme)

            title = self.font_h1.render("CHOOSE YOUR GHOST PERSONALITY", True, theme["text"])
            self.screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 72)))
            sub = self.font_sm.render("Hunt AI Pac-Man (3 Lives) — Avoid him during Power Mode!", True, theme["muted"])
            self.screen.blit(sub, sub.get_rect(center=(WINDOW_WIDTH // 2, 112)))

            for idx, key in enumerate(GHOST_ORDER):
                info = GHOST_PERSONALITIES[key]
                r = card_rects[idx]
                is_sel = idx == selected_idx
                bg = (28, 38, 78) if is_sel else (18, 24, 52)
                border = info["color"] if is_sel else theme["panel_border"]
                pygame.draw.rect(self.screen, bg, r, border_radius=16)
                pygame.draw.rect(self.screen, border, r, width=4 if is_sel else 2, border_radius=16)

                draw_ghost_sprite(self.screen, r.left + 48, r.top + 52, 22, info["color"], "RIGHT", tick=tick)
                self.screen.blit(self.font_btn.render(info["name"].upper(), True, info["color"]), (r.left + 90, r.top + 26))
                self.screen.blit(self.font_sm.render(info["title"], True, theme["accent"]), (r.left + 90, r.top + 56))
                self._draw_wrapped(info["description"], r.left + 24, r.top + 96, r.width - 48, theme["text"])
                self._draw_wrapped(info["ability"], r.left + 24, r.top + 144, r.width - 48, info["accent"])

            btn_start.draw(self.screen, self.font_btn, None, btn_start.rect.collidepoint(mouse_pos), tick)
            btn_back.draw(self.screen, self.font_sm, None, btn_back.rect.collidepoint(mouse_pos), tick)
            pygame.display.flip()

    def run_account_screen(self, clock: pygame.time.Clock) -> None:
        """Profile, Login/Register, Score Progress Chart, and Match History access."""
        tick = 0.0
        username_buf = ""
        password_buf = ""
        active_field = "username"
        message = ""
        is_error = False

        btn_back = ArcadeButton(pygame.Rect(30, 24, 110, 38), "BACK", (34, 48, 92), (105, 145, 225), text_color=(235, 244, 255))
        btn_login = ArcadeButton(pygame.Rect(290, 440, 195, 48), "SIGN IN", (62, 168, 255), (150, 218, 255))
        btn_register = ArcadeButton(pygame.Rect(520, 440, 195, 48), "REGISTER", (255, 194, 56), (255, 232, 130))
        btn_history = ArcadeButton(pygame.Rect(240, 628, 240, 48), "MATCH HISTORY", (62, 168, 255), (150, 218, 255))
        btn_logout = ArcadeButton(pygame.Rect(520, 628, 240, 48), "SIGN OUT", (220, 72, 95), (255, 155, 170), text_color=(255, 245, 248))

        user_box = pygame.Rect(290, 265, 425, 46)
        pass_box = pygame.Rect(290, 355, 425, 46)

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return
                    if not self.active_user:
                        if event.key == pygame.K_TAB:
                            active_field = "password" if active_field == "username" else "username"
                        elif event.key == pygame.K_BACKSPACE:
                            if active_field == "username":
                                username_buf = username_buf[:-1]
                            else:
                                password_buf = password_buf[:-1]
                        elif event.key == pygame.K_RETURN:
                            user = authenticate_user(username_buf, password_buf)
                            if user:
                                self.active_user = user
                                self.sound.enabled = bool(user.get("sound_enabled", 1))
                                message = f"Welcome back, {user['display_name']}!"
                                is_error = False
                            else:
                                message = "Invalid username or password."
                                is_error = True
                        elif event.unicode and event.unicode.isprintable():
                            if active_field == "username" and len(username_buf) < 20:
                                username_buf += event.unicode
                            elif active_field == "password" and len(password_buf) < 24:
                                password_buf += event.unicode
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_back.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return
                    if self.active_user:
                        if btn_history.rect.collidepoint(mouse_pos):
                            self.sound.play("click")
                            self.run_history_screen(clock)
                        elif btn_logout.rect.collidepoint(mouse_pos):
                            self.sound.play("click")
                            self.active_user = None
                            message = "Signed out."
                            is_error = False
                    else:
                        if user_box.collidepoint(mouse_pos):
                            active_field = "username"
                        elif pass_box.collidepoint(mouse_pos):
                            active_field = "password"
                        elif btn_login.rect.collidepoint(mouse_pos):
                            self.sound.play("click")
                            user = authenticate_user(username_buf, password_buf)
                            if user:
                                self.active_user = user
                                self.sound.enabled = bool(user.get("sound_enabled", 1))
                                message = f"Signed in as {user['display_name']}!"
                                is_error = False
                            else:
                                message = "Invalid username or password."
                                is_error = True
                        elif btn_register.rect.collidepoint(mouse_pos):
                            self.sound.play("click")
                            try:
                                user = create_user(username_buf, password_buf)
                                self.active_user = user
                                message = f"Account created! Signed in as {user['display_name']}."
                                is_error = False
                            except ValueError as exc:
                                message = str(exc)
                                is_error = True

            theme = self.current_theme()
            self._draw_subscreen_backdrop(tick, theme)
            btn_back.draw(self.screen, self.font_sm, None, btn_back.rect.collidepoint(mouse_pos), tick)

            title = self.font_h1.render("USER PROFILE & ACCOUNT", True, theme["text"])
            self.screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 64)))

            if self.active_user:
                stats = get_user_stats(self.active_user["id"])
                card = pygame.Rect(95, 118, 820, 265)
                pygame.draw.rect(self.screen, theme["panel_bg"], card, border_radius=16)
                pygame.draw.rect(self.screen, theme["accent"], card, width=3, border_radius=16)

                lines = [
                    (f"{self.active_user['display_name']} (@{self.active_user['username']})", theme["accent"], self.font_btn),
                    (f"Matches Played: {stats['total_matches']}   |   Wins: {stats['wins']} ({stats['win_rate']}%)", theme["text"], self.font_md),
                    (f"High Score: {stats['high_score']}   |   Avg Score: {stats['avg_score']}   |   Max Level: {stats['max_level']}", theme["text"], self.font_md),
                    (f"Total Survival: {int(stats['total_survival'])}s   |   Achievements: {stats['achievements_unlocked']}/{stats['achievements_total']}", (120, 240, 175), self.font_md),
                ]
                for i, (txt, col, fnt) in enumerate(lines):
                    self.screen.blit(fnt.render(txt, True, col), (card.left + 32, card.top + 28 + i * 52))

                # Native Python Score Progress Graph inside Pygame
                chart_box = pygame.Rect(95, 400, 820, 206)
                pygame.draw.rect(self.screen, theme["panel_bg"], chart_box, border_radius=16)
                pygame.draw.rect(self.screen, theme["panel_border"], chart_box, width=2, border_radius=16)
                self.screen.blit(self.font_md.render("SCORE PROGRESS GRAPH (RECENT MATCHES)", True, theme["accent"]), (chart_box.left + 24, chart_box.top + 12))
                self._draw_score_chart(chart_box, stats["recent_matches"], theme)

                btn_history.draw(self.screen, self.font_md, None, btn_history.rect.collidepoint(mouse_pos), tick)
                btn_logout.draw(self.screen, self.font_md, None, btn_logout.rect.collidepoint(mouse_pos), tick)
            else:
                panel = pygame.Rect(220, 175, 570, 370)
                pygame.draw.rect(self.screen, theme["panel_bg"], panel, border_radius=18)
                pygame.draw.rect(self.screen, theme["panel_border"], panel, width=3, border_radius=18)

                self.screen.blit(self.font_md.render("Username", True, theme["text"]), (290, 236))
                pygame.draw.rect(self.screen, (26, 36, 72), user_box, border_radius=8)
                pygame.draw.rect(self.screen, theme["accent"] if active_field == "username" else theme["panel_border"], user_box, width=2, border_radius=8)
                self.screen.blit(self.font_md.render(username_buf or "enter username...", True, theme["text"] if username_buf else theme["muted"]), (user_box.x + 14, user_box.y + 12))

                self.screen.blit(self.font_md.render("Password", True, theme["text"]), (290, 326))
                pygame.draw.rect(self.screen, (26, 36, 72), pass_box, border_radius=8)
                pygame.draw.rect(self.screen, theme["accent"] if active_field == "password" else theme["panel_border"], pass_box, width=2, border_radius=8)
                masked = "*" * len(password_buf)
                self.screen.blit(self.font_md.render(masked or "enter password...", True, theme["text"] if masked else theme["muted"]), (pass_box.x + 14, pass_box.y + 12))

                btn_login.draw(self.screen, self.font_md, None, btn_login.rect.collidepoint(mouse_pos), tick)
                btn_register.draw(self.screen, self.font_md, None, btn_register.rect.collidepoint(mouse_pos), tick)

            if message:
                msg_c = (255, 115, 130) if is_error else (120, 245, 175)
                ms = self.font_sm.render(message, True, msg_c)
                self.screen.blit(ms, ms.get_rect(center=(WINDOW_WIDTH // 2, 705)))

            pygame.display.flip()

    def _draw_score_chart(self, box: pygame.Rect, recent: list[dict[str, Any]], theme: dict[str, Any]) -> None:
        if not recent:
            empty = self.font_sm.render("Play a match to see your score progress graph.", True, theme["muted"])
            self.screen.blit(empty, empty.get_rect(center=(box.centerx, box.centery + 12)))
            return

        pad_l, pad_r, pad_t, pad_b = 68, 32, 48, 34
        gx0, gy0 = box.left + pad_l, box.top + pad_t
        gw = box.width - pad_l - pad_r
        gh = box.height - pad_t - pad_b
        raw_max = max(100, max(int(m["score"]) for m in recent))
        # Round Y-axis ceiling to a clean multiple of 100
        max_score = ((raw_max + 99) // 100) * 100

        # Horizontal gridlines and Y-axis numeric labels
        grid_color = (
            max(20, theme["panel_border"][0] // 2),
            max(28, theme["panel_border"][1] // 2),
            max(48, theme["panel_border"][2] // 2),
        )
        steps = 3
        for s in range(steps + 1):
            frac = s / steps
            gy = gy0 + gh - int(frac * gh)
            y_val = int(round(frac * max_score))
            pygame.draw.line(self.screen, grid_color, (gx0, gy), (gx0 + gw, gy), 1)
            y_lbl = self.font_sm.render(str(y_val), True, theme["muted"])
            self.screen.blit(y_lbl, (gx0 - y_lbl.get_width() - 8, gy - y_lbl.get_height() // 2))

        # Axes
        pygame.draw.line(self.screen, theme["panel_border"], (gx0, gy0 + gh), (gx0 + gw, gy0 + gh), 2)
        pygame.draw.line(self.screen, theme["panel_border"], (gx0, gy0), (gx0, gy0 + gh), 2)

        pts: list[tuple[int, int]] = []
        n = len(recent)
        for i, m in enumerate(recent):
            px = gx0 + (int((i / max(1, n - 1)) * gw) if n > 1 else gw // 2)
            py = gy0 + gh - int((int(m["score"]) / max_score) * gh)
            pts.append((px, py))

        if len(pts) >= 2:
            pygame.draw.lines(self.screen, (255, 194, 56), False, pts, 3)

        for i, ((px, py), m) in enumerate(zip(pts, recent), start=1):
            # Data-point dot with dark outline and bright core
            pygame.draw.circle(self.screen, theme["bg"], (px, py), 7)
            pygame.draw.circle(self.screen, (56, 217, 255), (px, py), 5)
            pygame.draw.circle(self.screen, (255, 240, 175), (px, py), 2)

            lbl = self.font_sm.render(str(m["score"]), True, theme["text"])
            self.screen.blit(lbl, (px - lbl.get_width() // 2, max(gy0 - 16, py - 21)))

            # X-axis match label
            x_tag = f"M{i}"
            x_lbl = self.font_sm.render(x_tag, True, theme["muted"])
            self.screen.blit(x_lbl, (px - x_lbl.get_width() // 2, gy0 + gh + 8))

    @staticmethod
    def _format_timestamp(raw: Any) -> str:
        text = str(raw or "").strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                dt = datetime.strptime(text[:19], fmt)
                return dt.strftime("%b %d, %H:%M")
            except ValueError:
                continue
        return text[:16]

    def run_history_screen(self, clock: pygame.time.Clock) -> None:
        """In-app Match History table for the logged-in user (or recent Guest matches)."""
        tick = 0.0
        btn_back = ArcadeButton(pygame.Rect(30, 24, 110, 38), "BACK", (34, 48, 92), (105, 145, 225), text_color=(235, 244, 255))
        if self.active_user:
            rows = get_user_history(self.active_user["id"], limit=12)
        else:
            rows = get_leaderboard(timeframe="all", mode="all", limit=12)

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_back.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return

            theme = self.current_theme()
            self._draw_subscreen_backdrop(tick, theme)
            btn_back.draw(self.screen, self.font_sm, None, btn_back.rect.collidepoint(mouse_pos), tick)

            title = self.font_h1.render("MATCH HISTORY", True, theme["text"])
            self.screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 64)))

            panel = pygame.Rect(70, 122, WINDOW_WIDTH - 140, 620)
            pygame.draw.rect(self.screen, theme["panel_bg"], panel, border_radius=16)
            pygame.draw.rect(self.screen, theme["panel_border"], panel, width=2, border_radius=16)

            cols = [
                ("MODE", 104),
                ("GHOST", 248),
                ("SCORE", 374),
                ("LVL", 464),
                ("TIME", 528),
                ("OUTCOME", 614),
                ("DATE", 748),
            ]
            for hdr_txt, cx in cols:
                self.screen.blit(self.font_sm.render(hdr_txt, True, theme["accent"]), (cx, 146))
            pygame.draw.line(self.screen, theme["panel_border"], (96, 174), (WINDOW_WIDTH - 96, 174), 2)

            if not rows:
                empty = self.font_md.render("No match history yet.", True, theme["muted"])
                self.screen.blit(empty, empty.get_rect(center=(WINDOW_WIDTH // 2, 380)))
            else:
                for idx, m in enumerate(rows):
                    ry = 192 + idx * 42
                    mode_lbl = MODE_LABELS.get(m["mode"], m["mode"])
                    ghost_lbl = (m["ghost_personality"] or "-").title()
                    outcome_raw = str(m.get("outcome", "completed")).upper()
                    date_lbl = self._format_timestamp(m.get("played_at"))

                    self.screen.blit(self.font_sm.render(mode_lbl[:14], True, theme["text"]), (104, ry))
                    self.screen.blit(self.font_sm.render(ghost_lbl[:12], True, theme["muted"]), (248, ry))
                    self.screen.blit(self.font_sm.render(str(m["score"]), True, theme["accent"]), (374, ry))
                    self.screen.blit(self.font_sm.render(str(m["level_reached"]), True, theme["text"]), (464, ry))
                    self.screen.blit(self.font_sm.render(f"{int(m['survival_seconds'])}s", True, theme["text"]), (528, ry))

                    # Color-coded WIN / LOSS pill badge
                    if outcome_raw == "WIN":
                        pill_bg, pill_fg = (22, 72, 48), (90, 240, 155)
                    elif outcome_raw == "LOSS":
                        pill_bg, pill_fg = (78, 24, 36), (255, 105, 125)
                    else:
                        pill_bg, pill_fg = (28, 48, 86), (120, 210, 255)
                    pill_rect = pygame.Rect(610, ry - 4, 96, 24)
                    pygame.draw.rect(self.screen, pill_bg, pill_rect, border_radius=6)
                    out_s = self.font_sm.render(outcome_raw, True, pill_fg)
                    self.screen.blit(out_s, out_s.get_rect(center=pill_rect.center))

                    self.screen.blit(self.font_sm.render(date_lbl, True, theme["muted"]), (748, ry))

            pygame.display.flip()

    def run_achievements_screen(self, clock: pygame.time.Clock) -> None:
        """In-app Achievements gallery."""
        tick = 0.0
        btn_back = ArcadeButton(pygame.Rect(30, 24, 110, 38), "BACK", (34, 48, 92), (105, 145, 225), text_color=(235, 244, 255))
        if self.active_user:
            items = get_user_achievements(self.active_user["id"])
        else:
            from pacmind.database.achievements import ACHIEVEMENTS

            items = [
                {
                    "title": a.title,
                    "description": a.description,
                    "category": a.category,
                    "unlocked": False,
                }
                for a in ACHIEVEMENTS
            ]

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_back.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return

            theme = self.current_theme()
            self._draw_subscreen_backdrop(tick, theme)
            btn_back.draw(self.screen, self.font_sm, None, btn_back.rect.collidepoint(mouse_pos), tick)

            unlocked_n = sum(1 for a in items if a["unlocked"])
            title = self.font_h1.render(f"ACHIEVEMENTS ({unlocked_n}/{len(items)})", True, theme["text"])
            self.screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 62)))

            if not self.active_user:
                note = self.font_sm.render("Sign in via PROFILE to unlock and save achievements.", True, theme["accent"])
                self.screen.blit(note, note.get_rect(center=(WINDOW_WIDTH // 2, 98)))

            for idx, ach in enumerate(items[:12]):
                col_i = idx % 3
                row_i = idx // 3
                r = pygame.Rect(65 + col_i * 305, 130 + row_i * 155, 285, 136)
                unlocked = ach["unlocked"]
                pygame.draw.rect(self.screen, theme["panel_bg"], r, border_radius=12)
                pygame.draw.rect(self.screen, theme["accent"] if unlocked else theme["panel_border"], r, width=3 if unlocked else 1, border_radius=12)
                badge_txt = "UNLOCKED" if unlocked else ach["category"].upper()
                badge_col = (120, 245, 175) if unlocked else theme["muted"]
                self.screen.blit(self.font_sm.render(badge_txt, True, badge_col), (r.left + 14, r.top + 12))
                self.screen.blit(self.font_md.render(ach["title"], True, theme["text"] if unlocked else theme["muted"]), (r.left + 14, r.top + 36))
                self._draw_wrapped(ach["description"], r.left + 14, r.top + 68, r.width - 28, theme["muted"])

            pygame.display.flip()

    def run_leaderboard_screen(self, clock: pygame.time.Clock) -> None:
        """Leaderboard viewer with Weekly / Monthly / All-Time and Mode filters."""
        tick = 0.0
        timeframe = "all"
        btn_back = ArcadeButton(pygame.Rect(30, 24, 110, 38), "BACK", (34, 48, 92), (105, 145, 225), text_color=(235, 244, 255))
        tabs = [
            ("all", ArcadeButton(pygame.Rect(270, 110, 145, 40), "ALL TIME", (38, 56, 110), (110, 160, 245), text_color=(240, 246, 255))),
            ("monthly", ArcadeButton(pygame.Rect(435, 110, 145, 40), "MONTHLY", (38, 56, 110), (110, 160, 245), text_color=(240, 246, 255))),
            ("weekly", ArcadeButton(pygame.Rect(600, 110, 145, 40), "WEEKLY", (38, 56, 110), (110, 160, 245), text_color=(240, 246, 255))),
        ]

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_back.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return
                    for tf_key, btn in tabs:
                        if btn.rect.collidepoint(mouse_pos):
                            self.sound.play("click")
                            timeframe = tf_key

            theme = self.current_theme()
            self._draw_subscreen_backdrop(tick, theme)
            btn_back.draw(self.screen, self.font_sm, None, btn_back.rect.collidepoint(mouse_pos), tick)

            title = self.font_h1.render("GLOBAL LEADERBOARD", True, theme["text"])
            self.screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 62)))

            for tf_key, btn in tabs:
                btn.bg_color = (255, 194, 56) if timeframe == tf_key else (34, 48, 92)
                btn.text_color = (18, 22, 38) if timeframe == tf_key else (235, 244, 255)
                btn.draw(self.screen, self.font_sm, None, btn.rect.collidepoint(mouse_pos), tick)

            panel = pygame.Rect(90, 170, WINDOW_WIDTH - 180, 560)
            pygame.draw.rect(self.screen, theme["panel_bg"], panel, border_radius=16)
            pygame.draw.rect(self.screen, theme["panel_border"], panel, width=2, border_radius=16)

            rows = get_leaderboard(timeframe=timeframe, mode="all", limit=12)
            cols = [
                ("#", 122),
                ("PLAYER", 176),
                ("MODE", 388),
                ("SCORE", 558),
                ("LVL", 678),
                ("TIME", 768),
            ]
            for hdr_txt, cx in cols:
                self.screen.blit(self.font_md.render(hdr_txt, True, theme["accent"]), (cx, 194))
            pygame.draw.line(self.screen, theme["panel_border"], (120, 226), (WINDOW_WIDTH - 120, 226), 2)

            if not rows:
                empty = self.font_md.render("No matches recorded yet. Play a game to claim #1!", True, theme["muted"])
                self.screen.blit(empty, empty.get_rect(center=(WINDOW_WIDTH // 2, 390)))
            else:
                for idx, row in enumerate(rows):
                    ry = 244 + idx * 38
                    mode_lbl = MODE_LABELS.get(row["mode"], row["mode"])
                    if row["ghost_personality"]:
                        mode_lbl = f"Ghost:{row['ghost_personality'][:5]}"
                    col = (255, 215, 85) if idx == 0 else theme["text"]
                    self.screen.blit(self.font_sm.render(str(idx + 1), True, col), (122, ry))
                    self.screen.blit(self.font_sm.render(str(row["player_name"])[:16], True, col), (176, ry))
                    self.screen.blit(self.font_sm.render(mode_lbl[:14], True, col), (388, ry))
                    self.screen.blit(self.font_sm.render(str(row["score"]), True, col), (558, ry))
                    self.screen.blit(self.font_sm.render(str(row["level_reached"]), True, col), (678, ry))
                    self.screen.blit(self.font_sm.render(f"{int(row['survival_seconds'])}s", True, col), (768, ry))

            pygame.display.flip()

    def run_settings_screen(self, clock: pygame.time.Clock) -> None:
        """Visual Themes, Sound, and Ollama AI settings screen."""
        tick = 0.0
        btn_back = ArcadeButton(pygame.Rect(30, 24, 110, 38), "BACK", (34, 48, 92), (105, 145, 225), text_color=(235, 244, 255))
        theme_keys = list(THEMES.keys())
        theme_rects = [pygame.Rect(150 + (i % 2) * 365, 185 + (i // 2) * 145, 340, 120) for i in range(len(theme_keys))]

        btn_ollama = ArcadeButton(pygame.Rect(210, 520, 275, 54), "", (34, 48, 92), (105, 145, 225), text_color=(240, 248, 255))
        btn_sound = ArcadeButton(pygame.Rect(525, 520, 275, 54), "", (34, 48, 92), (105, 145, 225), text_color=(240, 248, 255))

        while True:
            dt = clock.tick(60) / 1000.0
            tick += dt
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_back.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        return
                    for idx, r in enumerate(theme_rects):
                        if r.collidepoint(mouse_pos):
                            self.sound.play("click")
                            chosen_key = theme_keys[idx]
                            if self.active_user:
                                self.active_user = update_user_settings(self.active_user["id"], preferred_theme=chosen_key)
                            else:
                                self.guest_theme = chosen_key
                    if btn_ollama.rect.collidepoint(mouse_pos):
                        self.sound.play("click")
                        new_val = not self.is_ollama_enabled()
                        if self.active_user:
                            self.active_user = update_user_settings(self.active_user["id"], ollama_enabled=new_val)
                        else:
                            self.guest_ollama = new_val
                    if btn_sound.rect.collidepoint(mouse_pos):
                        new_val = not self.is_sound_enabled()
                        self.sound.enabled = new_val
                        self.sound.play("click")
                        if self.active_user:
                            self.active_user = update_user_settings(self.active_user["id"], sound_enabled=new_val)
                        else:
                            self.guest_sound = new_val

            theme = self.current_theme()
            self._draw_subscreen_backdrop(tick, theme)
            btn_back.draw(self.screen, self.font_sm, None, btn_back.rect.collidepoint(mouse_pos), tick)

            title = self.font_h1.render("VISUAL THEMES & SETTINGS", True, theme["text"])
            self.screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 74)))

            active_k = self.current_theme_key()
            for idx, k in enumerate(theme_keys):
                t_info = THEMES[k]
                r = theme_rects[idx]
                is_active = k == active_k
                pygame.draw.rect(self.screen, t_info["panel_bg"], r, border_radius=14)
                pygame.draw.rect(self.screen, t_info["accent"] if is_active else t_info["panel_border"], r, width=4 if is_active else 2, border_radius=14)

                pygame.draw.circle(self.screen, t_info["wall"], (r.left + 38, r.centery), 14)
                pygame.draw.circle(self.screen, t_info["pacman"], (r.left + 72, r.centery), 12)
                pygame.draw.circle(self.screen, t_info["accent"], (r.left + 102, r.centery), 10)

                self.screen.blit(self.font_md.render(t_info["name"], True, t_info["text"]), (r.left + 132, r.top + 32))
                if is_active:
                    self.screen.blit(self.font_sm.render("ACTIVE", True, t_info["accent"]), (r.left + 132, r.top + 66))

            btn_ollama.label = f"OLLAMA AI: {'ON' if self.is_ollama_enabled() else 'OFF'}"
            btn_sound.label = f"ARCADE SOUND: {'ON' if self.is_sound_enabled() else 'OFF'}"
            btn_ollama.draw(self.screen, self.font_md, None, btn_ollama.rect.collidepoint(mouse_pos), tick)
            btn_sound.draw(self.screen, self.font_md, None, btn_sound.rect.collidepoint(mouse_pos), tick)

            hint = self.font_sm.render("Settings sync automatically with your profile & web portal.", True, theme["muted"])
            self.screen.blit(hint, hint.get_rect(center=(WINDOW_WIDTH // 2, 620)))
            pygame.display.flip()

    def _draw_wrapped(self, text: str, x: int, y: int, max_width: int, color: tuple[int, int, int]) -> None:
        words = text.split()
        line = ""
        cy = y
        for w in words:
            test = f"{line} {w}".strip()
            if self.font_sm.size(test)[0] <= max_width:
                line = test
            else:
                self.screen.blit(self.font_sm.render(line, True, color), (x, cy))
                cy += 20
                line = w
        if line:
            self.screen.blit(self.font_sm.render(line, True, color), (x, cy))
