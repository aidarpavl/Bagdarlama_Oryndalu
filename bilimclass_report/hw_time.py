"""Үй тапсырмасының орындау уақыты (КТЖ-дағы «Орындау уақыты (минутпен)» бағаны).

``hw_time.csv`` бағандары:

* ``class``            – сынып (мысалы, 5А);
* ``subject``          – пән;
* ``teacher``          – мұғалім;
* ``lessons``          – тоқсандағы КТЖ сабақтары;
* ``homework``         – үй тапсырмасы жазылған сабақтар;
* ``homework_no_time`` – үй тапсырмасы бар, бірақ орындау уақыты қойылмаған сабақтар.
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from .report import num, pct

HW_TIME_COLS = ["class", "subject", "teacher", "lessons", "homework", "homework_no_time"]
_INT = ["lessons", "homework", "homework_no_time"]


def load_hw_time(src) -> pd.DataFrame:
    """CSV-ді (жол, Path, файл-объект немесе bytes) оқиды."""
    if isinstance(src, (bytes, bytearray)):
        src = io.BytesIO(src)
    df = pd.read_csv(src, dtype=str, keep_default_na=False)
    missing = [c for c in HW_TIME_COLS if c not in df.columns]
    if missing:
        raise ValueError("hw_time.csv: бағандар жетіспейді: " + ", ".join(missing))
    df = df[HW_TIME_COLS].copy()
    for c in HW_TIME_COLS:
        df[c] = df[c].str.strip()
    for c in _INT:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    return df


def load_hw_time_dir(path: str | Path) -> pd.DataFrame | None:
    p = Path(path) / "hw_time.csv"
    return load_hw_time(p) if p.exists() else None


def validate_hw_time(df: pd.DataFrame) -> list[str]:
    out = []
    if (df["homework"] > df["lessons"]).any():
        out.append("hw_time.csv: ҮТ саны сабақ санынан көп жолдар бар")
    if (df["homework_no_time"] > df["homework"]).any():
        out.append("hw_time.csv: уақытсыз ҮТ саны ҮТ санынан көп жолдар бар")
    return out


_KZ = "АӘБВГҒДЕЁЖЗИЙКҚЛМНҢОӨПРСТУҰҮФХҺЦЧШЩЪЫІЬЭЮЯ"


def _class_key(c: str):
    """5А < 5Ә < 5Б < 10А: алдымен параллель, сосын қазақ әліпбиі бойынша әріп."""
    digits = "".join(ch for ch in c if ch.isdigit())
    letters = tuple(_KZ.find(ch.upper()) for ch in c if not ch.isdigit())
    return (int(digits) if digits else 99, letters)


def summary(df: pd.DataFrame) -> dict:
    hw, nt = int(df["homework"].sum()), int(df["homework_no_time"].sum())
    return {"homework": hw, "with_time": hw - nt, "no_time": nt,
            "rows": len(df), "rows_no_time": int((df["homework_no_time"] > 0).sum())}


def table(df: pd.DataFrame, only_missing: bool = False) -> pd.DataFrame:
    """Сынып × пән × мұғалім кестесі."""
    d = df.copy()
    if only_missing:
        d = d[d["homework_no_time"] > 0]
    d = d.assign(_k=d["class"].map(_class_key)).sort_values(["_k", "subject", "teacher"])
    status = ["Қойылған" if n == 0 else ("Қойылмаған" if n == h else "Жартылай")
              for n, h in zip(d["homework_no_time"], d["homework"])]
    return pd.DataFrame({
        "Сынып": d["class"], "Пән": d["subject"], "Мұғалім": d["teacher"],
        "ҮТ саны": d["homework"],
        "Уақыты қойылған": d["homework"] - d["homework_no_time"],
        "Уақыты қойылмаған": d["homework_no_time"],
        "Уақыт қойылды ма": status,
    }).reset_index(drop=True)


def by_class(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("class").agg(homework=("homework", "sum"),
                                no_time=("homework_no_time", "sum"),
                                subjects=("subject", "nunique"),
                                subj_no_time=("homework_no_time", lambda s: int((s > 0).sum())))
    g = g.reset_index()
    g = g.assign(_k=g["class"].map(_class_key)).sort_values("_k")
    return pd.DataFrame({
        "Сынып": g["class"], "ҮТ саны": g["homework"],
        "Уақыты қойылмаған": g["no_time"],
        "Уақыты қойылған, %": [pct(h - n, h) for h, n in zip(g["homework"], g["no_time"])],
        "Уақыты жоқ пән/мұғалім": g["subj_no_time"],
    }).reset_index(drop=True)


def by_teacher(df: pd.DataFrame) -> pd.DataFrame:
    g = (df.groupby("teacher").agg(homework=("homework", "sum"),
                                   no_time=("homework_no_time", "sum"))
         .reset_index().sort_values(["no_time", "teacher"], ascending=[False, True]))
    g = g[g["no_time"] > 0]
    return pd.DataFrame({
        "Мұғалім": g["teacher"], "ҮТ саны": g["homework"],
        "Уақыты қойылмаған": g["no_time"],
        "Уақыты қойылған, %": [pct(h - n, h) for h, n in zip(g["homework"], g["no_time"])],
    }).reset_index(drop=True)


def lead(df: pd.DataFrame) -> str:
    s = summary(df)
    return (f"КТЖ-да үй тапсырмасы жазылған {num(s['homework'])} сабақтың "
            f"{num(s['with_time'])}-інде орындау уақыты қойылған "
            f"({pct(s['with_time'], s['homework'])}), {num(s['no_time'])}-інде қойылмаған.")
