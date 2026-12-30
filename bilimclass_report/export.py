"""Есепті Word (.docx), Excel (.xlsx) және Markdown түрінде шығару."""
from __future__ import annotations

import io

import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm, Pt

from .data import ISSUE_TYPES, Dataset
from . import hw_time as hwt
from .report import Report, num, pct

ISSUE_ORDER = ["not_held", "no_grade", "no_homework", "no_topic"]


def key_rows(r: Report) -> list[tuple[str, str]]:
    s = r.summary
    rows = [
        ("Жоспарланған сабақтар", num(s["planned"])),
        ("Өткізілген сабақтар", f"{num(s['held'])} ({pct(s['held'], s['planned'])})"),
        ("Өткізілмеген сабақтар", num(s["not_held"])),
        ("Тақырыбы жазылған сабақтар",
         f"{num(s['topics'])} / {num(s['topics_total'])} ({pct(s['topics'], s['topics_total'])})"),
        ("Бағасы қойылған сабақтар",
         f"{num(s['graded'])} / {num(s['graded_total'])} ({pct(s['graded'], s['graded_total'])})"),
        ("Үй тапсырмасы берілген сабақтар",
         f"{num(s['homework'])} / {num(s['homework_total'])} ({pct(s['homework'], s['homework_total'])})"),
    ]
    if "final_grades" in s:
        rows.append(("Қойылған тоқсандық бағалар",
                     f"{num(s['final_grades'])} / {num(s['final_grades_total'])} "
                     f"({pct(s['final_grades'], s['final_grades_total'])})"))
    rows.append(("Бағдарламаны толық орындаған мұғалімдер",
                 f"{s['complete_teachers']} / {s['teachers']}"))
    return rows


def lead(ds: Dataset, r: Report) -> str:
    s = r.summary
    text = (f"{ds.meta.get('period', 'Кезеңде')} жоспарланған {num(s['planned'])} сабақтың "
            f"{num(s['held'])}-і өткізілді, бағдарлама {pct(s['held'], s['planned'])} орындалды. "
            f"{s['teachers']} мұғалімнің {s['complete_teachers']}-і бағдарламаны толық орындады.")
    if s["not_held"]:
        text += f" Өткізілді деп белгіленбеген сабақ саны – {s['not_held']}."
    return text


# ---------- Markdown ----------
def _md_table(df: pd.DataFrame, total: list | None = None) -> str:
    head = "| " + " | ".join(df.columns) + " |\n| " + " | ".join("---" for _ in df.columns) + " |\n"
    body = "\n".join("| " + " | ".join("–" if (str(v) in ("0", "") and k in
                     ("Өткізілмеді", "Бағасыз сабақ", "ҮТ-сыз сабақ")) else str(v)
                     for k, v in row.items()) + " |" for _, row in df.iterrows())
    if total:
        body += "\n| " + " | ".join(f"**{x}**" if x != "" else "" for x in total) + " |"
    return head + body


def issues_md(r: Report) -> str:
    out = []
    for typ in ISSUE_ORDER:
        d = r.issues[typ]
        if d.empty:
            continue
        out.append(f"### {ISSUE_TYPES[typ]} ({len(d)})\n\n" + _md_table(d))
    return "\n\n".join(out) if out else "Жеке сабақтар бойынша ескерту жоқ."


def teachers_md(r: Report) -> str:
    s = r.summary
    tot = ["", "Барлығы", "", num(s["planned"]), num(s["held"]), s["not_held"] or "–",
           pct(s["held"], s["planned"]), s["graded_total"] - s["graded"] or "–",
           s["homework_total"] - s["homework"] or "–"]
    return _md_table(r.teachers, tot)


