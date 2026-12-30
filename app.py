"""Streamlit қосымшасы: оқу бағдарламасының орындалуы туралы есеп.

Іске қосу:  streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from bilimclass_report import (ISSUE_TYPES, build, build_report, load_dir, num, pct,
                               to_docx, to_xlsx, validate)
from bilimclass_report.data import CLASS_COLS, ISSUE_COLS, TEACHER_COLS

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(page_title="Бағдарламаның орындалуы", page_icon="📘", layout="wide")


# ---------------- деректер көзі ----------------
def sample_sets() -> dict[str, Path]:
    return {p.name: p for p in sorted(DATA_DIR.iterdir()) if (p / "meta.json").exists()}


with st.sidebar:
    st.header("Деректер")
    mode = st.radio("Көзі", ["Сақталған деректер", "Файл жүктеу"], label_visibility="collapsed")
    ds = None
    try:
        if mode == "Сақталған деректер":
            sets = sample_sets()
            name = st.selectbox("Кезең", list(sets), index=len(sets) - 1)
            ds = load_dir(sets[name])
        else:
            st.caption("BilimClass-тан жинаған деректеріңізді үлгі бойынша CSV етіп жүктеңіз.")
            f_meta = st.file_uploader("meta.json", type="json")
            f_t = st.file_uploader("teachers.csv", type="csv")
            f_c = st.file_uploader("classes.csv", type="csv")
            f_i = st.file_uploader("issues.csv (міндетті емес)", type="csv")
            if f_t and f_c:
                meta = json.load(f_meta) if f_meta else {"period": "Кезең"}
                ds = build(meta, f_t.getvalue(), f_c.getvalue(), f_i.getvalue() if f_i else None)
    except Exception as e:  # noqa: BLE001
        st.error(f"Деректерді оқу мүмкін болмады: {e}")

    st.divider()
    st.caption("Бос үлгілер")
    for fname, cols in (("teachers.csv", TEACHER_COLS), ("classes.csv", CLASS_COLS),
                        ("issues.csv", ISSUE_COLS)):
        st.download_button(fname, pd.DataFrame(columns=cols).to_csv(index=False).encode("utf-8-sig"),
                           file_name=fname, mime="text/csv", key=f"tpl_{fname}")

if ds is None:
    st.title("Оқу бағдарламасының орындалуы")
    st.info("Сол жақтан деректер жиынын таңдаңыз немесе файлдарды жүктеңіз.")
    st.stop()

# Ескертулерді қолмен толықтыру (сессия ішінде сақталады)
key = f"issues_{ds.meta.get('period')}_{ds.meta.get('as_of')}"
if key not in st.session_state:
    st.session_state[key] = ds.issues.copy()
ds.issues = st.session_state[key]

rep = build_report(ds)
s = rep.summary
m = ds.meta

# ---------------- тақырып ----------------
st.title("Оқу бағдарламасының орындалуы")
st.caption(f"{m.get('school', '')} · {m.get('period', '')} · {m.get('date_from', '')} – "
           f"{m.get('date_to', '')} · деректер жағдайы: {m.get('as_of', '')}")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Орындалуы", pct(s["held"], s["planned"]), f"{num(s['held'])} / {num(s['planned'])}",
          delta_color="off")
c2.metric("Өткізілмеген", s["not_held"])
c3.metric("Бағасыз сабақ", s["graded_total"] - s["graded"])
c4.metric("ҮТ-сыз сабақ", s["homework_total"] - s["homework"])
c5.metric("Толық орындаған мұғалімдер", f"{s['complete_teachers']} / {s['teachers']}")

problems = validate(ds)
if problems:
    with st.expander(f"⚠️ Деректерді тексеру: {len(problems)} ескерту", expanded=True):
        for p in problems:
            st.write("•", p)
else:
    st.success("Тексеру: сыныптар қосындысы мұғалімдер жиынымен, ескертулер саны жиынтық сандармен сәйкес.")

tabs = st.tabs(["Ескертулер", "Мұғалімдер", "Пәндер", "Сыныптар", "Ескертулерді өңдеу", "Жүктеу"])

# ---------------- ескертулер ----------------
with tabs[0]:
    teachers = sorted(set(ds.issues["teacher"]))
    pick = st.multiselect("Мұғалім", teachers)
    for typ, label in ISSUE_TYPES.items():
        d = rep.issues[typ]
        if pick:
            d = d[d["Мұғалім"].isin(pick)]
        st.subheader(f"{label}: {len(d)}")
        if d.empty:
            st.caption("Жоқ.")
        else:
            st.dataframe(d, hide_index=True, width="stretch")
    if not rep.incomplete.empty:
        st.subheader("Бағдарламасы толық орындалмаған сыныптар")
        st.dataframe(rep.incomplete, hide_index=True, width="stretch")

# ---------------- мұғалімдер ----------------
with tabs[1]:
    q = st.text_input("Іздеу (Т.А.Ә. немесе пән)")
    only = st.checkbox("Тек ескертуі барлар")
    d = rep.teachers
    if q:
        d = d[d["Мұғалім"].str.contains(q, case=False) | d["Пәндері"].str.contains(q, case=False)]
    if only:
        d = d[(d["Өткізілмеді"] > 0) | (d["Бағасыз сабақ"] > 0) | (d["ҮТ-сыз сабақ"] > 0)]
    st.dataframe(d, hide_index=True, width="stretch", height=600)

    st.subheader("Мұғалімнің сыныптары")
    who = st.selectbox("Мұғалім", rep.teachers["Мұғалім"])
    st.dataframe(rep.classes[rep.classes["Мұғалім"] == who], hide_index=True, width="stretch")

# ---------------- пәндер ----------------
with tabs[2]:
    st.dataframe(rep.subjects, hide_index=True, width="stretch", height=600)
    chart = rep.subjects.set_index("Пән, курс")[["Жоспар", "Өткізілді"]].head(20)
    st.bar_chart(chart, horizontal=True, stack=False)

# ---------------- сыныптар ----------------
with tabs[3]:
    cls = sorted(rep.classes["Сынып"].unique(), key=lambda x: (len(x), x))
    pick_c = st.selectbox("Сынып", ["Барлығы"] + cls)
    d = rep.classes if pick_c == "Барлығы" else rep.classes[rep.classes["Сынып"] == pick_c]
    st.dataframe(d, hide_index=True, width="stretch", height=600)

# ---------------- ескертулерді өңдеу ----------------
with tabs[4]:
    st.caption("Баға, ҮТ немесе тақырыбы жоқ сабақтарды, өткізілмеген сабақтарды осында қосыңыз "
               "не түзетіңіз. type: " + ", ".join(f"`{k}` – {v}" for k, v in ISSUE_TYPES.items()))
    edited = st.data_editor(
        st.session_state[key], num_rows="dynamic", width="stretch", hide_index=True,
        column_config={
            "type": st.column_config.SelectboxColumn("type", options=list(ISSUE_TYPES), required=True),
            "date": st.column_config.TextColumn("date", help="ЖЖЖЖ-АА-КК, мысалы 2026-12-25"),
        }, key=f"ed_{key}")
    if st.button("Өзгерістерді есепке қолдану", type="primary"):
        st.session_state[key] = edited.fillna("").astype(str)
        st.rerun()
    st.download_button("issues.csv жүктеу (GitHub-қа сақтау үшін)",
                       edited.to_csv(index=False).encode("utf-8"), "issues.csv", "text/csv")

# ---------------- жүктеу ----------------
with tabs[5]:
    stem = f"bagdarlama_oryndaluy_{m.get('as_of', '')}"
    st.download_button("Word (.docx)", to_docx(ds, rep), f"{stem}.docx",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       type="primary")
    st.download_button("Excel (.xlsx)", to_xlsx(ds, rep), f"{stem}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
