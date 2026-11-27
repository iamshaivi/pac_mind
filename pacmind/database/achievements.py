"""Achievement definitions and unlock evaluation for PAC-MIND."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AchievementDef:
    key: str
    title: str
    description: str
    icon: str
    category: str


ACHIEVEMENTS: list[AchievementDef] = [
    AchievementDef(
        key="first_bite",
        title="First Bite",
        description="Complete your very first match in PAC-MIND.",
        icon="🍒",
        category="General",
    ),
    AchievementDef(
        key="score_1000",
        title="Arcade Challenger",
        description="Score at least 1,000 points in a single match.",
        icon="⭐",
        category="Classic",
    ),
    AchievementDef(
        key="score_5000",
        title="Maze Master",
        description="Score at least 5,000 points in a single match.",
        icon="👑",
        category="Classic",
    ),
    AchievementDef(
        key="ghost_buster",
        title="Ghost Buster",
        description="Eat 4 or more frightened ghosts in a single match.",
        icon="⚡",
        category="Classic",
    ),
    AchievementDef(
        key="level_3",
        title="Deep Labyrinth",
        description="Reach Level 3 or higher in any mode.",
        icon="🌀",
        category="Progression",
    ),
    AchievementDef(
        key="ghost_awakening",
        title="Other Side of the Maze",
        description="Play a match in Ghost Mode and catch AI Pac-Man.",
        icon="👻",
        category="Ghost Mode",
    ),
    AchievementDef(
        key="apex_hunter",
        title="Apex Hunter",
        description="Win a Ghost Mode match with the Hunter personality.",
        icon="🔥",
        category="Ghost Mode",
    ),
    AchievementDef(
        key="master_tactician",
        title="Master Tactician",
        description="Win a Ghost Mode match with the Strategist personality.",
        icon="🧠",
        category="Ghost Mode",
    ),
    AchievementDef(
        key="chaos_agent",
        title="Agent of Chaos",
        description="Win a Ghost Mode match with the Trickster personality.",
        icon="🎭",
        category="Ghost Mode",
    ),
    AchievementDef(
        key="iron_sentinel",
        title="Iron Sentinel",
        description="Win a Ghost Mode match with the Guardian personality.",
        icon="🛡️",
        category="Ghost Mode",
    ),
    AchievementDef(
        key="survivor_120",
        title="Endurance Runner",
        description="Survive for at least 120 seconds in a single match.",
        icon="⏱️",
        category="General",
    ),
    AchievementDef(
        key="veteran_5",
        title="Arcade Veteran",
        description="Play at least 5 matches on your profile.",
        icon="🕹️",
        category="Progression",
    ),
]

ACHIEVEMENT_MAP: dict[str, AchievementDef] = {a.key: a for a in ACHIEVEMENTS}


def evaluate_match_achievements(
    match_data: dict[str, Any],
    total_matches: int,
    already_unlocked: set[str],
) -> list[AchievementDef]:
    """Return newly unlocked AchievementDef items for the finished match."""
    candidates: list[str] = ["first_bite"]

    score = int(match_data.get("score", 0))
    level = int(match_data.get("level_reached", 1))
    survival = float(match_data.get("survival_seconds", 0))
    ghosts_eaten = int(match_data.get("ghosts_eaten", 0))
    pacman_caught = int(match_data.get("pacman_caught", 0))
    mode = match_data.get("mode", "")
    personality = match_data.get("ghost_personality") or ""
    outcome = match_data.get("outcome", "")

    if score >= 1000:
        candidates.append("score_1000")
    if score >= 5000:
        candidates.append("score_5000")
    if ghosts_eaten >= 4:
        candidates.append("ghost_buster")
    if level >= 3:
        candidates.append("level_3")
    if survival >= 120:
        candidates.append("survivor_120")
    if total_matches >= 5:
        candidates.append("veteran_5")

    if mode == "ghost" and pacman_caught >= 1:
        candidates.append("ghost_awakening")
        if outcome == "win":
            personality_map = {
                "hunter": "apex_hunter",
                "strategist": "master_tactician",
                "trickster": "chaos_agent",
                "guardian": "iron_sentinel",
            }
            if personality in personality_map:
                candidates.append(personality_map[personality])

    newly_unlocked = [
        ACHIEVEMENT_MAP[key]
        for key in candidates
        if key in ACHIEVEMENT_MAP and key not in already_unlocked
    ]
    return newly_unlocked
