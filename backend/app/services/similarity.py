import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from ..models import InternshipTask


def get_previous_year_semester(semester: str) -> Optional[str]:
    """将诸如 '2026-2027-1' 的学期解析为一年前的同学期 '2025-2026-1'。"""
    m = re.match(r"^\s*(\d{4})-(\d{4})-(\d+)\s*$", semester or "")
    if not m:
        return None
    start_year = int(m.group(1))
    end_year = int(m.group(2))
    term = m.group(3)
    return f"{start_year - 1}-{end_year - 1}-{term}"


def _char_bigrams(text: str) -> set[str]:
    cleaned = re.sub(r"\s+", "", (text or "").lower())
    if not cleaned:
        return set()
    if len(cleaned) == 1:
        return {cleaned}
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


def _jaccard_bigram(a: str, b: str) -> float:
    sa = _char_bigrams(a)
    sb = _char_bigrams(b)
    if not sa and not sb:
        return 0.0
    union = sa | sb
    if not union:
        return 0.0
    return len(sa & sb) / len(union)


def _code_similarity(code_a: str, code_b: str) -> float:
    ca = (code_a or "").strip().lower()
    cb = (code_b or "").strip().lower()
    if not ca or not cb:
        return 0.0
    if ca == cb:
        return 1.0
    prefix_len = 0
    for ch1, ch2 in zip(ca, cb):
        if ch1 == ch2:
            prefix_len += 1
        else:
            break
    if prefix_len >= 4:
        return 0.8
    if prefix_len >= 2:
        return 0.4
    return 0.0


def compute_task_similarity(
    target_name: str,
    candidate_name: str,
    target_code: str = "",
    candidate_code: str = "",
) -> Dict[str, Any]:
    na = re.sub(r"\s+", "", (target_name or "").lower())
    nb = re.sub(r"\s+", "", (candidate_name or "").lower())

    seq_ratio = SequenceMatcher(None, na, nb).ratio() if (na or nb) else 0.0
    bigram_ratio = _jaccard_bigram(na, nb)
    code_ratio = _code_similarity(target_code, candidate_code)

    if (target_code or "").strip():
        raw = 0.55 * seq_ratio + 0.35 * bigram_ratio + 0.10 * code_ratio
    else:
        raw = 0.60 * seq_ratio + 0.40 * bigram_ratio

    score = round(raw * 100.0, 1)
    reasons = []
    if na and nb and na == nb:
        reasons.append("课程名称完全一致")
    elif seq_ratio >= 0.6 or bigram_ratio >= 0.5:
        reasons.append("课程名称高度相近")
    else:
        reasons.append("同为一年前同学期任务")
    if code_ratio >= 0.8:
        reasons.append("课程编号高度匹配")
    return {
        "similarity_score": score,
        "match_reason": "，".join(reasons),
    }


def recommend_previous_tasks(
    db: Session,
    semester: str,
    course_name: str,
    course_code: str = "",
) -> Dict[str, Any]:
    target_prev_semester = get_previous_year_semester(semester)
    if not target_prev_semester:
        return {
            "target_semester": None,
            "candidates": [],
            "recommended_task_id": None,
        }

    tasks = (
        db.query(InternshipTask)
        .filter(InternshipTask.semester == target_prev_semester)
        .order_by(InternshipTask.id.desc())
        .all()
    )

    candidates: List[Dict[str, Any]] = []
    for t in tasks:
        sim = compute_task_similarity(course_name, t.course_name, course_code, t.course_code)
        candidates.append(
            {
                "id": t.id,
                "semester": t.semester,
                "course_code": t.course_code,
                "course_name": t.course_name,
                "class_name": t.class_name,
                "student_count": t.student_count,
                "duration_weeks": t.duration_weeks,
                "responsible_teacher_name": t.responsible_teacher.name if t.responsible_teacher else "未指定",
                "similarity_score": sim["similarity_score"],
                "match_reason": sim["match_reason"],
                "is_recommended": False,
            }
        )

    candidates.sort(key=lambda x: (-x["similarity_score"], -x["id"]))
    recommended_id = None
    if candidates and candidates[0]["similarity_score"] >= 35.0:
        candidates[0]["is_recommended"] = True
        recommended_id = candidates[0]["id"]

    return {
        "target_semester": target_prev_semester,
        "candidates": candidates,
        "recommended_task_id": recommended_id,
    }
