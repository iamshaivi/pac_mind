"""Non-blocking Ollama AI dialogue layer with personality-driven fallback reactions."""

from __future__ import annotations

import queue
import random
import threading
import time
from typing import Callable

import requests

from pacmind.config import DEFAULT_OLLAMA_MODEL, GHOST_PERSONALITIES, OLLAMA_URL

FALLBACK_LINES: dict[str, dict[str, list[str]]] = {
    "hunter": {
        "match_start": [
            "No hiding in these corridors, Pac-Man. The hunt starts now!",
            "Locking onto your scent. Nowhere to run!",
        ],
        "near_pacman": [
            "I'm right behind you! One wrong turn and you're mine!",
            "You can't outrun pure speed forever!",
        ],
        "power_pellet": [
            "Tch! Enjoy that glowing crutch while it lasts!",
            "Backing off for five seconds... then I'm coming right back!",
        ],
        "pacman_caught": [
            "Gotcha! Never step into my lane again!",
            "Target eliminated. Who's the apex predator now?",
        ],
        "ghost_eaten": [
            "Lucky bite! Wait till I respawn!",
            "You got me once — won't happen twice!",
        ],
        "classic_taunt": [
            "Every pellet you eat brings me closer to your shadow!",
            "Keep running, yellow circle. I never tire!",
        ],
    },
    "strategist": {
        "match_start": [
            "Calculating all 28-by-31 intersections. Escape probability: 4.2%.",
            "I don't chase where you are — I wait where you're going.",
        ],
        "near_pacman": [
            "Two exits blocked. Your next turn is already solved.",
            "Intercept vector aligned. Checkmate in three tiles.",
        ],
        "power_pellet": [
            "Power pellet consumed. Switching to evasive perimeter.",
            "Temporary advantage noted. Recalculating safe distance.",
        ],
        "pacman_caught": [
            "Prediction confirmed. You walked straight into the trap.",
            "Tactical interception complete.",
        ],
        "ghost_eaten": [
            "An unexpected variable. Adjusting predictive model.",
            "Minor setback. Returning to command center.",
        ],
        "classic_taunt": [
            "Your turning pattern is remarkably predictable.",
            "Cutting off your upper escape corridor now.",
        ],
    },
    "trickster": {
        "match_start": [
            "Peek-a-boo! Left? Right? Even I don't know yet!",
            "Time to turn this maze into a funhouse!",
        ],
        "near_pacman": [
            "Surprise! Bet you didn't check THAT corner!",
            "Ooh, so close! Did I make you flinch?",
        ],
        "power_pellet": [
            "Whoa, shiny! Catch me if you can, glowing Pac-Man!",
            "Abort! Abort! Turning blue was NOT in my outfit plan!",
        ],
        "pacman_caught": [
            "Boop! Gotcha with the classic fake-out!",
            "Haha! You looked left while I came from right!",
        ],
        "ghost_eaten": [
            "Okay, okay, fair chomp! See you in 3... 2...",
            "Wait, my pixels! Catching a ride back to the ghost house!",
        ],
        "classic_taunt": [
            "Warp tunnel roulette! Guess which side I'll pop out of!",
            "Watch out behind you... or maybe in front!",
        ],
    },
    "guardian": {
        "match_start": [
            "The corridors are under my watch. Tread carefully.",
            "Guarding the vital junctions. None shall pass unchecked.",
        ],
        "near_pacman": [
            "You've entered a restricted sector. Stand down!",
            "Closing the gate on your escape route.",
        ],
        "power_pellet": [
            "You breached a power ward. Holding the line until it fades.",
            "A true guardian endures the storm and strikes after.",
        ],
        "pacman_caught": [
            "Order restored to the maze. Perimeter secure.",
            "Intruder apprehended at the junction.",
        ],
        "ghost_eaten": [
            "The ward broke, yet my watch continues.",
            "Returning to post. This maze remains ours.",
        ],
        "classic_taunt": [
            "Protect the power pellets. Deny the corners.",
            "Patience wins the maze, not haste.",
        ],
    },
}


class OllamaDialogueManager:
    """Asynchronous Ollama client that produces ghost dialogue without blocking gameplay."""

    def __init__(
        self,
        enabled: bool = True,
        model: str = DEFAULT_OLLAMA_MODEL,
        base_url: str = OLLAMA_URL,
    ) -> None:
        self.enabled = enabled
        self.model = model
        self.base_url = base_url.rstrip("/")
        self._req_queue: queue.Queue[tuple[str, str, str, Callable[[str, str, bool], None]]] = queue.Queue(maxsize=4)
        self._stop_event = threading.Event()
        self._last_request_ts = 0.0
        self._ollama_available: bool | None = None
        self._worker = threading.Thread(target=self._run_loop, daemon=True)
        self._worker.start()

    def stop(self) -> None:
        self._stop_event.set()

    def trigger_reaction(
        self,
        personality: str,
        event_type: str,
        context_summary: str,
        callback: Callable[[str, str, bool], None],
        cooldown: float = 4.5,
    ) -> None:
        """Queue an AI reaction (or immediately supply a fallback line if throttled/disabled)."""
        now = time.monotonic()
        if now - self._last_request_ts < cooldown and event_type not in ("match_start", "pacman_caught"):
            return
        self._last_request_ts = now

        if not self.enabled:
            callback(personality, self.fallback_line(personality, event_type), False)
            return

        # Drop stale queued items if busy so dialogue stays timely
        if self._req_queue.full():
            try:
                self._req_queue.get_nowait()
            except queue.Empty:
                pass
        self._req_queue.put((personality, event_type, context_summary, callback))

    @staticmethod
    def fallback_line(personality: str, event_type: str) -> str:
        bank = FALLBACK_LINES.get(personality, FALLBACK_LINES["hunter"])
        choices = bank.get(event_type) or bank.get("classic_taunt") or ["The chase continues!"]
        return random.choice(choices)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                personality, event_type, context_summary, callback = self._req_queue.get(timeout=0.3)
            except queue.Empty:
                continue

            text, from_ollama = self._query_ollama(personality, event_type, context_summary)
            callback(personality, text, from_ollama)

    def _query_ollama(self, personality: str, event_type: str, context_summary: str) -> tuple[str, bool]:
        info = GHOST_PERSONALITIES.get(personality, GHOST_PERSONALITIES["hunter"])
        prompt = (
            f"{info['system_prompt']}\n"
            f"Game Event: {event_type}. Context: {context_summary}\n"
            "Reply with ONLY one in-character sentence (under 18 words), no quotes."
        )
        try:
            resp = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.8, "num_predict": 42},
                },
                timeout=3.5,
            )
            if resp.status_code == 200:
                data = resp.json()
                raw = str(data.get("response", "")).strip().strip('"').strip("'")
                if raw:
                    self._ollama_available = True
                    # Keep dialogue concise for the HUD panel
                    if len(raw) > 130:
                        raw = raw[:127].rstrip() + "..."
                    return raw, True
        except Exception:
            self._ollama_available = False

        return self.fallback_line(personality, event_type), False
