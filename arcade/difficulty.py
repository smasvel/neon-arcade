"""Difficulty levels shared by every game: beginner, mid and expert.

Each game owns its own speed tuning (see the ``SPEED``-style tables at the
top of each game module); this module only defines the level names and
their colors so the menu, the in-game HUD and the game-over screen all
agree on what exists and how it looks.
"""

LEVELS = ("Beginner", "Mid", "Expert")

COLORS = {
    "Beginner": (120, 255, 150),   # calm green
    "Mid": (255, 205, 70),         # neon gold
    "Expert": (255, 120, 90),      # hot coral
}

DEFAULT = "Beginner"


def normalize(name):
    """Map any input to a valid level name; unknown values fall back."""
    if isinstance(name, str):
        for level in LEVELS:
            if name.lower() == level.lower():
                return level
    return DEFAULT