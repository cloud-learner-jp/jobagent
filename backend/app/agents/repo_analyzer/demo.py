"""
デモモードのリポジトリ解析（API キー無しで画面を確認するための、簡単な決まりごとによる整理）

- 作ったもの：説明、無ければ README の最初の段落
- 主な機能：README の箇条書き
- 使った技術：言語 ＋ 依存ファイルに名前があるよく知られたライブラリ
- AI の使い方：プログラムが見つけた痕跡から定型文
"""
from __future__ import annotations

import re

from app.agents.repo_analyzer.runner import RepoSummary

# 依存ファイルの中にこの名前があれば「使った技術」に入れる
KNOWN = ("fastapi", "flask", "django", "next", "react", "vue", "tailwindcss", "sqlalchemy", "boto3",
         "strands-agents", "anthropic", "langchain", "express", "terraform", "pytest", "typescript")


class DemoAnalyzer:
    async def analyze(self, message: str, materials: dict) -> RepoSummary:
        readme = materials.get("readme") or ""
        lines = [ln.strip() for ln in readme.splitlines()]
        paragraph = next((ln for ln in lines if ln and not ln.startswith(("#", "-", "*", "!", "[", "<", "|", "`"))), "")
        summary = materials.get("description") or paragraph or f"{materials['full_name']} のリポジトリ"
        # 箇条書きの行。マークダウンのリンク [文字](URL) は文字だけにする。リンクだけの行（参考資料の一覧など）は除く
        bullets = [re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"^[-*]\s+", "", ln))
                   for ln in lines if re.match(r"^[-*]\s+\S", ln) and not re.match(r"^[-*]\s+\[[^\]]*\]\([^)]*\)\s*$", ln)]
        features = bullets[:5]

        dep_text = "\n".join(materials.get("files", {}).values()).lower()
        techs = list(materials.get("languages", {}).keys())[:4]
        techs += [k for k in KNOWN if re.search(rf"(?<![\w-]){re.escape(k)}(?![\w-])", dep_text) and k not in techs]

        ev = materials.get("ai_evidence") or {}
        coding = [x["name"] for x in ev.get("coding_agents") or []]
        frameworks = [x["name"] for x in ev.get("agent_frameworks") or []]
        mine = materials.get("own_commits") != 0   # 0 件なら他の人のリポジトリ（読んで学習したもの）
        usage = []
        if coding:
            usage.append(f"{'・'.join(coding)} を使って開発しました。" if mine else f"このリポジトリでは {'・'.join(coding)} が使われています。")
        if frameworks:
            usage.append(f"{'・'.join(frameworks)} を使い、AI を組み込んだ仕組みを作りました。" if mine
                         else f"このリポジトリでは {'・'.join(frameworks)} が使われています。")
        if not mine:
            summary = f"{summary[:120]}（他の人が作ったリポジトリ）"
        return RepoSummary(
            summary=summary[:150], features=[f[:40] for f in features],
            technologies=techs[:12],
            learned=[f"{t} を使った実装" if mine else f"{t} の実装を読んで学習" for t in techs[:3]],
            ai_usage="".join(usage),
        )
