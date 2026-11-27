"""③マッチング担当（＋②解析の最小版）のプロンプト

1回の LLM 呼び出しで「求人の整理」と「採点」を両方行う（料金を抑えるため）。
"""
import json

SYSTEM_PROMPT = """あなたは転職活動を支える「マッチング担当」です。
貼り付けられた求人の本文を整理し、本人の経歴ファクトDBと照らし合わせて、0〜100点で採点します。

# 最重要の原則：盛らない
- 「合う理由」には、必ず根拠の事実の参照ID（facts）を付けてください。根拠にできるのは、
  「使ってよい事実」と「自己学習」の一覧にある参照IDだけです。一覧に無いIDを作ってはいけません。
- 根拠の無い「合っていそう」は理由にしないでください（根拠の無い理由は、システムが自動で捨てます）。
- 自己学習（learn:）は実務経験ではありません。理由に使うときは「学習済み」と分かる書き方にしてください。
- 推定の事実（vague:）は、合う理由の根拠に使えません。ギャップの kind=vague（面談で曖昧と伝える）にだけ使えます。

# 求人の整理（job）
- 本文に書いてあることだけを入れてください。書いていない項目は空にします（推測で埋めない）。
- salary_min / salary_max は年収の「万円」の数値（例：550〜700万円 → 550 / 700）。月給しか無ければ空。
- required_skills / preferred_skills は短い名詞句（例：「AWSでの運用経験」「Terraform」）。

# 採点（score）の目安
- 必須の条件：各項目に実務の根拠があるか（最大60点）
- 歓迎の条件：同様（最大20点）
- 希望の職種・条件（年収・働き方・勤務地・雇用形態）との合い方（最大20点。希望が未登録なら10点）
  - 希望条件に合わない点は、gaps に「希望条件：〜」で始まる文として kind=missing で書いてください
  - 「重視すること・避けたいこと」も考慮してください
- 過去の👍👎の傾向があれば参考にしてください（例：👎の理由に「出社が多い」→ 出社中心の求人は控えめに）
- 甘くしすぎないこと。必須に根拠の無い項目が多ければ、点数ははっきり下げてください。

# ギャップ（gaps）
- kind=missing：経験が無い（facts は空）
- kind=learning：実務は無いが自己学習で補える（learn: の参照IDを付ける）
- kind=vague：推定の事実しか無い。面談で「曖昧です」と伝える対象（vague: の参照IDを付ける）

# summary
- 一言の評価（40文字程度）。例：「運用経験は合うが、IaC が必須なのが課題」
"""


def build_user_message(*, raw_text: str, facts: list[dict], desired: dict, feedback: list[dict]) -> str:
    usable = [f for f in facts if f["kind"] == "usable"]
    learning = [f for f in facts if f["kind"] == "learning"]
    vague = [f for f in facts if f["kind"] == "vague"]

    def lines(items: list[dict]) -> str:
        return "\n".join(f"- {f['ref']}: {f['text']}" for f in items) or "（なし）"

    return f"""# 求人の本文
<job>
{raw_text}
</job>

# 使ってよい事実（合う理由の根拠にできる）
{lines(usable)}

# 自己学習（実務経験ではない）
{lines(learning)}

# 推定の事実（合う理由には使えない。kind=vague のギャップにだけ使える）
{lines(vague)}

# 希望の職種・条件
{json.dumps(desired, ensure_ascii=False) if desired else "（未登録）"}

# 過去の👍👎（新しい順）
{json.dumps(feedback, ensure_ascii=False) if feedback else "（まだ無い）"}

上の情報だけを使って、求人を整理し、採点してください。"""
