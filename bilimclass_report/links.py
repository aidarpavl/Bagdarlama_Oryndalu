"""BilimClass сілтемелерін тексеру және құрастыру.

Пайдаланушы мониторинг бетінің сілтемесін қояды, мысалы:
https://www.bilimclass.kz/2026/monitoring/lessons/school

Сілтемеден оқу жылының сегменті (2026) алынады да, есепке қажет
басқа беттердің сілтемелері құрастырылады.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

DEFAULT_URL = "https://www.bilimclass.kz/2026/monitoring/lessons/school"
_HOSTS = {"bilimclass.kz", "www.bilimclass.kz"}


def parse_base(url: str) -> str | None:
    """Сілтемеден https://www.bilimclass.kz/<жыл> базасын қайтарады.

    Сілтеме BilimClass-қа тиесілі болмаса немесе жыл сегменті табылмаса – None.
    """
    url = (url or "").strip()
    if not url:
        return None
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    u = urlparse(url)
    if u.hostname not in _HOSTS:
        return None
    m = re.match(r"^/(\d{4})(/|$)", u.path)
    if not m:
        return None
    return f"https://www.bilimclass.kz/{m.group(1)}"


def school_links(base: str) -> dict[str, str]:
    return {
        "Сабақтардың өткізілуін бақылау": f"{base}/monitoring/lessons/school",
        "Тоқсанның аяқталуын бақылау": f"{base}/monitoring/quarter-completion",
        "Мұғалімдердің апталық кестесі": f"{base}/monitoring/weekly-workload-teachers",
        "БЖБ/ТЖБ мониторингі": f"{base}/monitoring/exams",
        "Журналдардың өзгеруін бақылау": f"{base}/monitoring/journals-changes",
    }


def _valid_id(teacher_id) -> bool:
    if teacher_id is None:
        return False
    try:
        return int(teacher_id) > 0
    except (TypeError, ValueError):  # pd.NA, бос жол, мәтін
        return False


def teacher_link(base: str, teacher_id) -> str | None:
    """Мұғалімнің пән/сынып бөлінісі бар мониторинг беті."""
    if not base or not _valid_id(teacher_id):
        return None
    return f"{base}/monitoring/lessons/school/{int(teacher_id)}"


def teacher_week_link(base: str, teacher_id, monday: str) -> str | None:
    """Мұғалімнің апталық кестесі. monday – ДД.АА.ЖЖЖЖ (аптаның дүйсенбісі)."""
    if not base or not _valid_id(teacher_id):
        return None
    return f"{base}/monitoring/weekly-workload-teachers/{monday}/preview/{int(teacher_id)}"
