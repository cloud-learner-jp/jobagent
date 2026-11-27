"""
インタビュー担当が使うツール群

ツールの戻り値は JSON 文字列。
  - "result"：LLM が読む結果
  - "ui"    ：画面に送るイベント（保存した事実・選択肢など）
ストリーミング処理（runner.py）が "ui" を取り出して SSE で画面に流す。
"""
from __future__ import annotations

import json
from typing import Any, Optional

from strands import tool

from app.db.session import SessionLocal
from app.services import factdb
from app.services.factdb import CONF_LABEL, FactDbError


def _ok(result: Any, ui: Optional[dict] = None) -> str:
    return json.dumps({"result": result, "ui": ui}, ensure_ascii=False, default=str)


def _err(e: Exception) -> str:
    return json.dumps({"error": str(e)}, ensure_ascii=False)


def _saved(
    kind: str, label: str, confidence: Optional[str], project_id: Optional[str],
    initiative: Optional[str] = None,
) -> dict:
    return {
        "type": "saved",
        "kind": kind,
        "label": label,
        "confidence": confidence,
        "confidenceLabel": CONF_LABEL.get(confidence or "", ""),
        "projectId": project_id,
        # 作業の自主性（自主提案 / 指示 / 不明）。画面のアバターの反応（劇画テーマのフキダシ）に使う
        "initiative": initiative,
    }


