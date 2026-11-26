"""
インタビュー担当の実行と、画面向けイベントへの変換

画面（SSE）に送るイベント:
  {"type": "text",    "delta": "..."}                    … 発言の文字が少しずつ届く
  {"type": "tool",    "name": "save_task"}               … ツールを使い始めた
  {"type": "saved",   "kind": "task", "label": ..., ...} … DB に保存した
  {"type": "choices", "question": ..., "options": [...]} … 選択肢を表示
  {"type": "continuing", "attempt": 1, "maxAttempts": 2} … 出力上限で切れたので続きを生成中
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

# 出力が上限（max_tokens）で切れたときに、続きを頼むための指示。
# Strands は切れた応答の中のツール呼び出しを「未実行」の文に置き換えて履歴に残すので、保存し直しも頼む
CONTINUE_PROMPT = (
    "（システムからの連絡）直前のあなたの応答は、出力の長さの上限に達して途中で切れました。"
    "その応答に含まれていたツール呼び出しは実行されておらず、何も保存されていません。"
    "すでに書いた文章は繰り返さず、続きから進めてください。"
    "保存が必要なものは、ツールをもう一度呼んで保存してください。"
    "一度にたくさん保存しようとせず、少しずつ進めてください。"
)


def _env_int(name: str, default: int) -> int:
    """整数の環境変数を読む。未設定・空・数字でない場合は既定値"""
    try:
        return int(os.getenv(name) or default)
    except ValueError:
        return default


# 1回の応答で生成できる最大トークン数。長い職務経歴を貼り付けられても途中で切れにくいよう大きめにする
def _max_tokens() -> int:
    return _env_int("LLM_MAX_TOKENS", 16000)


# 出力上限で切れたときに、自動で続きを生成する回数の上限（無限に呼び続けて料金がかさむのを防ぐ）
def _max_continuations() -> int:
    return max(0, _env_int("LLM_MAX_CONTINUATIONS", 2))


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
            max_tokens=_max_tokens(),
        )
    if p == "bedrock":
        from strands.models import BedrockModel

        # モデルIDはリージョンで異なる。Bedrock コンソールの「モデルカタログ」で確認して設定する
        return BedrockModel(
            model_id=os.environ["BEDROCK_MODEL_ID"],
            region_name=os.getenv("AWS_REGION", "ap-northeast-1"),
            max_tokens=_max_tokens(),
        )
    raise RuntimeError(f"unknown LLM_PROVIDER: {p}")


# セッションごとのエージェント（会話履歴を保持）。フェーズ1はメモリ上に置く
_agents: dict = {}


def _get_agent(session_id: str):
    from strands import Agent
    from strands.tools.executors import SequentialToolExecutor

    if session_id not in _agents:
        _agents[session_id] = Agent(
            model=_build_model(),
            system_prompt=SYSTEM_PROMPT,
            tools=build_tools(session_id),
            # ツールは1つずつ順番に実行する。既定の並列実行だと、save_project を同時に呼んだときに
            # 「次のプロジェクトID」を2つの呼び出しが同時に数えてしまい、ID が重複してエラーになるため
            tool_executor=SequentialToolExecutor(),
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
    """エージェントを動かす。出力上限で切れたら、上限回数まで自動で続きを生成する"""
    from strands.types.exceptions import MaxTokensReachedException

    agent = _get_agent(session_id)
    prompt = START_PROMPT if user_message == START_TOKEN else user_message
    limit = _max_continuations()

    for attempt in range(limit + 1):
        try:
            async for ev in _stream_once(agent, prompt):
                yield ev
            return  # 最後まで生成できた
        except MaxTokensReachedException:
            if attempt >= limit:
                yield {
                    "type": "error",
                    "message": (
                        f"応答が長くなりすぎたため、続きの生成を{limit}回試しましたが終わりませんでした。"
                        "内容を分けて送るか、「続けてください」と送ってください。"
                    ),
                }
                return
            # 画面にはエラーではなく「続行中」と出す
            yield {"type": "continuing", "attempt": attempt + 1, "maxAttempts": limit}
            prompt = CONTINUE_PROMPT


async def _stream_once(agent, prompt: str) -> AsyncIterator[dict]:
    """エージェントを1回呼び、Strands のイベントを画面向けイベントに変換する"""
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
