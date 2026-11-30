"""応募書類（フェーズ3）のテスト

- 書類に使う事実に、推定の事実が入らないか
- 根拠の無い文・推定を根拠にした文が、機械の確認で見つかり、仕上がりから外れるか
- 掛け合いが「指摘が無くなったら止まる」「最大3往復で止まる」か
- デモの台本で、1往復目に差し戻し → 2往復目で仕上がり になるか
すべて架空の人物のデータ。LLM は呼ばない（デモの台本か、テスト用の差し替え）。
"""
from __future__ import annotations

import asyncio

import pytest

from app.agents.documents import runner
from app.agents.documents.demo import OVERCLAIM, DemoAgents
from app.agents.matcher.samples import SAMPLES
from app.db.models import Claim, Learning
from app.services import documents, factdb, jobs
from app.services.documents import DocumentError


@pytest.fixture
def career(db):
    """架空の経歴：確定の作業・ツール・成果、推定の作業、自己学習"""
    p = factdb.upsert_project(db, title="架空商事のAWS運用", employment_type="SES", start_ym="2022-04")
    task = factdb.add_task(db, project_id=p.id, description="障害対応の一次切り分け", ownership="主担当")
    vague = factdb.add_task(db, project_id=p.id, description="ネットワーク設計の補助", confidence="estimated")
    factdb.add_tool_usage(db, project_id=p.id, tool_name="CloudWatch", category="監視", depth="操作")
    ach = factdb.add_achievement(db, project_id=p.id, description="監視の誤検知を減らした", metric_value="月20件→5件")
    db.add(Learning(title="Terraform でVPCを構築", what_built="個人のAWSで練習"))
    db.commit()
    return {"project": p, "task": task, "vague": vague, "ach": ach}


@pytest.fixture
def run(monkeypatch, session_factory):
    """書類を作って、掛け合いのイベントをすべて集める"""
    monkeypatch.setattr(runner, "SessionLocal", session_factory)
    monkeypatch.setenv("DOCUMENT_DEMO_DELAY", "0")

    def _run(kind: str, agents=None, job_id=None, max_rounds=None) -> tuple[str, list[dict]]:
        with session_factory() as db:
            doc_id = documents.create_document(db, kind=kind, job_id=job_id).id

        async def collect():
            return [ev async for ev in runner.write_document(doc_id, agents or DemoAgents(), max_rounds)]

        return doc_id, asyncio.run(collect())

    return _run


# ---------- 事実と機械の確認 ----------
def test_document_facts_exclude_estimated(db, career):
    refs = {f["ref"] for f in documents.document_facts(db)}
    assert f"task:{career['task'].id}" in refs
    assert f"task:{career['vague'].id}" not in refs          # 推定の作業は書く側に見せない
    assert not any(r.startswith("vague:") for r in refs)


def test_check_refs_finds_missing_and_estimated_refs(db, career):
    facts = documents.document_facts(db)
    sections = [{"heading": "x", "sentences": [
        {"text": "障害対応を担当", "facts": [f"task:{career['task'].id}"]},
        {"text": "根拠なしの盛った文", "facts": []},
        {"text": "推定を根拠にした文", "facts": [f"vague:task:{career['vague'].id}"]},
        {"text": "貢献したいと考えています", "facts": [], "aspiration": True},
    ]}]
    got = {k: v["problem"] is None for k, v in documents.check_refs(facts, sections).items()}
    assert got == {"1-1": True, "1-2": False, "1-3": False, "1-4": True}


def test_pr_motivation_needs_job(db, career):
    with pytest.raises(DocumentError):
        documents.create_document(db, kind="pr_motivation")


def test_empty_career_is_rejected(db):
    with pytest.raises(DocumentError):
        documents.create_document(db, kind="resume_apply")


# ---------- 掛け合い（デモの台本） ----------
def test_demo_rejects_overclaim_then_finishes_in_two_rounds(run, career, session_factory):
    doc_id, events = run("resume_apply")
    types = [e["type"] for e in events]
    assert types[-2:] == ["document", "done"]
    checks = [e for e in events if e["type"] == "check"]
    reviews = [e for e in events if e["type"] == "review"]
    assert [c["rejected"] for c in checks] == [1, 0]           # 1往復目：盛った文が差し戻される
    assert [r["satisfied"] for r in reviews] == [False, True]

    doc = next(e for e in events if e["type"] == "document")["document"]
    assert doc["status"] == "done" and doc["rounds"] == 2
    texts = [s["text"] for sec in doc["sections"] for s in sec["sentences"]]
    assert OVERCLAIM not in texts
    assert any("誤検知" in t for t in texts)                    # 2往復目で成果が足された
    # 仕上がりの文は、すべて根拠付き（意欲の文を除く）
    assert all(s["facts"] or s["aspiration"] for sec in doc["sections"] for s in sec["sentences"])
    with session_factory() as db:
        assert db.query(Claim).filter(Claim.document_id == doc_id).count() == len(texts)


def test_pr_motivation_uses_job_as_evidence(run, career, session_factory):
    with session_factory() as db:
        job_id = jobs.create_job(db, raw_text=SAMPLES[0]["text"]).id
    _, events = run("pr_motivation", job_id=job_id)
    doc = next(e for e in events if e["type"] == "document")["document"]
    assert [sec["heading"] for sec in doc["sections"]] == ["自己PR", "志望動機"]
    refs = [f["ref"] for sec in doc["sections"] for s in sec["sentences"] for f in s["facts"]]
    assert f"job:{job_id}" in refs


