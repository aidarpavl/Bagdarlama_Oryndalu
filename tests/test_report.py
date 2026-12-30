from pathlib import Path

from streamlit.testing.v1 import AppTest

from bilimclass_report import build_report, load_dir, to_docx, to_xlsx, validate

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "q2_2026"


def test_q2_totals_are_consistent():
    ds = load_dir(DATA)
    assert validate(ds) == []
    r = build_report(ds)
    s = r.summary
    assert (s["teachers"], s["planned"], s["held"]) == (51, 6824, 6823)
    assert (s["graded_total"] - s["graded"], s["homework_total"] - s["homework"]) == (4, 2)
    assert len(r.issues["no_grade"]) == 4 and len(r.issues["no_homework"]) == 2


def test_exports():
    ds = load_dir(DATA)
    r = build_report(ds)
    assert to_docx(ds, r)[:2] == b"PK"
    assert to_xlsx(ds, r)[:2] == b"PK"


def test_streamlit_app_runs():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    assert "99,9%" in [m.value for m in at.metric]


def test_links():
    from bilimclass_report.links import parse_base, teacher_link, teacher_week_link
    assert parse_base("https://www.bilimclass.kz/2026/monitoring/lessons/school") == "https://www.bilimclass.kz/2026"
    assert parse_base("bilimclass.kz/2027/monitoring") == "https://www.bilimclass.kz/2027"
    assert parse_base("https://example.com/2026/x") is None
    assert parse_base("https://www.bilimclass.kz/monitoring") is None
    b = "https://www.bilimclass.kz/2026"
    assert teacher_link(b, 96058279).endswith("/monitoring/lessons/school/96058279")
    assert teacher_week_link(b, 96058279, "21.12.2026").endswith("/21.12.2026/preview/96058279")
    assert teacher_link(b, None) is None


def test_app_shows_link_buttons_and_rejects_bad_url():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert at.text_input[0].value.startswith("https://www.bilimclass.kz/2026")
    at.text_input[0].set_value("https://example.com/x").run()
    assert not at.exception and at.error


def test_hw_time_tables():
    from bilimclass_report import hw_time as hwt
    csv = ("class,subject,teacher,lessons,homework,homework_no_time\n"
           "5А,Математика,Айтбай А.,54,54,54\n"
           "5А,Қазақ тілі,Кабылова Б.,23,23,0\n"
           "5Ә,Физика,Исадилова Г.,30,30,5\n").encode()
    df = hwt.load_hw_time(csv)
    assert hwt.validate_hw_time(df) == []
    s = hwt.summary(df)
    assert (s["homework"], s["no_time"], s["with_time"]) == (107, 59, 48)
    bc = hwt.by_class(df)
    assert list(bc["Сынып"]) == ["5А", "5Ә"]  # сандық ретпен
    assert list(bc["Уақыты қойылмаған"]) == [54, 5]
    t = hwt.table(df, only_missing=True)
    assert len(t) == 2 and set(t["Уақыт қойылды ма"]) == {"Қойылмаған", "Жартылай"}
    assert hwt._class_key("5Ә") < hwt._class_key("5Б") < hwt._class_key("10А")
    assert list(hwt.by_teacher(df)["Мұғалім"]) == ["Айтбай А.", "Исадилова Г."]


def test_refresh_button_rebuilds_report():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    btn = [b for b in at.button if "жаңарту" in b.label][0]
    btn.click().run()
    assert not at.exception
    assert "99,9%" in [m.value for m in at.metric]
    assert any("Соңғы тексеру" in c.value for c in at.caption)
