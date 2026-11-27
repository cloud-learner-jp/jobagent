"""
リポジトリ解析担当：自己学習に付けた GitHub のリポジトリを読み、書類の「自己研鑽」の材料を作る

流れ：GitHub の API で材料を集める（services/github_repo）→ LLM（またはデモ）で整理 → learning_links.analysis に保存
- AI の痕跡（ai_evidence）はプログラムが見つけたものをそのまま保存する（LLM の文章とは別に残す）
- 解析に失敗しても、前回の結果は消さない（analysis_error に理由だけ残す）
"""
from __future__ import annotations

from typing import Optional, Protocol

from pydantic import BaseModel, Field

from app.agents.llm import build_model, env_int, model_name, provider
from app.agents.repo_analyzer import prompts
from app.db.models import LearningLink
from app.db.session import SessionLocal
from app.services import factdb, github_repo


class RepoSummary(BaseModel):
    summary: str = Field(description="何を作ったか（1〜2文）")
    features: list[str] = Field(default_factory=list, description="主な機能（3〜6個）")
    technologies: list[str] = Field(default_factory=list, description="使った技術（最大12個）")
    learned: list[str] = Field(default_factory=list, description="実装から読み取れる、身につけた技術・設計（3〜6個）")
    ai_usage: str = Field(default="", description="AI の使い方（痕跡が無ければ空文字）")


class Analyzer(Protocol):
    async def analyze(self, message: str, materials: dict) -> RepoSummary: ...


class LlmAnalyzer:
    async def analyze(self, message: str, materials: dict) -> RepoSummary:
        model = build_model(env_int("REPO_ANALYZER_MAX_TOKENS", 2000))
        result = None
        messages = [{"role": "user", "content": [{"text": message}]}]
        async for ev in model.structured_output(RepoSummary, messages, system_prompt=prompts.ANALYZER_SYSTEM):
            if "output" in ev:
                result = ev["output"]
        if result is None:
            raise RuntimeError("LLM から結果を受け取れませんでした")
        return result


def default_analyzer() -> Analyzer:
    if provider() == "demo":
        from app.agents.repo_analyzer.demo import DemoAnalyzer

        return DemoAnalyzer()
    return LlmAnalyzer()


def build_analysis(materials: dict, summary: RepoSummary) -> dict:
    """保存する形：LLM の整理 ＋ プログラムで確かめた事実（期間・件数・AI の痕跡など）"""
    langs = materials["languages"]
    return {
        **summary.model_dump(),
        "full_name": materials["full_name"],
        "html_url": materials["html_url"],
        "private": materials["private"],
        "description": materials["description"],
        "languages": [k for k, _ in sorted(langs.items(), key=lambda x: -x[1])][:6],
        "commit_count": materials["commit_count"],
        "first_commit_at": materials["first_commit_at"],
        "last_commit_at": materials["last_commit_at"],
        "period": github_repo.period_text(materials),
        "authors": materials["authors"],
        "owner": materials["owner"],
        "fork": materials["fork"],
        "own_commits": materials["own_commits"],
        "sampled_commits": materials["sampled_commits"],
        "authorship": github_repo.authorship_text(materials),
        "ai_evidence": materials["ai_evidence"],
    }


async def analyze_link(
    learning_id: int, link_id: int, *, analyzer: Optional[Analyzer] = None, transport=None,
) -> dict:
    """1つの URL を解析して保存し、自己学習（画面用の形）を返す。読めなければ RepoError"""
    with SessionLocal() as db:
        link = db.get(LearningLink, link_id)
        if link is None or link.learning_id != learning_id:
            raise github_repo.RepoError("URL が見つかりません")
        parsed = github_repo.parse_github_url(link.url)
        if parsed is None:
            raise github_repo.RepoError("GitHub のリポジトリ以外の URL は、解析しません（リンクとして登録だけしています）")
        try:
            materials = await github_repo.collect(*parsed, transport=transport)
            summary = await (analyzer or default_analyzer()).analyze(
                prompts.build_message(github_repo.materials_text(materials)), materials)
        except github_repo.RepoError as e:
            factdb.save_link_analysis(db, link, error=str(e))
            raise
        except Exception as e:  # LLM の失敗など。理由を残して画面に出す
            factdb.save_link_analysis(db, link, error=f"解析に失敗しました：{type(e).__name__}")
            raise github_repo.RepoError(f"解析に失敗しました：{e}") from e
        factdb.save_link_analysis(db, link, analysis=build_analysis(materials, summary), model=model_name())
        return factdb.learning_to_dict(link.learning)
