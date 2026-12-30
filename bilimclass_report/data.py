"""Деректерді жүктеу және тексеру.

Деректер жиыны бір қалтадағы 4 файлдан тұрады:

* ``meta.json``     – мектеп, кезең, күн, тоқсандық бағалар саны, BilimClass сілтемесі;
* ``teachers.csv``  – әр мұғалімнің жиынтық көрсеткіштері;
* ``classes.csv``   – мұғалім × пән × сынып бойынша жоспар мен өткізілгені;
* ``issues.csv``    – нақты сабақтар: баға қойылмаған, ҮТ берілмеген, өткізілмеген;
* ``hw_time.csv``   – сынып × пән бойынша ҮТ орындау уақыты қойылмаған сабақтар (міндетті емес).
"""
from __future__ import annotations

import io
import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

TEACHER_COLS = ["teacher", "planned", "held", "topics", "topics_total",
                "graded", "graded_total", "homework", "homework_total"]
CLASS_COLS = ["teacher", "subject", "class", "planned", "held"]
ISSUE_COLS = ["type", "teacher", "subject", "class", "date", "time", "note"]
ISSUE_TYPES = {
    "not_held": "Өткізілмеген сабақ",
    "no_grade": "Баға қойылмаған сабақ",
    "no_homework": "Үй тапсырмасы берілмеген сабақ",
    "no_topic": "Тақырыбы жазылмаған сабақ",
}
INT_COLS = ["planned", "held", "topics", "topics_total", "graded",
            "graded_total", "homework", "homework_total"]


@dataclass
class Dataset:
    meta: dict
    teachers: pd.DataFrame
    classes: pd.DataFrame
    issues: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=ISSUE_COLS))
    hw_time: pd.DataFrame | None = None  # ҮТ орындау уақыты (hw_time.csv), міндетті емес


def _read_csv(src) -> pd.DataFrame:
    if isinstance(src, (bytes, bytearray)):
        src = io.BytesIO(src)
    return pd.read_csv(src, dtype=str, keep_default_na=False)


def _clean(df: pd.DataFrame, cols: list[str], name: str) -> pd.DataFrame:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: бағандар жетіспейді: {', '.join(missing)}")
    df = df[cols].copy()
    for c in cols:
        df[c] = df[c].astype(str).str.strip()
    for c in INT_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c].replace("", pd.NA), errors="coerce").astype("Int64")
    return df


def build(meta: dict, teachers, classes, issues=None) -> Dataset:
    """CSV файлдарынан (жол, файл-объект немесе bytes) деректер жиынын құрады."""
    t_raw = _read_csv(teachers)
    t = _clean(t_raw, TEACHER_COLS, "teachers.csv")
    # міндетті емес баған: мұғалімнің BilimClass-тағы ID-і (сілтеме құрастыру үшін)
    t["bilimclass_id"] = (pd.to_numeric(t_raw["bilimclass_id"].replace("", pd.NA), errors="coerce")
                          .astype("Int64") if "bilimclass_id" in t_raw else pd.NA)
    c = _clean(_read_csv(classes), CLASS_COLS, "classes.csv")
    i = (_clean(_read_csv(issues), ISSUE_COLS, "issues.csv")
         if issues is not None else pd.DataFrame(columns=ISSUE_COLS))
    bad = sorted(set(i["type"]) - set(ISSUE_TYPES))
    if bad:
        raise ValueError(f"issues.csv: белгісіз type мәндері: {', '.join(bad)}")
    return Dataset(meta=meta, teachers=t, classes=c, issues=i)


def load_dir(path: str | Path) -> Dataset:
    p = Path(path)
    meta = json.loads((p / "meta.json").read_text(encoding="utf-8"))
    issues = p / "issues.csv"
    ds = build(meta, p / "teachers.csv", p / "classes.csv",
               issues if issues.exists() else None)
    from .hw_time import load_hw_time_dir
    ds.hw_time = load_hw_time_dir(p)
    return ds


def validate(ds: Dataset) -> list[str]:
    """Сәйкессіздіктер тізімі. Бос тізім – бәрі дұрыс."""
    problems: list[str] = []
    t, c = ds.teachers, ds.classes
    for col in ("planned", "held"):
        if t[col].isna().any():
            problems.append(f"teachers.csv: '{col}' бос жолдар бар")
    if (t["held"] > t["planned"]).any():
        problems.append("teachers.csv: өткізілгені жоспардан көп мұғалімдер бар")
    if (c["held"] > c["planned"]).any():
        problems.append("classes.csv: өткізілгені жоспардан көп жолдар бар")
    if t["teacher"].duplicated().any():
        problems.append("teachers.csv: қайталанатын мұғалімдер: "
                        + ", ".join(t.loc[t["teacher"].duplicated(), "teacher"]))
    agg = c.groupby("teacher")[["planned", "held"]].sum()
    for _, r in t.iterrows():
        if r["teacher"] not in agg.index:
            problems.append(f"{r['teacher']}: classes.csv-те сыныптар бөлінісі жоқ")
            continue
        a = agg.loc[r["teacher"]]
        if int(a["planned"]) != int(r["planned"]) or int(a["held"]) != int(r["held"]):
            problems.append(
                f"{r['teacher']}: сыныптар қосындысы {int(a['held'])}/{int(a['planned'])}, "
                f"ал жиынтық {int(r['held'])}/{int(r['planned'])}")
    extra = sorted(set(agg.index) - set(t["teacher"]))
    if extra:
        problems.append("classes.csv-те бар, teachers.csv-те жоқ: " + ", ".join(extra))
    # issues.csv саны жиынтық сандармен сәйкес келе ме
    checks = [("no_grade", "graded", "graded_total"),
              ("no_homework", "homework", "homework_total"),
              ("no_topic", "topics", "topics_total")]
    for typ, done, total in checks:
        gap = int((t[total].fillna(0) - t[done].fillna(0)).sum())
        listed = int((ds.issues["type"] == typ).sum())
        if gap != listed:
            problems.append(f"{ISSUE_TYPES[typ]}: жиынтықта {gap}, issues.csv-те {listed}")
    gap = int((t["planned"] - t["held"]).sum())
    listed = int((ds.issues["type"] == "not_held").sum())
    if gap != listed:
        problems.append(f"{ISSUE_TYPES['not_held']}: жиынтықта {gap}, issues.csv-те {listed}")
    if getattr(ds, "hw_time", None) is not None:
        from .hw_time import validate_hw_time
        problems += validate_hw_time(ds.hw_time)
    return problems
