"""
インタビュー担当の実行と、画面向けイベントへの変換

画面（SSE）に送るイベント:
  {"type": "text",    "delta": "..."}                    … 発言の文字が少しずつ届く
  {"type": "tool",    "name": "save_task"}               … ツールを使い始めた
  {"type": "saved",   "kind": "task", "label": ..., ...} … DB に保存した
  {"type": "choices", "question": ..., "options": [...]} … 選択肢を表示
  {"type": "error",   "message": "..."}
  {"type": "done"}
"""
from __future__ import annotations

import json
import os
from typing import AsyncIterator

from app.agents.interviewer.prompts import SYSTEM_PROMPT
from app.agents.interviewer.tools import build_tools

START_TOKEN = "__start__"
START_PROMPT = "インタビューを始めてください。まず記録済みの内容を確認してから、最初の質問をしてください。"


def provider() -> str:
    """LLM の接続先を決める。キーが無ければデモモード"""
    p = os.getenv("LLM_PROVIDER")
    if p:
        return p
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic"
    return "demo"


def _build_model():
    p = provider()
    if p == "anthropic":
        from strands.models.anthropic import AnthropicModel

        return AnthropicModel(
            client_args={"api_key": os.environ["ANTHROPIC_API_KEY"]},
            # `or` で既定値：.env に「ANTHROPIC_MODEL_ID=」と空で書かれていても既定モデルを使う
            model_id=os.getenv("ANTHROPIC_MODEL_ID") or "claude-sonnet-5-5",
            max_tokens=2048,
        )
    if p == "bedrock":
        from strands.models import BedrockModel

        # モデルIDはリージョンで異なる。Bedrock コンソールの「モデルカタログ」で確認して設定する
        return BedrockModel(
            model_id=os.environ["BEDROCK_MODEL_ID"],
            region_name=os.getenv("AWS_REGION", "ap-northeast-1"),
            max_tokens=2048,
        )
    raise RuntimeError(f"unknown LLM_PROVIDER: {p}")


# セッションごとのエージェント（会話履歴を保持）。フェーズ1はメモリ上に置く
_agents: dict = {}


def _get_agent(session_id: str):
    from strands import Agent

    if session_id not in _agents:
        _agents[session_id] = Agent(
            model=_build_model(),
            system_prompt=SYSTEM_PROMPT,
            tools=build_tools(session_id),
            callback_handler=None,  # 標準出力への表示を止める
        )
    return _agents[session_id]


def _ui_events_from_message(message: dict) -> list[dict]:
    """ツール結果のメッセージから、画面向けイベント（"ui"）を取り出す"""
    events = []
    for block in message.get("content", []):
        tr = block.get("toolResult")
        if not tr:
            continue
        for c in tr.get("content", []):
            text = c.get("text")
            if not text:
                continue
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict) and payload.get("ui"):
                events.append(payload["ui"])
    return events


async def stream_llm(session_id: str, user_message: str) -> AsyncIterator[dict]:
    agent = _get_agent(session_id)
    prompt = START_PROMPT if user_message == START_TOKEN else user_message
    announced: set[str] = set()

    async for event in agent.stream_async(prompt):
        if "data" in event and isinstance(event["data"], str):
            yield {"type": "text", "delta": event["data"]}

        elif "current_tool_use" in event:
            tu = event["current_tool_use"]
            tid = tu.get("toolUseId")
            if tid and tid not in announced:
                announced.add(tid)
                yield {"type": "tool", "name": tu.get("name")}

        elif "message" in event and isinstance(event["message"], dict):
            msg = event["message"]
            if msg.get("role") == "user":  # ツール結果は user ロールで届く
                for ui in _ui_events_from_message(msg):
                    yield ui


async def stream_interview(session_id: str, user_message: str) -> AsyncIterator[dict]:
    """LLM かデモモードかを切り替えて、画面向けイベントを流す"""
    try:
        if provider() == "demo":
            from app.agents.interviewer.demo import stream_demo

            async for ev in stream_demo(session_id, user_message):
                yield ev
        else:
            async for ev in stream_llm(session_id, user_message):
                yield ev
    except Exception as e:  # 画面にエラーを表示できるように
        yield {"type": "error", "message": f"{type(e).__name__}: {e}"}
    yield {"type": "done"}
