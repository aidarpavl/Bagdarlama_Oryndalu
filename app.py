"""Streamlit қосымшасы: оқу бағдарламасының орындалуы туралы есеп.

Іске қосу:  streamlit run app.py
"""
from __future__ import annotations

import importlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from bilimclass_report import (ISSUE_TYPES, build, build_report, load_dir, num, pct,
                               to_docx, to_xlsx, validate)
from bilimclass_report import hw_time as hwt
from bilimclass_report.data import CLASS_COLS, ISSUE_COLS, TEACHER_COLS
from bilimclass_report.links import (DEFAULT_URL, parse_base, school_links, teacher_link,
                                     teacher_week_link)

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(page_title="Бағдарламаның орындалуы", page_icon="📘", layout="wide")


# ---------------- деректер көзі ----------------
def sample_sets() -> dict[str, Path]:
    return {p.name: p for p in sorted(DATA_DIR.iterdir()) if (p / "meta.json").exists()}


def refresh_report() -> None:
    """Есепті нөлден қайта құру: кэш, сессиядағы түзетулер, модульдер тазаланады."""
    st.cache_data.clear()
    st.cache_resource.clear()
    for k in list(st.session_state):
        if k.startswith(("issues_", "ed_")):
            del st.session_state[k]
    # Жаңартылған .py файлдарын қайта оқу (Streamlit Cloud ескі модульді ұстап қалмас үшін)
    order = ["data", "report", "hw_time", "links", "export"]  # тәуелділік реті, пакет – соңында
    for sub in order:
        mod = sys.modules.get(f"bilimclass_report.{sub}")
        if mod:
            importlib.reload(mod)
    if "bilimclass_report" in sys.modules:
        importlib.reload(sys.modules["bilimclass_report"])
    st.session_state["checked_at"] = datetime.now().strftime("%d.%m.%Y %H:%M:%S")


with st.sidebar:
    st.header("Деректер")
    if st.button("🔄 Есепті жаңарту", type="primary", width="stretch",
                 help="Файлдарды қайта оқып, есепті нөлден құрады және қайта тексереді. "
                      "Қолмен енгізілген, сақталмаған ескертулер өшеді."):
        refresh_report()
        st.rerun()
    st.session_state.setdefault("checked_at", datetime.now().strftime("%d.%m.%Y %H:%M:%S"))
    st.caption(f"Соңғы тексеру: {st.session_state['checked_at']}")
    mode = st.radio("Көзі", ["Сақталған деректер", "Файл жүктеу"], label_visibility="collapsed")
    ds = None
    hw_df = None  # ҮТ орындау уақыты (hw_time.csv)
    try:
        if mode == "Сақталған деректер":
            sets = sample_sets()
            name = st.selectbox("Кезең", list(sets), index=len(sets) - 1)
            ds = load_dir(sets[name])
            hw_df = hwt.load_hw_time_dir(sets[name])
        else:
            st.caption("BilimClass-тан жинаған деректеріңізді үлгі бойынша CSV етіп жүктеңіз.")
            f_meta = st.file_uploader("meta.json", type="json")
            f_t = st.file_uploader("teachers.csv", type="csv")
            f_c = st.file_uploader("classes.csv", type="csv")
            f_i = st.file_uploader("issues.csv (міндетті емес)", type="csv")
            f_h = st.file_uploader("hw_time.csv (міндетті емес)", type="csv")
            if f_t and f_c:
                meta = json.load(f_meta) if f_meta else {"period": "Кезең"}
                ds = build(meta, f_t.getvalue(), f_c.getvalue(), f_i.getvalue() if f_i else None)
                if f_h:
                    hw_df = hwt.load_hw_time(f_h.getvalue())
    except Exception as e:  # noqa: BLE001
        st.error(f"Деректерді оқу мүмкін болмады: {e}")

    st.divider()
    st.caption("Бос үлгілер")
    for fname, cols in (("teachers.csv", TEACHER_COLS), ("classes.csv", CLASS_COLS),
                        ("issues.csv", ISSUE_COLS), ("hw_time.csv", hwt.HW_TIME_COLS)):
        st.download_button(fname, pd.DataFrame(columns=cols).to_csv(index=False).encode("utf-8-sig"),
                           file_name=fname, mime="text/csv", key=f"tpl_{fname}")

if ds is not None:
    ds.hw_time = hw_df  # ескі data.py-де бұл өріс болмауы мүмкін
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

