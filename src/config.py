"""Application configuration. Scoring weights and batch sizes are tunable via env."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-voiceguard-change-me")
    DATABASE_PATH = os.getenv("DATABASE_PATH", str(ROOT_DIR / "data" / "voiceguard.db"))
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", str(ROOT_DIR / "data" / "voiceguard.log"))

    BATCH_SIZE = _int("BATCH_SIZE", 250)
    MAX_UPLOAD_BYTES = _int("MAX_UPLOAD_BYTES", 15 * 1024 * 1024)
    PAGE_SIZE = _int("PAGE_SIZE", 25)

    # Risk score = min(100, actual_sum * ACTUAL_MULTIPLIER + suspicious_sum * SUSPICIOUS_MULTIPLIER)
    # Mentions of sensitive topics do not contribute to the score.
    WEIGHT_LOW = _int("WEIGHT_LOW", 8)
    WEIGHT_MEDIUM = _int("WEIGHT_MEDIUM", 22)
    WEIGHT_HIGH = _int("WEIGHT_HIGH", 45)
    WEIGHT_CRITICAL = _int("WEIGHT_CRITICAL", 80)
    ACTUAL_MULTIPLIER = _float("ACTUAL_MULTIPLIER", 1.0)
    SUSPICIOUS_MULTIPLIER = _float("SUSPICIOUS_MULTIPLIER", 0.35)

    RISK_SAFE_MAX = _int("RISK_SAFE_MAX", 19)
    RISK_LOW_MAX = _int("RISK_LOW_MAX", 39)
    RISK_MEDIUM_MAX = _int("RISK_MEDIUM_MAX", 69)
    RISK_HIGH_MAX = _int("RISK_HIGH_MAX", 89)

    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = _int("PORT", 5000)


def scoring_formula_text(cfg: type[Config] | Config = Config) -> str:
    return (
        "risk_score = min(100, round("
        f"{cfg.ACTUAL_MULTIPLIER} * sum(weight(severity) for actual findings) + "
        f"{cfg.SUSPICIOUS_MULTIPLIER} * sum(weight(severity) for suspicious findings)"
        ")). Mentions contribute 0. "
        f"Weights: LOW={cfg.WEIGHT_LOW}, MEDIUM={cfg.WEIGHT_MEDIUM}, "
        f"HIGH={cfg.WEIGHT_HIGH}, CRITICAL={cfg.WEIGHT_CRITICAL}. "
        f"Bands: SAFE 0-{cfg.RISK_SAFE_MAX}, LOW {cfg.RISK_SAFE_MAX + 1}-{cfg.RISK_LOW_MAX}, "
        f"MEDIUM {cfg.RISK_LOW_MAX + 1}-{cfg.RISK_MEDIUM_MAX}, "
        f"HIGH {cfg.RISK_MEDIUM_MAX + 1}-{cfg.RISK_HIGH_MAX}, "
        f"CRITICAL {cfg.RISK_HIGH_MAX + 1}-100."
    )
