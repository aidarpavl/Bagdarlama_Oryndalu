"""Есептің кестелері мен көрсеткіштерін есептеу."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .data import ISSUE_TYPES, Dataset


def pct(done, total) -> str:
    """99,9% түріндегі пайыз (үтірмен). Жалпы саны 0 болса – «–»."""
    if total is None or pd.isna(total) or int(total) == 0:
        return "–"
    v = int(done) / int(total) * 100
    if int(done) < int(total):
        v = min(v, 99.9)  # толық орындалмаса 100,0% деп көрсетпейміз
    return f"{v:.1f}%".replace(".", ",")


def num(n) -> str:
    """6 824 түріндегі сан (мыңдықтар бос орынмен)."""
    return f"{int(n):,}".replace(",", " ")


@dataclass
class Report:
    summary: dict
    teachers: pd.DataFrame
    subjects: pd.DataFrame
    incomplete: pd.DataFrame
    issues: dict[str, pd.DataFrame]
    classes: pd.DataFrame


def _sum(s: pd.Series) -> int:
    return int(s.fillna(0).sum())


def build_report(ds: Dataset) -> Report:
    t, c = ds.teachers.copy(), ds.classes.copy()

    summary = {
        "teachers": len(t),
        "classes": c.loc[~c["class"].str.startswith("Қосымша"), "class"].nunique(),
        "subjects": c["subject"].nunique(),
        "planned": _sum(t["planned"]),
        "held": _sum(t["held"]),
        "topics": _sum(t["topics"]), "topics_total": _sum(t["topics_total"]),
        "graded": _sum(t["graded"]), "graded_total": _sum(t["graded_total"]),
        "homework": _sum(t["homework"]), "homework_total": _sum(t["homework_total"]),
        "complete_teachers": int((t["held"] == t["planned"]).sum()),
    }
    summary["not_held"] = summary["planned"] - summary["held"]
    fg = ds.meta.get("final_grades")
    if fg:
        summary["final_grades"], summary["final_grades_total"] = fg

    subj = (c[c["subject"] != "Сынып сағаты"].groupby("teacher")["subject"]
            .apply(lambda s: ", ".join(dict.fromkeys(s))))
    tt = pd.DataFrame({
        "Мұғалім": t["teacher"],
        "Пәндері": t["teacher"].map(subj).fillna("Сынып сағаты"),
        "Жоспар": t["planned"],
        "Өткізілді": t["held"],
        "Өткізілмеді": t["planned"] - t["held"],
        "Орындалуы": [pct(h, p) for h, p in zip(t["held"], t["planned"])],
        "Бағасыз сабақ": (t["graded_total"] - t["graded"]).fillna(0).astype(int),
        "ҮТ-сыз сабақ": (t["homework_total"] - t["homework"]).fillna(0).astype(int),
    })
    tt.insert(0, "№", range(1, len(tt) + 1))

    g = c.groupby("subject").agg(teachers=("teacher", "nunique"),
                                 planned=("planned", "sum"), held=("held", "sum"))
    g = g.sort_values(["planned", "held"], ascending=False).reset_index()
    subjects = pd.DataFrame({
        "Пән, курс": g["subject"], "Мұғалім саны": g["teachers"],
        "Жоспар": g["planned"], "Өткізілді": g["held"],
        "Өткізілмеді": g["planned"] - g["held"],
        "Орындалуы": [pct(h, p) for h, p in zip(g["held"], g["planned"])],
    })

    inc = c[c["held"] < c["planned"]].copy()
    incomplete = pd.DataFrame({
        "Мұғалім": inc["teacher"], "Пән": inc["subject"], "Сынып": inc["class"],
        "Жоспар": inc["planned"], "Өткізілді": inc["held"],
        "Өткізілмеді": inc["planned"] - inc["held"],
    }).reset_index(drop=True)

    issues = {}
    for typ in ISSUE_TYPES:
        d = ds.issues[ds.issues["type"] == typ].copy()
        d["_d"] = pd.to_datetime(d["date"], errors="coerce")
        d = d.sort_values(["_d", "time", "teacher"])
        issues[typ] = pd.DataFrame({
            "Күні": [x.strftime("%d.%m.%Y") if pd.notna(x) else "анықтау керек" for x in d["_d"]],
            "Уақыты": d["time"].replace("", "–"),
            "Мұғалім": d["teacher"], "Пән": d["subject"], "Сынып": d["class"],
            "Ескерту": d["note"],
        }).reset_index(drop=True)

    classes = pd.DataFrame({
        "Мұғалім": c["teacher"], "Пән": c["subject"], "Сынып": c["class"],
        "Жоспар": c["planned"], "Өткізілді": c["held"],
        "Орындалуы": [pct(h, p) for h, p in zip(c["held"], c["planned"])],
    })
    return Report(summary, tt, subjects, incomplete, issues, classes)
