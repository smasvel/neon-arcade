"""Persistent high-score table stored as JSON next to the app."""
import json
from pathlib import Path

SCORE_FILE = Path(__file__).resolve().parent.parent / "highscores.json"


def load_scores():
    try:
        with open(SCORE_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return {str(k): int(v) for k, v in data.items()}
    except (OSError, ValueError, TypeError):
        return {}


def best_for(name):
    return load_scores().get(name, 0)


def submit(name, score):
    """Store *score* if it beats the record. Returns True if it's a new best."""
    scores = load_scores()
    if score > scores.get(name, 0):
        scores[name] = int(score)
        try:
            with open(SCORE_FILE, "w", encoding="utf-8") as f:
                json.dump(scores, f, indent=2, sort_keys=True)
        except OSError:
            pass
        return True
    return False