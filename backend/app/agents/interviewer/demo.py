"""
デモモード（APIキーなしで画面の流れを確認するための台本）

本物のエージェントと同じツールを呼んで DB に保存し、同じ形式のイベントを流す。
LLM は使わないので、ユーザーの答えは簡単なキーワードで判定している。
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import AsyncIterator, Optional

from app.agents.interviewer.runner import START_TOKEN
from app.agents.interviewer.tools import build_tools

DONT_REMEMBER = "覚えていない"
UNSURE = re.compile(r"たぶん|多分|かも|と思う|だった気が|曖昧")


@dataclass
class DemoState:
    step: int = 0
    project_id: Optional[str] = None
    task_ids: dict[str, int] = field(default_factory=dict)
    last_options: list[str] = field(default_factory=list)


_states: dict[str, DemoState] = {}


async def _say(text: str) -> AsyncIterator[dict]:
    """文字を少しずつ流して、本物のストリーミングに見せる"""
    for i in range(0, len(text), 3):
        yield {"type": "text", "delta": text[i : i + 3]}
        await asyncio.sleep(0.012)


def _call(tools: dict, name: str, **kwargs) -> dict:
    raw = tools[name](**kwargs)
    return json.loads(raw)


async def _use(tools: dict, name: str, **kwargs) -> AsyncIterator[dict]:
    yield {"type": "tool", "name": name}
    await asyncio.sleep(0.15)
    res = _call(tools, name, **kwargs)
    if res.get("ui"):
        yield res["ui"]
    if res.get("error"):
        yield {"type": "error", "message": res["error"]}


def _conf_for(answer: str, picked_from_options: bool) -> tuple[str, str]:
    """回答の仕方から確からしさラベルを決める（本物はLLMがプロンプトのルールで判断）"""
    if UNSURE.search(answer):
        return "estimated", "ai_suggested" if picked_from_options else "memory"
    if picked_from_options:
        return "recalled", "ai_suggested"
    return "confirmed", "memory"


def _picked(answer: str, options: list[str]) -> list[str]:
    return [o for o in options if o != DONT_REMEMBER and o in answer]


async def stream_demo(session_id: str, user_message: str) -> AsyncIterator[dict]:
    st = _states.setdefault(session_id, DemoState())
    tools = {t.tool_name: t for t in build_tools(session_id)}
    answer = user_message.strip()
    picked = _picked(answer, st.last_options)
    st.last_options = []

    async def ask(question: str, options: list[str], multiple: bool = False):
        st.last_options = options
        async for ev in _use(tools, "offer_choices", question=question, options=options,
                             allow_multiple=multiple, project_id=st.project_id or ""):
            yield ev

    # ---- step 0: あいさつ ---------------------------------------------
    if answer == START_TOKEN or st.step == 0:
        st.step = 1
        async for ev in _use(tools, "list_projects"):
            yield ev
        async for ev in _say(
            "こんにちは。経歴インタビュー担当です（デモモードで動作中）。\n"
            "これから少しずつ質問して、あなたの経歴を「経歴ファクトDB」に記録していきます。"
            "覚えていないことは無理に答えなくて大丈夫です。\n\n"
            "まずは直近のお仕事から。どんな現場で、どんな仕事をしていましたか？"
            "社名は伏せて、業界だけでも構いません。"
        ):
            yield ev
        return

    # ---- step 1: プロジェクト概要 ---------------------------------------
    if st.step == 1:
        emp = "SES" if "SES" in answer.upper() else ("派遣" if "派遣" in answer else "")
        industry = next((k for k in ["金融", "保険", "通信", "製造", "小売", "物流", "公共", "医療"] if k in answer), "")
        title = (answer[:40] + "…") if len(answer) > 40 else answer
        async for ev in _use(tools, "save_project", title=title, employment_type=emp,
                             client_industry=industry, summary=answer, confidence="confirmed"):
            yield ev
        st.project_id = _call(tools, "list_projects")["result"][0]["id"]
        st.step = 2
        async for ev in _say("ありがとうございます、プロジェクトとして記録しました。\n次に期間です。いつ頃から関わっていましたか？"):
            yield ev
        async for ev in ask("このプロジェクトはいつ頃から？",
                            ["2021年頃から", "2022年頃から", "2023年頃から", DONT_REMEMBER]):
            yield ev
        return

    # ---- step 2: 期間 --------------------------------------------------
    if st.step == 2:
        m = re.search(r"(20\d\d)", answer)
        if m and DONT_REMEMBER not in answer:
            conf, _ = _conf_for(answer, bool(picked))
            async for ev in _use(tools, "save_project", project_id=st.project_id,
                                 start_ym=f"{m.group(1)}-04", period_confidence=conf):
                yield ev
            async for ev in _say(f"開始時期を {m.group(1)}年頃 として記録しました。\n"):
                yield ev
        else:
            async for ev in _say("期間は後からスキルシートなどで確認できれば十分です。先に進みますね。\n"):
                yield ev
        st.step = 3
        async for ev in _say("運用のお仕事だったとのことなので、監視の仕組みについて教えてください。"):
            yield ev
        async for ev in ask("監視にはどのツールを使っていましたか？（複数可）",
                            ["CloudWatch", "Zabbix", "Datadog", "Mackerel", DONT_REMEMBER], multiple=True):
            yield ev
        return

    # ---- step 3: ツール ------------------------------------------------
    if st.step == 3:
        names = picked or ([answer] if answer and DONT_REMEMBER not in answer else [])
        conf, src = _conf_for(answer, bool(picked))
        for i, n in enumerate(names):
            if i == 0:
                # 本物の AI がときどきする間違いの再現：決まっていない値を渡して断られ、選び直す。
                # 画面の保存チップに「AI がラベルを選び直しました」と出る（本人が確かめて、直せる）
                _call(tools, "save_tool_usage", project_id=st.project_id, tool_name=n,
                      category="監視", depth="操作", confidence="probably", source=src)
            async for ev in _use(tools, "save_tool_usage", project_id=st.project_id, tool_name=n,
                                 category="監視", depth="操作", confidence=conf, source=src):
                yield ev
        if names:
            label = "想起" if conf == "recalled" else ("推定" if conf == "estimated" else "確定")
            async for ev in _say(f"{'、'.join(names)} を「{label}」として記録しました。"
                                 "選択肢から思い出したものは「想起」になり、書類にも使えます。\n\n"):
                yield ev
        st.step = 4
        async for ev in _say("では、日々の作業内容です。当てはまるものを選んでください。"):
            yield ev
        async for ev in ask("担当していた作業は？（複数可）",
                            ["アラートの一次対応", "手順書の作成・更新", "定期メンテナンス作業",
                             "障害報告書の作成", DONT_REMEMBER], multiple=True):
            yield ev
        return

    # ---- step 4: 作業 --------------------------------------------------
    if st.step == 4:
        tasks = picked or ([answer] if answer and DONT_REMEMBER not in answer else [])
        conf, src = _conf_for(answer, bool(picked))
        for i, t in enumerate(tasks):
            phase = "障害対応" if "障害" in t or "アラート" in t else ("改善" if "手順書" in t else "運用")
            # 本物の AI がときどきする間違いの再現：選択肢から選んだ回答に「確定」を付ける。
            # コードが「想起」に下げて保存し、保存チップに「選択肢から選んだ回答なので想起で保存しました」と出る
            c = "confirmed" if i == 0 and src == "ai_suggested" else conf
            res = _call(tools, "save_task", project_id=st.project_id, description=t,
                        phase=phase, confidence=c, source=src)
            yield {"type": "tool", "name": "save_task"}
            if res.get("ui"):
                yield res["ui"]
            st.task_ids[t] = res["result"]["task_id"]
            await asyncio.sleep(0.1)
        st.step = 5
        target = next((t for t in tasks if "手順書" in t), tasks[0] if tasks else None)
        if target:
            st.task_ids["_target"] = st.task_ids[target]
            async for ev in _say(
                f"{len(tasks)}件の作業を記録しました。\n\n"
                f"大事な確認をひとつ。「{target}」は、ご自身から提案して始めたものですか？"
                "ここが分かると、書類で「改善を提案・推進」と書けるかどうかが決まります。"
            ):
                yield ev
            async for ev in ask(f"「{target}」は自分から提案しましたか？",
                                ["自分から提案した", "上司やリーダーの指示", DONT_REMEMBER]):
                yield ev
        else:
            st.step = 6
            async for ev in _say("作業内容は、また思い出したときに追加しましょう。"):
                yield ev
        return

    # ---- step 5: 自主性 ------------------------------------------------
    if st.step == 5:
        task_id = st.task_ids.get("_target")
        initiative = "自主提案" if "自分から" in answer else ("指示" if "指示" in answer else "不明")
        if task_id:
            async for ev in _use(tools, "update_task", task_id=task_id, initiative=initiative,
                                 ownership="主担当" if initiative == "自主提案" else ""):
                yield ev
        msg = (
            "「自主提案・主担当」として記録しました。これで書類作成担当が「運用改善を自ら提案」と書ける根拠になります。\n\n"
            if initiative == "自主提案"
            else "了解です。「指示による担当」として記録しました。盛らずに正確に書けるので、それも大事な情報です。\n\n"
        )
        st.step = 6
        async for ev in _say(msg + "最後に成果です。その取り組みで、何か変化はありましたか？ だいたいの数字でも構いません。"):
            yield ev
        async for ev in ask("取り組みの成果は？",
                            ["一次対応の時間が短くなった", "問い合わせや手戻りが減った",
                             "新人が早く独り立ちできた", DONT_REMEMBER]):
            yield ev
        return

    # ---- step 6: 成果 --------------------------------------------------
    if st.step == 6:
        if DONT_REMEMBER not in answer:
            desc = picked[0] if picked else answer
            num = re.search(r"(約?\d+\s*[%％割件分時間])", answer)
            conf, src = _conf_for(answer, bool(picked))
            async for ev in _use(tools, "save_achievement", project_id=st.project_id, description=desc,
                                 metric_value=num.group(1) if num else "", is_estimate=True,
                                 confidence=conf, source=src):
                yield ev
        st.step = 7
        async for ev in _say(
            "ありがとうございました。1つ目のプロジェクトの骨格ができました。\n\n"
            "右側のパネルで、記録した内容と確からしさのラベルを確認できます。\n"
            "デモモードはここまでです。ANTHROPIC_API_KEY を設定すると、本物のエージェントが"
            "あなたの答えに合わせて質問を組み立て、エピソードの深掘りまで行います。"
        ):
            yield ev
        return

    # ---- それ以降 ------------------------------------------------------
    async for ev in _say("デモモードの台本はここまでです。画面を再読み込みすると、もう一度最初から試せます。"):
        yield ev
