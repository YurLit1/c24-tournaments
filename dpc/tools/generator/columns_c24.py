import random
from typing import Any

MODES = ["королівська битва", "дуель", "команда 3x3", "команда 5x5", "захоплення прапора", "рейтинговий"]
WIN_RATE = {"mage": 0.52, "knight": 0.49, "archer": 0.51, "rogue": 0.47, "healer": 0.50, "golem": 0.48,
            "pirate": 0.53, "ninja": 0.50}


def mode_name(n: int, _rnd: random.Random, _row: dict[str, Any]) -> str:
    return MODES[n % len(MODES)]


def won(_n: int, rnd: random.Random, row: dict[str, Any]) -> bool:
    return rnd.random() < WIN_RATE[row["hero"]]
