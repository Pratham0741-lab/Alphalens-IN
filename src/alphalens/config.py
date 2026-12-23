"""Project settings, read from config/settings.yaml."""
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, model_validator

ROOT = Path(__file__).resolve().parents[2]


class Limits(BaseModel):
    vram_target_gb: float
    vram_hard_gb: float
    ram_gb: float
    disk_gb: float


class Trade(BaseModel):
    hold_days: int


class Holdout(BaseModel):
    start: date
    end: date

    @model_validator(mode="after")
    def _ordered(self):
        if self.start > self.end:
            raise ValueError("holdout start is after its end")
        return self


class Paths(BaseModel):
    events: Path
    holdout: Path
    final_lock: Path
    holdout_receipt: Path


class Settings(BaseModel):
    limits: Limits
    trade: Trade
    holdout: Holdout
    paths: Paths


def load_settings(root: Path = ROOT) -> Settings:
    raw = yaml.safe_load((root / "config" / "settings.yaml").read_text(encoding="utf-8"))
    s = Settings(**raw)
    for name in Paths.model_fields:
        setattr(s.paths, name, root / getattr(s.paths, name))
    return s