# ---------- Excel ----------
def to_xlsx(ds: Dataset, r: Report) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(key_rows(r), columns=["Көрсеткіш", "Мәні"]).to_excel(xw, sheet_name="Қорытынды", index=False)
        r.teachers.to_excel(xw, sheet_name="Мұғалімдер", index=False)
        r.subjects.to_excel(xw, sheet_name="Пәндер", index=False)
        r.classes.to_excel(xw, sheet_name="Сыныптар", index=False)
        for typ in ISSUE_ORDER:
            r.issues[typ].to_excel(xw, sheet_name=ISSUE_TYPES[typ][:31], index=False)
        hw = getattr(ds, "hw_time", None)
        if hw is not None:
            hwt.by_class(hw).to_excel(xw, sheet_name="ҮТ уақыты – сыныптар", index=False)
            hwt.table(hw).to_excel(xw, sheet_name="ҮТ уақыты – пәндер", index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
            ws.freeze_panes = "A2"
    return buf.getvalue()


# ---------- Word ----------
def _doc_table(doc: Document, df: pd.DataFrame, total: list | None = None, size: float = 9):
    t = doc.add_table(rows=1, cols=len(df.columns))
    t.style = "Table Grid"
    for i, col in enumerate(df.columns):
        cell = t.rows[0].cells[i]
        cell.text = str(col)
        cell.paragraphs[0].runs[0].bold = True
    rows = df.astype(str).values.tolist() + ([[str(x) for x in total]] if total else [])
    for k, vals in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(vals):
            cells[i].text = "–" if v in ("0", "<NA>") else v
            if total and k == len(rows) - 1:
                for run in cells[i].paragraphs[0].runs:
                    run.bold = True
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(size)
    doc.add_paragraph()


def to_docx(ds: Dataset, r: Report) -> bytes:
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, m, Cm(1.5))
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(11)

    m = ds.meta
    doc.add_heading(f"Оқу бағдарламасының орындалуы туралы есеп: {m.get('period', '')}", 1)
    doc.add_paragraph(f"Мектеп: {m.get('school', '')}\nКезең: {m.get('date_from', '')} – "
                      f"{m.get('date_to', '')}\nДеректер жағдайы: {m.get('as_of', '')}")
    doc.add_paragraph(lead(ds, r))

    doc.add_heading("Негізгі көрсеткіштер", 2)
    _doc_table(doc, pd.DataFrame(key_rows(r), columns=["Көрсеткіш", "Мәні"]), size=10)

    doc.add_heading("Жеке сабақтар бойынша ескертулер", 2)
    any_issue = False
    for typ in ISSUE_ORDER:
        d = r.issues[typ]
        if d.empty:
            continue
        any_issue = True
        doc.add_heading(f"{ISSUE_TYPES[typ]} ({len(d)})", 3)
        _doc_table(doc, d)
    if not any_issue:
        doc.add_paragraph("Ескерту жоқ.")

    hw = getattr(ds, "hw_time", None)
    if hw is not None:
        doc.add_heading("Үй тапсырмасының орындау уақыты", 2)
        doc.add_paragraph(hwt.lead(hw))
        doc.add_heading("Сыныптар бойынша", 3)
        _doc_table(doc, hwt.by_class(hw))
        doc.add_heading("Уақыты қойылмаған ҮТ: сынып және пән бойынша", 3)
        _doc_table(doc, hwt.table(hw, only_missing=True), size=8)

    doc.add_heading("Мұғалімдер бойынша орындалуы", 2)
    s = r.summary
    _doc_table(doc, r.teachers, ["", "Барлығы", "", s["planned"], s["held"], s["not_held"],
                                 pct(s["held"], s["planned"]), s["graded_total"] - s["graded"],
                                 s["homework_total"] - s["homework"]], size=8)

    doc.add_heading("Пәндер бойынша орындалуы", 2)
    _doc_table(doc, r.subjects)

    doc.add_heading("Мұғалім – пән – сынып бойынша толық бөлініс", 2)
    _doc_table(doc, r.classes, size=8)

    doc.add_paragraph("\nДиректордың оқу ісі жөніндегі орынбасары: ____________________")
    doc.add_paragraph("Директор: ____________________")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
