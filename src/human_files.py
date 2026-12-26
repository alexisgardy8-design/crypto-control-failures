"""Files filled in by a person: written once, never overwritten.

They use ';' and a UTF-8 mark so that a French Excel opens them correctly.
Excel may save them back with ',' or in another encoding, so reading is tolerant.
"""

import csv
import io
from pathlib import Path

import pandas as pd


def write_once(path, table):
    """Create the file if it does not exist. Return True when it was written."""
    path = Path(path)
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, sep=";", index=False, encoding="utf-8-sig", lineterminator="\n")
    return True


def read(path):
    data = Path(path).read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")
    separator = csv.Sniffer().sniff(text.splitlines()[0], delimiters=";,\t").delimiter
    return pd.read_csv(io.StringIO(text), sep=separator, dtype=str, keep_default_na=False)
