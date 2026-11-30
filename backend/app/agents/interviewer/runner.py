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
import re
from pathlib import Path
from typing import AsyncIterator, Optional

from app.agents.llm import build_model, env_int, provider  # noqa: F401（provider は api から使う）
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


# 1回の応答で生成できる最大トークン数。長い職務経歴を貼り付けられても途中で切れにくいよう大きめにする
def _max_tokens() -> int:
    return env_int("LLM_MAX_TOKENS", 16000)


# 出力上限で切れたときに、自動で続きを生成する回数の上限（無限に呼び続けて料金がかさむのを防ぐ）
def _max_continuations() -> int:
    return max(0, env_int("LLM_MAX_CONTINUATIONS", 2))


def _build_model():
    return build_model(_max_tokens())


# ---- 会話履歴の保存（バックエンドを再起動しても、続きから話せるように） ----
# Strands の FileSessionManager が、1発言ごとに JSON ファイルへ書き出し、エージェントを作るときに読み戻す。
# 本物の経歴が入るので、保存先（既定 backend/data/sessions）は .gitignore で Git の管理から外している。
AGENT_ID = "interviewer"
SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")  # ファイル名に使うので、記号やパス区切りを許さない


def session_dir() -> str:
    default = Path(__file__).resolve().parents[3] / "data" / "sessions"
    return os.getenv("INTERVIEW_SESSION_DIR") or str(default)


def _session_manager(session_id: str):
    from strands.session.file_session_manager import FileSessionManager

    return FileSessionManager(session_id=session_id, storage_dir=session_dir())


# セッションごとのエージェント（作ったものは使い回す。再起動後は、保存した履歴から作り直す）
_agents: dict = {}


def _get_agent(session_id: str):
    from strands import Agent
    from strands.tools.executors import SequentialToolExecutor

    if session_id not in _agents:
        _agents[session_id] = Agent(
            agent_id=AGENT_ID,
            model=_build_model(),
            system_prompt=SYSTEM_PROMPT,
            tools=build_tools(session_id),
            session_manager=_session_manager(session_id),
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


def load_history(session_id: str) -> Optional[list[dict]]:
    """保存した会話履歴を、画面に出す形（発言の一覧）にして返す。保存が無ければ None"""
    from strands.session.file_session_manager import FileSessionManager

    if not SESSION_ID_PATTERN.match(session_id):
        return None
    store_path = Path(session_dir()) / f"session_{session_id}"
    if not store_path.exists():
        return None  # 読むだけなので、無いときにフォルダを作らない
    store = FileSessionManager(session_id=session_id, storage_dir=session_dir())
    try:
        messages = [m.to_message() for m in store.list_messages(session_id, AGENT_ID)]
    except Exception:
        return None
    return history_to_chat(messages)


def history_to_chat(messages: list[dict]) -> list[dict]:
    """Strands の会話履歴（LLM とのやり取りそのもの）を、画面の発言の一覧に変える

    - ユーザーの発言：そのまま。ただし開始・続きの依頼（システムからの指示）は出さない
    - エージェントの発言：ツールを挟んで何回かに分かれていても、次のユーザー発言までを1つにまとめる
    - ツールの結果（user ロールで届く）：保存した事実（saved）・選択肢（choices）として、その発言に付ける
    """
    chat: list[dict] = []
    current: Optional[dict] = None
    for msg in messages:
        blocks = msg.get("content", [])
        if msg.get("role") == "user":
            if any("toolResult" in b for b in blocks):
                if current is None:
                    continue
                for ui in _ui_events_from_message(msg):
                    if ui.get("type") == "saved":
                        current["saved"].append(ui)
                    elif ui.get("type") == "choices":
                        current["choices"] = ui
                continue
            text = "".join(b.get("text", "") for b in blocks).strip()
            current = None
            if text and text not in (START_PROMPT, CONTINUE_PROMPT):
                chat.append({"role": "user", "text": text})
        elif msg.get("role") == "assistant":
            text = "".join(b.get("text", "") for b in blocks if "text" in b)
            if current is None:
                current = {"role": "assistant", "text": "", "saved": [], "choices": None}
                chat.append(current)
            current["text"] += text
    return chat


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
    from app.agents.interviewer.tools import reset_turn

    reset_turn(session_id)  # 「選び直し」の判定は、1回の発言の中だけで行う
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
