"""求人の採点まわりのテスト（③マッチング担当）

いちばん守りたいのは「盛らない」：
  - 合う理由は、実在する「使ってよい事実」を根拠に持つものだけを保存する
  - 推定の事実は、合う理由の根拠にできない（ギャップの vague にだけ使える）
"""
from __future__ import annotations

import asyncio

import pytest

from app.agents.matcher.demo import demo_match, parse
from app.agents.matcher.samples import SAMPLES
from app.db.models import Learning
from app.services import factdb, jobs
from app.services.jobs import JobError


@pytest.fixture
def career(db):
    """架空の経歴：確定の作業・ツール、推定の作業、自己学習"""
    p = factdb.upsert_project(db, title="架空商事のAWS運用", employment_type="SES", start_ym="2022-04")
    confirmed_task = factdb.add_task(db, project_id=p.id, description="障害対応の一次切り分け", ownership="主担当")
    vague_task = factdb.add_task(db, project_id=p.id, description="ネットワーク設計の補助", confidence="estimated")
    factdb.add_tool_usage(db, project_id=p.id, tool_name="CloudWatch", category="監視", depth="操作")
    factdb.add_tool_usage(db, project_id=p.id, tool_name="Linux", category="OS", depth="設定変更")
    db.add(Learning(title="Terraform でVPCを構築", what_built="個人のAWSで練習"))
    db.commit()
    return {"project": p, "task": confirmed_task, "vague": vague_task}


@pytest.fixture
def job(db):
    return jobs.create_job(db, raw_text=SAMPLES[0]["text"])


def test_matching_facts_marks_estimated_as_vague(db, career):
    facts = {f["ref"]: f for f in factdb.matching_facts(db)}
    assert f"task:{career['task'].id}" in facts
    assert f"task:{career['vague'].id}" not in facts           # 推定は「使ってよい事実」に入らない
    assert facts[f"vague:task:{career['vague'].id}"]["kind"] == "vague"
    assert any(f["kind"] == "learning" for f in facts.values())


def test_reason_without_valid_fact_is_dropped(db, career, job):
    m = jobs.save_match(
        db, job, score=90, summary="", model="test",
        reasons=[
            {"text": "障害対応の経験", "facts": [f"task:{career['task'].id}"]},       # OK
            {"text": "存在しない事実", "facts": ["task:9999"]},                       # 捨てる
            {"text": "根拠なし", "facts": []},                                        # 捨てる
            {"text": "推定を根拠にした", "facts": [f"vague:task:{career['vague'].id}"]},  # 捨てる
        ],
        gaps=[],
    )
    assert [r["text"] for r in m.reasons] == ["障害対応の経験"]
    assert m.reasons[0]["facts"][0]["label"].endswith("障害対応の一次切り分け")
    assert m.dropped_reasons == 3


def test_score_is_capped_when_no_reason_has_evidence(db, career, job):
    m = jobs.save_match(db, job, score=95, summary="", model="test",
                        reasons=[{"text": "なんとなく合う", "facts": []}], gaps=[])
    assert m.score == 30


def test_score_is_clamped(db, career, job):
    m = jobs.save_match(db, job, score=180, summary="", model="test",
                        reasons=[{"text": "障害対応", "facts": [f"task:{career['task'].id}"]}], gaps=[])
    assert m.score == 100


def test_gap_kind_needs_matching_evidence(db, career, job):
    learn_ref = next(f["ref"] for f in factdb.matching_facts(db) if f["kind"] == "learning")
    m = jobs.save_match(
        db, job, score=50, summary="", model="test", reasons=[],
        gaps=[
            {"text": "Terraform", "kind": "learning", "facts": [learn_ref]},           # OK
            {"text": "Kubernetes", "kind": "learning", "facts": []},                   # 根拠なし → missing
            {"text": "ネットワーク", "kind": "vague", "facts": [f"vague:task:{career['vague'].id}"]},  # OK
            {"text": "顧客折衝", "kind": "vague", "facts": [f"task:{career['task'].id}"]},  # 確定の事実は vague の根拠にならない → missing
        ],
    )
    assert [g["kind"] for g in m.gaps] == ["learning", "missing", "vague", "missing"]


def test_update_parsed_keeps_existing_and_ignores_bad_salary(db, job):
    jobs.update_parsed(db, job, {"title": "運用エンジニア", "salary_min": 550, "salary_max": "abc"})
    jobs.update_parsed(db, job, {"title": "", "salary_min": -5})
    assert job.title == "運用エンジニア"
    assert job.salary_min == 550 and job.salary_max is None


def test_feedback_records_score_at_time(db, career, job):
    jobs.save_match(db, job, score=72, summary="", model="test",
                    reasons=[{"text": "障害対応", "facts": [f"task:{career['task'].id}"]}], gaps=[])
    fb = jobs.add_feedback(db, job.id, rating="down", reason="出社が多い")
    assert fb.score_at_time == 72
    assert jobs.recent_feedback(db)[0]["reason"] == "出社が多い"
    with pytest.raises(JobError):
        jobs.add_feedback(db, job.id, rating="meh", reason=None)


def test_short_job_text_is_rejected(db):
    with pytest.raises(JobError):
        jobs.create_job(db, raw_text="短すぎる")


def test_demo_parses_samples():
    p = parse(SAMPLES[0]["text"])
    assert p.title == "AWSクラウド運用エンジニア"
    assert p.company == "株式会社サンプルクラウド"
    assert (p.salary_min, p.salary_max) == (550, 700)
    assert len(p.required_skills) == 3 and "Terraform" in p.preferred_skills[0]


def test_demo_match_end_to_end(db, career, job):
    """デモの採点結果も、本物と同じ保存のルールを通る（根拠はすべて実在する）"""
    result = asyncio.run(demo_match(job.raw_text, factdb.matching_facts(db)))
    m = jobs.save_match(
        db, job, score=result.score, summary=result.summary, model="demo",
        reasons=[r.model_dump() for r in result.reasons], gaps=[g.model_dump() for g in result.gaps],
    )
    assert m.dropped_reasons == 0
    assert m.reasons and all(r["facts"] for r in m.reasons)
    assert any(g["kind"] == "learning" for g in m.gaps)   # Terraform は自己学習で補える
    d = jobs.job_to_dict(jobs.get_job(db, job.id))
    assert d["scored"] and d["score"] == m.score


def test_score_job_event_is_camel_case(monkeypatch, session_factory, career):
    """SSE で送る求人は、画面の型（JobItem・camelCase）と同じ形にする"""
    import app.agents.matcher.runner as runner

    monkeypatch.setattr(runner, "SessionLocal", session_factory)
    monkeypatch.setattr(runner, "provider", lambda: "demo")
    with session_factory() as s:
        job_id = jobs.create_job(s, raw_text=SAMPLES[0]["text"]).id

    async def collect():
        return [ev async for ev in runner.score_job(job_id)]

    events = asyncio.run(collect())
    assert [e["type"] for e in events] == ["status", "status", "job", "done"]
    job = events[2]["job"]
    assert "reasonDetails" in job and "workStyle" in job and "reason_details" not in job


# ---- 希望条件（設定画面） ----
def test_preferences_roundtrip_and_validation(db):
    assert factdb.desired_conditions(db) == {}          # 未登録なら空（採点では10点）
    saved = factdb.save_preferences(
        db, desired_roles=["AWSエンジニア", " ", "AWSエンジニア"], salary_min=600,
        work_styles=["フルリモート", "ずっと家"], locations=["東京"], employment_types=["正社員"], notes="  夜勤は避けたい ",
    )
    assert saved["desired_roles"] == ["AWSエンジニア"]   # 空・重複を除く
    assert saved["work_styles"] == ["フルリモート"]       # 決まった選択肢だけ
    assert saved["notes"] == "夜勤は避けたい"
    assert factdb.desired_conditions(db)["年収の下限（万円）"] == 600
    with pytest.raises(factdb.FactDbError):
        factdb.save_preferences(db, desired_roles=[], salary_min=0, work_styles=[], locations=[], employment_types=[], notes=None)


def test_demo_conditions_score_and_gaps():
    from app.agents.matcher.demo import check_conditions

    job = parse(SAMPLES[2]["text"])   # 渋谷・原則出社・500〜650万円
    assert check_conditions(job, {}) == (10, [])
    prefs = {"desired_roles": [], "salary_min": 700, "work_styles": ["フルリモート", "リモート併用"],
             "locations": ["大阪"], "employment_types": ["正社員"], "notes": None}
    score, gaps = check_conditions(job, prefs)
    assert score == 5                                   # 4項目中、雇用形態だけ合う
    assert all(g.text.startswith("希望条件：") and g.kind == "missing" for g in gaps) and len(gaps) == 3