def build_tools(session_id: str) -> list:
    """セッションごとにツールを作る（インタビュー履歴にセッションIDを残すため）"""

    @tool
    def list_projects() -> str:
        """記録済みのプロジェクトと、その作業・ツール・成果の一覧を返す。インタビュー開始時に必ず呼ぶ。"""
        with SessionLocal() as db:
            return _ok([factdb.project_to_dict(p) for p in factdb.list_projects(db)])

    @tool
    def save_project(
        title: str = "",
        project_id: str = "",
        company: str = "",
        client_industry: str = "",
        employment_type: str = "",
        start_ym: str = "",
        end_ym: str = "",
        period_confidence: str = "",
        role: str = "",
        team_size: int = 0,
        team_size_is_estimate: bool = False,
        summary: str = "",
        confidence: str = "",
        source: str = "",
    ) -> str:
        """プロジェクトを新規作成、または project_id を指定して更新する。

        更新するときは、変えたい項目だけを渡す（ほかの項目は空のままでよい。空の項目は変わらない）。
        プロジェクト全体の confidence は更新で下がらない。一部の項目があいまいなら、
        期間は period_confidence、人数は team_size_is_estimate で表す。

        Args:
            title: プロジェクト名（例: 金融系システムのAWS運用）。新規作成時は必須
            project_id: 更新する場合のID（例: P001）。新規作成時は空
            company: 所属会社（ユーザーが望まなければ空）
            client_industry: 客先の業界（例: 金融）
            employment_type: 正社員 / SES / 派遣 / 業務委託 / アルバイト / その他
            start_ym: 開始年月 'YYYY-MM'
            end_ym: 終了年月 'YYYY-MM'。現在も続いていれば空
            period_confidence: 期間の確からしさ confirmed / recalled / estimated
            role: 立場・役割（例: 運用担当・一次対応）
            team_size: チーム人数。不明なら 0
            team_size_is_estimate: 人数が概数なら true
            summary: 概要（ユーザーの言葉を要約）。人数・期間など専用の項目がある情報は入れない
            confidence: プロジェクト全体の確からしさ。新規作成時に指定（空なら confirmed）。更新時は通常は空
            source: memory / document / ai_suggested。新規作成時に指定（空なら memory）。更新しても変わらない
        """
        try:
            with SessionLocal() as db:
                p = factdb.upsert_project(
                    db, project_id=project_id or None, title=title or None,
                    company=company, client_industry=client_industry,
                    employment_type=employment_type, start_ym=start_ym, end_ym=end_ym,
                    period_confidence=period_confidence, role=role,
                    team_size=team_size or None,
                    team_size_is_estimate=team_size_is_estimate if team_size else None,
                    summary=summary, confidence=confidence, source=source, session_id=session_id,
                )
                result: dict = {"project_id": p.id}
                if project_id and confidence and confidence != p.confidence:
                    # ラベルを据え置いたことを LLM に伝え、「想起で保存しました」などと誤って言わせない
                    labels = factdb.project_to_dict(p)["fieldLabels"]
                    detail = "、".join(
                        f"{k}: {v['confidence']}{'（概数）' if v['approximate'] else ''}" for k, v in labels.items()
                    ) or "なし"
                    result["note"] = (
                        f"プロジェクト全体の確からしさは {p.confidence} のまま据え置き、"
                        f"今回の項目に個別のラベルを付けました。項目ごとのラベル: {detail}"
                    )
                return _ok(result, _saved("project", f"{p.id} {p.title}", p.confidence, p.id))
        except FactDbError as e:
            return _err(e)

    @tool
    def save_task(
        project_id: str,
        description: str,
        phase: str = "",
        ownership: str = "",
        initiative: str = "",
        frequency: str = "",
        confidence: str = "confirmed",
        source: str = "memory",
    ) -> str:
        """プロジェクト内で実際に行った作業を1件記録する。

        Args:
            project_id: プロジェクトID（例: P001）
            description: 作業内容（例: CloudWatchアラームの一次切り分け）
            phase: 要件定義 / 設計 / 構築 / 開発 / テスト / 運用 / 保守 / 障害対応 / 改善 / その他
            ownership: 主担当 / 分担 / 補助 / 見学のみ
            initiative: 自主提案 / 指示 / 不明
            frequency: 頻度（例: 毎日、月1回）
            confidence: confirmed / recalled / estimated
            source: memory / document / ai_suggested
        """
        try:
            with SessionLocal() as db:
                t = factdb.add_task(
                    db, project_id=project_id, description=description, phase=phase,
                    ownership=ownership, initiative=initiative, frequency=frequency,
                    confidence=confidence, source=source,
                )
                return _ok({"task_id": t.id},
                           _saved("task", t.description, t.confidence, project_id, t.initiative))
        except FactDbError as e:
            return _err(e)

    @tool
    def update_task(
        task_id: int,
        ownership: str = "",
        initiative: str = "",
        phase: str = "",
        frequency: str = "",
        confidence: str = "",
    ) -> str:
        """記録済みの作業に、立場（ownership）や自主性（initiative）などを追記する。

        Args:
            task_id: 作業ID（list_projects で確認）
            ownership: 主担当 / 分担 / 補助 / 見学のみ
            initiative: 自主提案 / 指示 / 不明
            phase: 工程
            frequency: 頻度
            confidence: confirmed / recalled / estimated
        """
        try:
            with SessionLocal() as db:
                t = factdb.update_task(
                    db, task_id=task_id, ownership=ownership, initiative=initiative,
                    phase=phase, frequency=frequency, confidence=confidence, session_id=session_id,
                )
                detail = " / ".join(x for x in [t.ownership, t.initiative] if x)
                return _ok({"task_id": t.id},
                           _saved("task", f"{t.description}（{detail}）", t.confidence, t.project_id,
                                  t.initiative))
        except FactDbError as e:
            return _err(e)

    @tool
    def save_tool_usage(
        project_id: str,
        tool_name: str,
        category: str = "",
        usage_detail: str = "",
        depth: str = "",
        confidence: str = "confirmed",
        source: str = "memory",
    ) -> str:
        """プロジェクトで使ったツール・技術を記録する。

        Args:
            project_id: プロジェクトID
            tool_name: ツール名（例: CloudWatch, Zabbix, Linux）
            category: OS / クラウド / 監視 / 言語 / DB / ミドルウェア / CI/CD / IaC / チケット/コミュニケーション / AI / その他
            usage_detail: 使い方（例: アラーム確認とログ検索）
            depth: 閲覧のみ / 操作 / 設定変更 / 設計・構築
            confidence: confirmed / recalled / estimated
            source: memory / document / ai_suggested
        """
        try:
            with SessionLocal() as db:
                pt = factdb.add_tool_usage(
                    db, project_id=project_id, tool_name=tool_name, category=category,
                    usage_detail=usage_detail, depth=depth, confidence=confidence, source=source,
                    session_id=session_id,
                )
                return _ok({"tool": tool_name}, _saved("tool", tool_name, pt.confidence, project_id))
        except FactDbError as e:
            return _err(e)

    @tool
    def save_achievement(
        project_id: str,
        description: str,
        metric_value: str = "",
        is_estimate: bool = False,
        confidence: str = "confirmed",
        source: str = "memory",
    ) -> str:
        """成果や数字を記録する。

        Args:
            project_id: プロジェクトID
            description: 成果の内容（例: 一次対応時間の短縮）
            metric_value: 数値（例: 約30%）。無ければ空
            is_estimate: 体感・概算の数字なら true
            confidence: confirmed / recalled / estimated
            source: memory / document / ai_suggested
        """
        try:
            with SessionLocal() as db:
                a = factdb.add_achievement(
                    db, project_id=project_id, description=description,
                    metric_value=metric_value, is_estimate=is_estimate,
                    confidence=confidence, source=source,
                )
                label = a.description + (f"（{a.metric_value}）" if a.metric_value else "")
                return _ok({"achievement_id": a.id}, _saved("achievement", label, a.confidence, project_id))
        except FactDbError as e:
            return _err(e)

    @tool
    def save_episode(
        project_id: str,
        title: str,
        situation: str = "",
        task: str = "",
        action: str = "",
        result: str = "",
        learned: str = "",
        confidence: str = "confirmed",
    ) -> str:
        """面談で話せるエピソードを STAR 形式で記録する。

        Args:
            project_id: プロジェクトID
            title: エピソードの短い題名
            situation: 状況
            task: 課題
            action: 自分がとった行動
            result: 結果
            learned: 学んだこと
            confidence: confirmed / recalled / estimated
        """
        try:
            with SessionLocal() as db:
                e = factdb.add_episode(
                    db, project_id=project_id, title=title, situation=situation, task=task,
                    action=action, result=result, learned=learned, confidence=confidence,
                )
                return _ok({"episode_id": e.id}, _saved("episode", e.title, e.confidence, project_id))
        except FactDbError as e:
            return _err(e)

    @tool
    def offer_choices(
        question: str,
        options: list[str],
        allow_multiple: bool = False,
        project_id: str = "",
        purpose: str = "recall",
    ) -> str:
        """選択肢を画面にボタンとして表示する。選択肢は本文に書かず、必ずこのツールで出すこと。
        呼んだら、そのターンはそこで終えてユーザーの回答を待つこと。

        Args:
            question: 質問文（1つだけ。本文に書いた質問と同じもの）
            options: 選択肢（3〜5個。purpose=recall なら最後は必ず「覚えていない」）
            allow_multiple: 複数選択を許すなら true
            project_id: 関連するプロジェクトID（あれば）
            purpose: recall = 思い出すヒント（選ばれたら recalled / ai_suggested）、
                     select = 答えの種類が決まった質問（雇用形態・ownership など。選ばれたら confirmed / memory）
        """
        if purpose == "recall" and options and options[-1] != "覚えていない":
            # 「覚えていない」を選べないと、思い出せないのに選ばされてしまう（推測が事実になる）ので、ツール側でも足す
            options = [o for o in options if o != "覚えていない"] + ["覚えていない"]
        with SessionLocal() as db:
            factdb.log_question(db, session_id=session_id, question=question,
                                suggestions=options, project_id=project_id or None)
        return _ok(
            "選択肢を表示しました。ユーザーの回答を待ってください。",
            {"type": "choices", "question": question, "options": options, "allowMultiple": allow_multiple,
             "purpose": "select" if purpose == "select" else "recall"},
        )

    return [
        list_projects, save_project, save_task, update_task,
        save_tool_usage, save_achievement, save_episode, offer_choices,
    ]
