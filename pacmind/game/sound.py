"""Procedural retro arcade sound effects synthesized in memory."""

from __future__ import annotations

import numpy as np
import pygame


class SoundManager:
    """Synthesizes lightweight chiptune effects matching the active pygame.mixer format."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.ready = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._sample_rate = 44100
        self._channels = 2
        self._move_channel: pygame.mixer.Channel | None = None
        self._moving_active = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            init_info = pygame.mixer.get_init()
            if init_info:
                self._sample_rate = int(init_info[0])
                self._channels = max(1, int(init_info[2]))
            pygame.mixer.set_reserved(1)
            self._move_channel = pygame.mixer.Channel(0)
            self._build_sounds()
            self.ready = True
        except Exception:
            self.ready = False

    def _to_sound(self, mono_signal: np.ndarray, volume: float) -> pygame.mixer.Sound:
        pcm = (mono_signal * volume * 32767).astype(np.int16)
        if self._channels > 1:
            pcm = np.ascontiguousarray(np.column_stack([pcm] * self._channels))
        return pygame.sndarray.make_sound(pcm)

    def _tone(
        self,
        freq_start: float,
        freq_end: float,
        duration: float,
        volume: float = 0.28,
        wave: str = "square",
    ) -> pygame.mixer.Sound:
        sample_rate = self._sample_rate
        n_samples = max(1, int(sample_rate * duration))
        freqs = np.linspace(freq_start, freq_end, n_samples)
        phase = 2.0 * np.pi * np.cumsum(freqs) / sample_rate

        if wave == "square":
            signal = np.sign(np.sin(phase))
        elif wave == "triangle":
            signal = 2.0 * np.abs(2.0 * ((phase / (2.0 * np.pi)) % 1.0) - 1.0) - 1.0
        else:
            signal = np.sin(phase)

        fade_in = min(n_samples // 10, int(sample_rate * 0.004))
        env = np.linspace(1.0, 0.06, n_samples)
        if fade_in > 0:
            env[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
        return self._to_sound(signal * env, volume)

    def _continuous_tone(self, freq: float = 210.0, volume: float = 0.07) -> pygame.mixer.Sound:
        """Build a seamless, steady linear sine tone with exact integer cycles for click-free looping."""
        sample_rate = self._sample_rate
        n_samples = sample_rate  # 1.0s exact integer cycles when freq is an integer
        t = np.arange(n_samples, dtype=np.float64) / sample_rate
        signal = np.sin(2.0 * np.pi * float(round(freq)) * t)
        return self._to_sound(signal, volume)

    def _build_sounds(self) -> None:
        self.sounds["move_loop"] = self._continuous_tone(freq=210.0, volume=0.065)
        self.sounds["chomp"] = self._tone(480, 480, 0.038, volume=0.11, wave="sine")
        self.sounds["power"] = self._tone(320, 920, 0.25, volume=0.28, wave="square")
        self.sounds["eat_ghost"] = self._tone(520, 1220, 0.18, volume=0.30, wave="square")
        self.sounds["fruit"] = self._tone(660, 1020, 0.16, volume=0.26, wave="triangle")
        self.sounds["death"] = self._tone(580, 110, 0.45, volume=0.32, wave="square")
        self.sounds["win"] = self._tone(440, 1080, 0.35, volume=0.28, wave="triangle")
        self.sounds["click"] = self._tone(780, 1040, 0.038, volume=0.14, wave="sine")

    def set_moving(self, active: bool) -> None:
        """Start or stop the continuous linear movement tone."""
        if not self.ready or self._move_channel is None:
            return
        should_play = bool(active and self.enabled)
        if should_play and not self._moving_active:
            try:
                self._move_channel.play(self.sounds["move_loop"], loops=-1, fade_ms=50)
                self._moving_active = True
            except Exception:
                self._moving_active = False
        elif not should_play and self._moving_active:
            try:
                self._move_channel.fadeout(50)
            except Exception:
                pass
            self._moving_active = False

    def play(self, name: str) -> None:
        if not self.enabled or not self.ready:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass
