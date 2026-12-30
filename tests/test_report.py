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