class _NeverSatisfied(DemoAgents):
    """採用担当役が満足しない → 上限の往復数で止まるか"""

    async def review(self, message, ctx):
        r = await super().review(message, ctx)
        return r.model_copy(update={"satisfied": False})


def test_stops_at_max_rounds_and_drops_remaining_ng(run, career):
    _, events = run("resume_apply", agents=_NeverSatisfied(), max_rounds=3)
    assert len([e for e in events if e["type"] == "draft"]) == 3
    doc = next(e for e in events if e["type"] == "document")["document"]
    assert doc["rounds"] == 3


class _AlwaysOverclaims(DemoAgents):
    """毎回盛った文を入れる → 最後まで残った NG の文は仕上がりから外れるか"""

    async def write(self, message, ctx):
        d = await super().write(message, ctx)
        d.sections[0].sentences.append(runner.DraftSentence(text=OVERCLAIM, facts=["task:9999"]))
        return d


def test_remaining_ng_sentences_are_dropped(run, career):
    _, events = run("resume_apply", agents=_AlwaysOverclaims(), max_rounds=2)
    doc = next(e for e in events if e["type"] == "document")["document"]
    texts = [s["text"] for sec in doc["sections"] for s in sec["sentences"]]
    assert OVERCLAIM not in texts
    assert doc["droppedSentences"] >= 1


def test_interview_resume_details_related_projects(run, db, career, session_factory):
    # 希望職種「AWS運用」に関係するプロジェクトは詳しく、関係しないものは短く
    other = factdb.upsert_project(db, title="架空書店の店舗スタッフ", start_ym="2015-04", end_ym="2018-03")
    for d in ("レジ対応", "棚の整理", "発注"):
        factdb.add_task(db, project_id=other.id, description=d)
    factdb.save_preferences(db, desired_roles=["AWS運用"], salary_min=None, work_styles=[], locations=[],
                            employment_types=[], notes=None)
    _, events = run("resume_interview")
    doc = next(e for e in events if e["type"] == "document")["document"]
    assert doc["targetRole"] == "AWS運用"
    by_project = {sec["project"]: len(sec["sentences"]) for sec in doc["sections"] if sec["project"]}
    assert by_project[career["project"].id] > by_project[other.id]
    assert by_project[other.id] == 1


def test_error_marks_document_failed(run, career, session_factory):
    class _Broken(DemoAgents):
        async def check(self, message, ctx):
            raise RuntimeError("LLM が落ちた")

    doc_id, events = run("resume_apply", agents=_Broken())
    assert events[-2]["type"] == "error"
    with session_factory() as db:
        assert documents.get_document(db, doc_id).status == "failed"


# ---------- 強い言葉（主導など）は使わない ----------
def test_strong_word_detection():
    assert documents.strong_word("移行プロジェクトを主導しました") == "主導"
    assert documents.strong_word("チームをリードしました") == "リード"
    assert documents.strong_word("リードタイムを短縮しました") is None      # 技術用語は対象外
    assert documents.strong_word("自ら提案し、手順書を整備しました") is None


def test_trainee_stance_detection():
    """中途採用なので「研修で学ぶ」書き方は差し戻す（研修の講師などの経験は対象外）"""
    assert documents.avoid_note("貴社の研修で生成AIを学び、案件に携わりたいと考えています。") == documents.TRAINEE_NOTE
    assert documents.avoid_note("入社後は研修を通じて知識を身につけたいです。") == documents.TRAINEE_NOTE
    assert documents.avoid_note("先輩方に教えていただきながら成長したいです。") == documents.TRAINEE_NOTE
    assert documents.avoid_note("新人研修の講師を担当しました。") is None
    assert documents.avoid_note("これまでの経験を活かし、基盤の構築に取り組みたいと考えています。") is None
    assert documents.avoid_note("移行を主導しました。") == documents.SOFTEN_NOTE


class _SaysTraining(DemoAgents):
    """意欲の文に「貴社の研修で学び」を入れる → 要修正で差し戻され、最後まで残れば外れる"""

    async def write(self, message, ctx):
        d = await super().write(message, ctx)
        d.sections[-1].sentences.append(runner.DraftSentence(
            text="貴社の研修で生成AIを学び、案件に貢献したいと考えています。", facts=[], aspiration=True))
        return d


def test_trainee_stance_is_sent_back(run, career):
    _, events = run("resume_apply", agents=_SaysTraining(), max_rounds=2)
    checks = [c for e in events if e["type"] == "check" for c in e["checks"]]
    assert sum(1 for c in checks if c["note"] == documents.TRAINEE_NOTE) == 2
    doc = next(e for e in events if e["type"] == "document")["document"]
    assert not any("研修" in s["text"] for sec in doc["sections"] for s in sec["sentences"])


class _SaysLead(DemoAgents):
    """根拠はあるが「主導」を使う → 要修正で書き直させ、最後まで残れば外れる"""

    async def write(self, message, ctx):
        d = await super().write(message, ctx)
        task_ref = next(f["ref"] for f in ctx["facts"] if f["ref"].startswith("task:"))
        d.sections[0].sentences.append(runner.DraftSentence(text="障害対応の改善を主導しました。", facts=[task_ref]))
        return d


def test_strong_word_with_evidence_is_sent_back(run, career):
    _, events = run("resume_apply", agents=_SaysLead(), max_rounds=2)
    checks = [c for e in events if e["type"] == "check" for c in e["checks"]]
    flagged = [c for c in checks if c["verdict"] == "要修正" and "主導" in c["note"]]
    assert len(flagged) == 2                                   # 2往復とも差し戻し
    doc = next(e for e in events if e["type"] == "document")["document"]
    assert not any("主導" in s["text"] for sec in doc["sections"] for s in sec["sentences"])
