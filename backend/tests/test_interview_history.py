"""インタビューの会話履歴の保存・復元のテスト（LLM は呼ばない）

- Strands の会話履歴（ツールのやり取りを含む）を、画面の発言の一覧に正しく戻せるか
- 保存ファイルから読み戻せるか（バックエンドを再起動した後を想定）
"""
from __future__ import annotations

import json

from app.agents.interviewer import runner
from app.agents.interviewer.runner import CONTINUE_PROMPT, START_PROMPT, history_to_chat, load_history


def _tool_result(ui: dict) -> dict:
    return {"toolResult": {"toolUseId": "t1", "status": "success",
                           "content": [{"text": json.dumps({"result": "ok", "ui": ui}, ensure_ascii=False)}]}}


SAVED = {"type": "saved", "kind": "project", "label": "架空商事のAWS運用", "confidence": "confirmed"}
CHOICES = {"type": "choices", "question": "監視ツールは？", "options": ["CloudWatch", "覚えていない"],
           "allowMultiple": False, "purpose": "recall"}

# 架空の会話：開始 → 質問 → 回答 → （テキスト＋ツール → ツール結果 → テキスト＋選択肢）
MESSAGES = [
    {"role": "user", "content": [{"text": START_PROMPT}]},
    {"role": "assistant", "content": [{"text": "こんにちは。直近のお仕事は？"}]},
    {"role": "user", "content": [{"text": "架空商事でAWS運用です"}]},
    {"role": "assistant", "content": [{"text": "記録します。"}, {"toolUse": {"toolUseId": "t1", "name": "save_project", "input": {}}}]},
    {"role": "user", "content": [_tool_result(SAVED)]},
    {"role": "assistant", "content": [{"text": "記録しました。"}, {"toolUse": {"toolUseId": "t2", "name": "offer_choices", "input": {}}}]},
    {"role": "user", "content": [_tool_result(CHOICES)]},
    {"role": "user", "content": [{"text": CONTINUE_PROMPT}]},
]


def test_history_to_chat_merges_turns_and_hides_system_prompts():
    chat = history_to_chat(MESSAGES)
    assert [c["role"] for c in chat] == ["assistant", "user", "assistant"]   # 開始・続きの依頼は出さない
    assert chat[0]["text"] == "こんにちは。直近のお仕事は？"
    last = chat[2]
    assert last["text"] == "記録します。記録しました。"                      # ツールを挟んだ発言は1つにまとめる
    assert last["saved"] == [SAVED]
    assert last["choices"] == CHOICES


def test_load_history_reads_saved_files(tmp_path, monkeypatch):
    """FileSessionManager が書いたファイルから、再起動後に読み戻せる"""
    from strands.session.file_session_manager import FileSessionManager
    from strands.types.session import SessionAgent, SessionMessage

    monkeypatch.setenv("INTERVIEW_SESSION_DIR", str(tmp_path))
    sid = "s-test-0001"
    store = FileSessionManager(session_id=sid, storage_dir=str(tmp_path))
    store.create_agent(sid, SessionAgent(agent_id=runner.AGENT_ID, state={}, conversation_manager_state={}))
    for i, m in enumerate(MESSAGES):
        store.create_message(sid, runner.AGENT_ID, SessionMessage.from_message(m, i))

    chat = load_history(sid)
    assert chat is not None and chat[1] == {"role": "user", "text": "架空商事でAWS運用です"}


def test_load_history_rejects_unknown_or_bad_ids(tmp_path, monkeypatch):
    monkeypatch.setenv("INTERVIEW_SESSION_DIR", str(tmp_path))
    assert load_history("s-not-exist-01") is None
    assert load_history("../../etc") is None           # パスの区切りを含む ID は読まない
    assert list(tmp_path.iterdir()) == []              # 読むだけで、フォルダを作らない