# ---------------- BilimClass сілтемесі ----------------
with st.container(border=True):
    url = st.text_input(
        "BilimClass сілтемесі",
        value=m.get("source_url", DEFAULT_URL),
        placeholder=DEFAULT_URL,
        help="«Мониторинг → Сабақтарды өткізу: мұғалімдер» бетінің сілтемесін қойыңыз. "
             "Сілтемеден оқу жылы анықталып, қажетті беттердің сілтемелері құрастырылады.",
    )
    base = parse_base(url)
    if base is None:
        st.error("Сілтеме bilimclass.kz сайтына тиесілі емес немесе оқу жылы жоқ. "
                 f"Үлгі: {DEFAULT_URL}")
    else:
        cols = st.columns(len(school_links(base)))
        for col, (label, href) in zip(cols, school_links(base).items()):
            col.link_button(label, href, width="stretch")
        st.caption("BilimClass-қа кіру ЭЦҚ/eGov арқылы болғандықтан, қосымша деректерді сайттан өзі "
                   "алмайды: беттерді ашып, сандарды CSV-ге енгізесіз. Сілтеме meta.json-ға сақталады.")
        if url != m.get("source_url"):
            new_meta = {**m, "source_url": url}
            st.download_button("Жаңа сілтемемен meta.json жүктеу",
                               json.dumps(new_meta, ensure_ascii=False, indent=1).encode("utf-8"),
                               "meta.json", "application/json")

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

tabs = st.tabs(["Ескертулер", "Мұғалімдер", "Пәндер", "Сыныптар", "Ескертулерді өңдеу", "Жүктеу",
                "ҮТ уақыты"])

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
            ids = dict(zip(ds.teachers["teacher"], ds.teachers["bilimclass_id"]))

            def _week(row):
                dt = pd.to_datetime(row["Күні"], format="%d.%m.%Y", errors="coerce")
                if pd.isna(dt):
                    return None
                monday = (dt - pd.Timedelta(days=dt.weekday())).strftime("%d.%m.%Y")
                return teacher_week_link(base, ids.get(row["Мұғалім"]), monday)

            d = d.assign(**{"Апталық кесте": d.apply(_week, axis=1)})
            st.dataframe(d, hide_index=True, width="stretch", column_config={
                "Апталық кесте": st.column_config.LinkColumn("Апталық кесте", display_text="ашу")})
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
    ids = dict(zip(ds.teachers["teacher"], ds.teachers["bilimclass_id"]))
    d = d.assign(BilimClass=[teacher_link(base, ids.get(n)) for n in d["Мұғалім"]])
    st.dataframe(d, hide_index=True, width="stretch", height=600, column_config={
        "BilimClass": st.column_config.LinkColumn("BilimClass", display_text="ашу")})

    st.subheader("Мұғалімнің сыныптары")
    who = st.selectbox("Мұғалім", rep.teachers["Мұғалім"])
    link = teacher_link(base, ids.get(who))
    if link:
        st.link_button(f"{who}: BilimClass мониторинг беті", link)
    elif base:
        st.caption("Бұл мұғалімнің BilimClass ID-і teachers.csv-те жоқ (bilimclass_id бағаны).")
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

# ---------------- ҮТ орындау уақыты ----------------
with tabs[6]:
    h = hw_df
    if h is None:
        st.info("hw_time.csv жоқ. КТЖ-дағы «Орындау уақыты (минутпен)» бағаны бойынша "
                "сынып × пән деректерін жүктеңіз (үлгі сол жақта).")
    else:
        hs = hwt.summary(h)
        a, b, c = st.columns(3)
        a.metric("ҮТ берілген сабақ", num(hs["homework"]))
        b.metric("Уақыты қойылған", num(hs["with_time"]), pct(hs["with_time"], hs["homework"]),
                 delta_color="off")
        c.metric("Уақыты қойылмаған", num(hs["no_time"]))
        st.write(hwt.lead(h))
        st.subheader("Сыныптар бойынша")
        st.dataframe(hwt.by_class(h), hide_index=True, width="stretch")
        st.subheader("Сынып × пән × мұғалім")
        f1, f2 = st.columns(2)
        only = f1.toggle("Тек уақыты қойылмағандар", value=True)
        cls_opts = ["Барлығы"] + list(hwt.by_class(h)["Сынып"])
        pick = f2.selectbox("Сынып ", cls_opts)
        tb = hwt.table(h, only_missing=only)
        if pick != "Барлығы":
            tb = tb[tb["Сынып"] == pick]
        st.dataframe(tb, hide_index=True, width="stretch", height=500)
        st.subheader("Мұғалімдер бойынша (уақыты қойылмағандар)")
        st.dataframe(hwt.by_teacher(h), hide_index=True, width="stretch")
