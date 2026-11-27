"""
求人・採点・フィードバックの読み書き（③マッチング担当と API の両方から使う）

経歴DBの事実は factdb.py を通して読む（このファイルは経歴DBに書き込まない）。
採点の「合う理由」は、実在する「使ってよい事実」を根拠に持つものだけを保存する。
根拠のない理由は捨て、その数を dropped_reasons に残す（盛らない原則を、プロンプトだけでなくコードでも守る）。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import JOB_STATUS, RATING, Job, JobFeedback, JobMatch
from app.services import factdb
from app.services.factdb import FACT_KIND_LEARNING, FACT_KIND_USABLE, FACT_KIND_VAGUE

GAP_KINDS = ("missing", "learning", "vague")

# 理由・ギャップの種類ごとに、根拠として使ってよい事実の種類
_REASON_FACT_KINDS = (FACT_KIND_USABLE, FACT_KIND_LEARNING)
_GAP_FACT_KINDS = {
    "missing": (),                                   # 経験が無い：根拠の事実は無い
    "learning": (FACT_KIND_LEARNING,),               # 自己学習で補える
    "vague": (FACT_KIND_VAGUE,),                     # 推定の事実がある：面談で「曖昧」と伝える
}


class JobError(ValueError):
    """求人の操作でルールに合わないとき"""


def _next_job_id(db: Session) -> str:
    ids = db.scalars(select(Job.id)).all()
    nums = [int(i[1:]) for i in ids if i[1:].isdigit()]
    return f"J{(max(nums) if nums else 0) + 1:03d}"


def create_job(db: Session, *, raw_text: str, source: str = "manual") -> Job:
    text = raw_text.strip()
    if len(text) < 20:
        raise JobError("求人の本文が短すぎます（20文字以上を貼り付けてください）")
    job = Job(id=_next_job_id(db), raw_text=text, source=source)
    db.add(job)
    db.commit()
    return job


def get_job(db: Session, job_id: str) -> Job:
    job = db.scalar(
        select(Job)
        .where(Job.id == job_id)
        .options(selectinload(Job.matches), selectinload(Job.feedback))
        .execution_options(populate_existing=True)
    )
    if not job:
        raise JobError(f"求人 {job_id} が見つかりません")
    return job


def list_jobs(db: Session, *, include_archived: bool = False) -> list[Job]:
    q = select(Job).options(selectinload(Job.matches), selectinload(Job.feedback))
    if not include_archived:
        q = q.where(Job.status != "archived")
    jobs = list(db.scalars(q.execution_options(populate_existing=True)))
    # 点数の高い順（未採点は最後）、同点なら新しい順
    return sorted(jobs, key=lambda j: ((m.score if (m := latest_match(j)) else -1), j.id), reverse=True)


def latest_match(job: Job) -> Optional[JobMatch]:
    return job.matches[-1] if job.matches else None


def latest_feedback(job: Job) -> Optional[JobFeedback]:
    return job.feedback[-1] if job.feedback else None


def update_parsed(db: Session, job: Job, parsed: dict) -> Job:
    """②解析の結果（求人の項目）を保存する。空の値は「読み取れなかった」として既存の値を消さない"""
    fields = (
        "title", "company", "location", "work_style", "employment_type",
        "salary_text", "salary_min", "salary_max", "required_skills", "preferred_skills", "summary",
    )
    for f in fields:
        v = parsed.get(f)
        if v in (None, "", []):
            continue
        if f in ("salary_min", "salary_max"):
            try:
                v = int(v)
            except (TypeError, ValueError):
                continue
            if not 0 < v < 100000:  # 万円。おかしな値は捨てる
                continue
        if f in ("required_skills", "preferred_skills"):
            v = [str(s).strip() for s in v if str(s).strip()][:20]
        setattr(job, f, v)
    db.commit()
    return job


def save_match(
    db: Session, job: Job, *, score: int, summary: str, reasons: list[dict], gaps: list[dict], model: str
) -> JobMatch:
    """採点を保存する。根拠の参照IDは経歴DBで確かめ、根拠の無い「合う理由」は捨てる"""
    facts = factdb.matching_facts(db)

    kept_reasons, dropped = [], 0
    for r in reasons:
        text = str(r.get("text", "")).strip()
        refs = factdb.resolve_fact_refs(facts, list(r.get("facts") or []), _REASON_FACT_KINDS)
        if not text or not refs:
            dropped += 1
            continue
        kept_reasons.append({"text": text, "facts": refs})

    kept_gaps = []
    for g in gaps:
        text = str(g.get("text", "")).strip()
        kind = g.get("kind") if g.get("kind") in GAP_KINDS else "missing"
        if not text:
            continue
        refs = factdb.resolve_fact_refs(facts, list(g.get("facts") or []), _GAP_FACT_KINDS[kind])
        # 「学習で補える」「曖昧」と言うなら根拠が要る。無ければ「経験なし」として扱う
        if kind != "missing" and not refs:
            kind = "missing"
        kept_gaps.append({"text": text, "kind": kind, "facts": refs})

    try:
        score = int(score)
    except (TypeError, ValueError):
        score = 0
    score = max(0, min(100, score))
    # 根拠のある理由が1つも無いのに高い点数は付けない（盛りすぎ防止）
    if not kept_reasons:
        score = min(score, 30)

    m = JobMatch(
        job_id=job.id, score=score, summary=(summary or "").strip() or None,
        reasons=kept_reasons, gaps=kept_gaps, dropped_reasons=dropped, model=model,
    )
    db.add(m)
    db.commit()
    db.refresh(job)
    return m


def add_feedback(db: Session, job_id: str, *, rating: str, reason: Optional[str]) -> JobFeedback:
    if rating not in RATING:
        raise JobError(f"rating は {RATING} のどれか")
    job = get_job(db, job_id)
    m = latest_match(job)
    fb = JobFeedback(
        job_id=job.id, rating=rating, reason=(reason or "").strip() or None,
        score_at_time=m.score if m else None,
    )
    db.add(fb)
    db.commit()
    return fb


def set_status(db: Session, job_id: str, status: str) -> Job:
    if status not in JOB_STATUS:
        raise JobError(f"status は {JOB_STATUS} のどれか")
    job = get_job(db, job_id)
    job.status = status
    db.commit()
    return job


def recent_feedback(db: Session, limit: int = 10) -> list[dict]:
    """最近の👍👎（採点のプロンプトに「好みのヒント」として渡す）"""
    rows = db.execute(
        select(JobFeedback, Job)
        .join(Job, Job.id == JobFeedback.job_id)
        .order_by(JobFeedback.id.desc())
        .limit(limit)
    ).all()
    return [
        {"job": j.title or j.id, "rating": fb.rating, "reason": fb.reason, "scoreAtTime": fb.score_at_time}
        for fb, j in rows
    ]


def count_jobs(db: Session) -> dict[str, int]:
    """ダッシュボード用の件数"""
    today = datetime.now(timezone.utc).date()
    jobs = list_jobs(db)
    return {
        "total": len(jobs),
        "today": sum(1 for j in jobs if j.created_at and j.created_at.date() == today),
        "recommended": sum(1 for j in jobs if (m := latest_match(j)) and m.score >= 80),
        "applied": sum(1 for j in jobs if j.status == "applied"),
    }


def _salary(job: Job) -> str:
    if job.salary_text:
        return job.salary_text
    if job.salary_min and job.salary_max:
        return f"{job.salary_min}〜{job.salary_max}万円"
    if job.salary_min:
        return f"{job.salary_min}万円〜"
    return "年収の記載なし"


def job_to_dict(job: Job) -> dict:
    """画面用（schemas.JobItem の形）"""
    m = latest_match(job)
    fb = latest_feedback(job)
    reasons = (m.reasons or []) if m else []
    gaps = (m.gaps or []) if m else []
    skills = (job.required_skills or []) + (job.preferred_skills or [])
    return {
        "id": job.id,
        "title": job.title or "（職種を読み取れませんでした）",
        "company": job.company or "会社名なし",
        "location": job.location or "勤務地の記載なし",
        "work_style": job.work_style or "働き方の記載なし",
        "salary": _salary(job),
        "score": m.score if m else 0,
        "reasons": [r["text"] for r in reasons],
        "gaps": [g["text"] for g in gaps],
        # タグは短いスキル名だけ（「AWSでの運用経験（EC2…）」のような長い条件はカードが崩れるので出さない）
        "tags": [x for x in skills if len(x) <= 12][:4],
        "status": job.status if job.status != "archived" else "reviewing",
        "posted_at": (job.created_at or datetime.now(timezone.utc)).isoformat(),
        # ここから /jobs 画面用の詳しい情報
        "scored": m is not None,
        "match_summary": m.summary if m else None,
        "reason_details": reasons,
        "gap_details": gaps,
        "dropped_reasons": m.dropped_reasons if m else 0,
        "required_skills": job.required_skills or [],
        "preferred_skills": job.preferred_skills or [],
        "employment_type": job.employment_type,
        "summary": job.summary,
        "feedback": {"rating": fb.rating, "reason": fb.reason} if fb else None,
        "scored_at": m.created_at.isoformat() if m and m.created_at else None,
        "scored_by": m.model if m else None,
    }

