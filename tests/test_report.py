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
