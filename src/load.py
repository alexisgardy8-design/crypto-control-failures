"""Read settings and the source file."""

import hashlib
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]


class SourceError(RuntimeError):
    """The source file is missing or is not the expected one."""


def load_settings(path=ROOT / "config" / "settings.yaml"):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def resolve(settings, key):
    path = ROOT / settings["paths"][key]
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_raw(path, columns, expected_sha256=None):
    path = Path(path)
    if not path.exists():
        raise SourceError(f"{path} is missing. See docs/data_sources.md for how to obtain it.")
    if expected_sha256 and sha256(path) != expected_sha256:
        raise SourceError(f"{path} does not match the fingerprint in config/settings.yaml.")
    header = pd.read_csv(path, nrows=0).columns
    absent = [c for c in columns if c not in header]
    if absent:
        raise SourceError(f"Columns not found in {path}: {absent}")
    return pd.read_csv(path, usecols=columns)[columns]
