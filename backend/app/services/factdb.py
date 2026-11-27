"""
経歴ファクトDBの読み書き（エージェントのツールとAPIの両方から使う）

ここに処理をまとめておくと、
  - エージェント（LLM）からの書き込み
  - デモモードの台本からの書き込み
  - 画面表示用の読み出し
がすべて同じルールを通るので、データの一貫性を保てる。
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    CONFIDENCE,
    DEPTH,
    EMPLOYMENT,
    INITIATIVE,
    OWNERSHIP,
    PHASE,
    SOURCE,
    TOOL_CATEGORY,
    Achievement,
    Episode,
    InterviewLog,
    Learning,
    Profile,
    Project,
    ProjectTool,
    Task,
    Tool,
)

CONF_LABEL = {"confirmed": "確定", "recalled": "想起", "estimated": "推定"}

# 確からしさの低い順。比べるときに使う（「迷ったら低い方」のルール、ラベルを下げない判定など）
_CONF_RANK = {"estimated": 0, "recalled": 1, "confirmed": 2}


class FactDbError(ValueError):
    """入力値の誤り。エージェントにはこのメッセージを返して言い直させる。"""


def _check(value: Optional[str], allowed: tuple[str, ...], field: str) -> Optional[str]:
    if value is None or value == "":
        return None
    if value not in allowed:
        raise FactDbError(f"{field} は {list(allowed)} のいずれかで指定してください（受け取った値: {value}）")
    return value


def _require_project(db: Session, project_id: str) -> Project:
    p = db.get(Project, project_id)
    if p is None:
        raise FactDbError(f"プロジェクト {project_id} は存在しません。list_projects で確認してください")
    return p


def _next_project_id(db: Session) -> str:
    ids = db.scalars(select(Project.id)).all()
    nums = [int(i[1:]) for i in ids if i.startswith("P") and i[1:].isdigit()]
    return f"P{(max(nums) + 1) if nums else 1:03d}"


# ------------------------------------------------------------
# 書き込み
# ------------------------------------------------------------
def upsert_project(
    db: Session,
    *,
    project_id: Optional[str] = None,
    title: Optional[str] = None,
    company: Optional[str] = None,
    client_industry: Optional[str] = None,
    employment_type: Optional[str] = None,
    start_ym: Optional[str] = None,
    end_ym: Optional[str] = None,
    period_confidence: Optional[str] = None,
    role: Optional[str] = None,
    team_size: Optional[int] = None,
    team_size_is_estimate: Optional[bool] = None,
    summary: Optional[str] = None,
    confidence: Optional[str] = None,
    source: Optional[str] = None,
    force: bool = False,
) -> Project:
    """プロジェクトを新規作成、または project_id を指定して更新する。

    更新時のルール（「一部の項目を足すために呼び直したら、全体のラベルが下がった」を防ぐ）：
      - 渡された項目（空でないもの）だけを書き換える。
      - プロジェクト全体の confidence は **下げない**（上げるのは可）。
        低いラベルが渡されたら、それは「今回渡した項目があいまい」という意味なので、
        項目ごとの欄に回す：期間 → period_confidence、人数が推定 → team_size_is_estimate。
      - source（最初に何から登録したか）は変えない。
      - 本当に全体を下げたい／source を直したいとき（オーナーの手動修正など）は force=True。
        エージェントのツールからは force を渡さない。
    """
    _check(employment_type, EMPLOYMENT, "employment_type")
    _check(period_confidence, CONFIDENCE[:3], "period_confidence")
    _check(confidence, CONFIDENCE, "confidence")
    _check(source, SOURCE, "source")

    period_given = bool(start_ym or end_ym)

    if project_id:
        p = _require_project(db, project_id)
        if confidence and not force and _CONF_RANK[confidence] < _CONF_RANK[p.confidence]:
            # 全体のラベルは据え置き、あいまいさは項目ごとの欄に残す（情報を捨てない）
            if period_given and not period_confidence:
                period_confidence = confidence
            if team_size and team_size_is_estimate is None and confidence == "estimated":
                team_size_is_estimate = True
            confidence = None
        if not force:
            source = None
    else:
        if not title:
            raise FactDbError("新しいプロジェクトには title が必要です")
        p = Project(id=_next_project_id(db), title=title)
        db.add(p)
        # 新規作成で期間のラベルが無ければ、全体のラベルに合わせる（推定のプロジェクトの期間が「確定」にならないように）
        if period_given and not period_confidence:
            period_confidence = confidence or "confirmed"

    fields = dict(
        title=title, company=company, client_industry=client_industry,
        employment_type=employment_type, start_ym=start_ym, end_ym=end_ym,
        period_confidence=period_confidence, role=role, team_size=team_size,
        team_size_is_estimate=team_size_is_estimate, summary=summary,
        confidence=confidence, source=source,
    )
    for k, v in fields.items():
        if v is not None and v != "":
            setattr(p, k, v)
    db.commit()
    return p


def add_task(
    db: Session,
    *,
    project_id: str,
    description: str,
    phase: Optional[str] = None,
    ownership: Optional[str] = None,
    initiative: Optional[str] = None,
    frequency: Optional[str] = None,
    confidence: str = "confirmed",
    source: str = "memory",
) -> Task:
    _require_project(db, project_id)
    t = Task(
        project_id=project_id,
        description=description,
        phase=_check(phase, PHASE, "phase"),
        ownership=_check(ownership, OWNERSHIP, "ownership"),
        initiative=_check(initiative, INITIATIVE, "initiative"),
        frequency=frequency or None,
        confidence=_check(confidence, CONFIDENCE, "confidence") or "confirmed",
        source=_check(source, SOURCE, "source") or "memory",
    )
    db.add(t)
    db.commit()
    return t


def update_task(db: Session, *, task_id: int, **changes) -> Task:
    t = db.get(Task, task_id)
    if t is None:
        raise FactDbError(f"作業 {task_id} は存在しません")
    checks = {"phase": PHASE, "ownership": OWNERSHIP, "initiative": INITIATIVE,
              "confidence": CONFIDENCE, "source": SOURCE}
    for k, v in changes.items():
        if v is None or v == "":
            continue
        if k in checks:
            _check(v, checks[k], k)
        setattr(t, k, v)
    db.commit()
    return t


def add_tool_usage(
    db: Session,
    *,
    project_id: str,
    tool_name: str,
    category: Optional[str] = None,
    usage_detail: Optional[str] = None,
    depth: Optional[str] = None,
    confidence: str = "confirmed",
    source: str = "memory",
) -> ProjectTool:
    _require_project(db, project_id)
    _check(category, TOOL_CATEGORY, "category")
    tool = db.scalar(select(Tool).where(Tool.name == tool_name))
    if tool is None:
        tool = Tool(name=tool_name, category=category)
        db.add(tool)
        db.flush()
    pt = db.get(ProjectTool, (project_id, tool.id))
    if pt is None:
        pt = ProjectTool(project_id=project_id, tool_id=tool.id)
        db.add(pt)
    pt.usage_detail = usage_detail or pt.usage_detail
    pt.depth = _check(depth, DEPTH, "depth") or pt.depth
    pt.confidence = _check(confidence, CONFIDENCE, "confidence") or "confirmed"
    pt.source = _check(source, SOURCE, "source") or "memory"
    db.commit()
    return pt


def add_achievement(
    db: Session,
    *,
    project_id: str,
    description: str,
    metric_value: Optional[str] = None,
    is_estimate: bool = False,
    confidence: str = "confirmed",
    source: str = "memory",
) -> Achievement:
    _require_project(db, project_id)
    a = Achievement(
        project_id=project_id,
        description=description,
        metric_value=metric_value or None,
        is_estimate=bool(is_estimate),
        confidence=_check(confidence, CONFIDENCE, "confidence") or "confirmed",
        source=_check(source, SOURCE, "source") or "memory",
    )
    db.add(a)
    db.commit()
    return a


def add_episode(
    db: Session,
    *,
    project_id: str,
    title: str,
    situation: Optional[str] = None,
    task: Optional[str] = None,
    action: Optional[str] = None,
    result: Optional[str] = None,
    learned: Optional[str] = None,
    confidence: str = "confirmed",
) -> Episode:
    _require_project(db, project_id)
    e = Episode(
        project_id=project_id, title=title, situation=situation, task=task,
        action=action, result=result, learned=learned,
        confidence=_check(confidence, CONFIDENCE, "confidence") or "confirmed",
    )
    db.add(e)
    db.commit()
    return e


# ------------------------------------------------------------
# インタビュー履歴（AIの提案と本人の回答を分けて残す）
# ------------------------------------------------------------
def log_question(
    db: Session, *, session_id: str, question: str,
    suggestions: Optional[list[str]] = None, project_id: Optional[str] = None,
) -> InterviewLog:
    if project_id and db.get(Project, project_id) is None:
        project_id = None
    log = InterviewLog(session_id=session_id, project_id=project_id,
                       question=question, ai_suggestions=suggestions or None)
    db.add(log)
    db.commit()
    return log


def record_answer(db: Session, *, session_id: str, answer: str) -> Optional[int]:
    """直前の未回答の質問に、ユーザーの回答を記録する。記録した履歴の id を返す（無ければ None）"""
    log = db.scalar(
        select(InterviewLog)
        .where(InterviewLog.session_id == session_id, InterviewLog.user_answer.is_(None))
        .order_by(InterviewLog.id.desc())
    )
    if log:
        log.user_answer = answer
        db.commit()
        return log.id
    return None


def set_resulting_confidence(db: Session, *, log_id: int, confidences: list[str]) -> Optional[str]:
    """回答の結果として保存された事実のラベルを、インタビュー履歴に書き戻す。

    1つの回答から複数の事実が保存され、ラベルが分かれた場合は一番低いものを記録する。
    書き戻したラベルを返す（対象が無ければ None）。
    """
    valid = [c for c in confidences if c in _CONF_RANK]
    log = db.get(InterviewLog, log_id)
    if not valid or log is None:
        return None
    log.resulting_confidence = min(valid, key=_CONF_RANK.__getitem__)
    db.commit()
    return log.resulting_confidence


# ------------------------------------------------------------
# 読み出し
# ------------------------------------------------------------
def list_projects(db: Session) -> list[Project]:
    return list(
        db.scalars(
            select(Project)
            .options(
                selectinload(Project.tasks),
                selectinload(Project.tools).selectinload(ProjectTool.tool),
                selectinload(Project.achievements),
                selectinload(Project.episodes),
            )
            .order_by(Project.start_ym.desc().nulls_last(), Project.id.desc())
            # 同じセッションで読み込み済みでも、作業・ツールなどの一覧を DB から読み直す
            .execution_options(populate_existing=True)
        )
    )


def project_to_dict(p: Project) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "company": p.company,
        "employmentType": p.employment_type,
        "startYm": p.start_ym,
        "endYm": p.end_ym,
        "periodConfidence": p.period_confidence,
        "role": p.role,
        "teamSize": p.team_size,
        "confidence": p.confidence,
        "tasks": [
            {"id": t.id, "description": t.description, "phase": t.phase, "ownership": t.ownership,
             "initiative": t.initiative, "confidence": t.confidence, "source": t.source}
            for t in p.tasks
        ],
        "tools": [
            {"name": pt.tool.name, "category": pt.tool.category, "depth": pt.depth,
             "usageDetail": pt.usage_detail, "confidence": pt.confidence, "source": pt.source}
            for pt in p.tools
        ],
        "achievements": [
            {"id": a.id, "description": a.description, "metricValue": a.metric_value,
             "isEstimate": a.is_estimate, "confidence": a.confidence}
            for a in p.achievements
        ],
        "episodes": [{"id": e.id, "title": e.title, "confidence": e.confidence} for e in p.episodes],
    }


def confidence_summary(db: Session) -> dict[str, int]:
    """経歴DB全体の確からしさラベル別の件数（ダッシュボード用）"""
    counts = {"confirmed": 0, "recalled": 0, "estimated": 0}
    for model in (Task, ProjectTool, Achievement, Episode):
        rows = db.execute(select(model.confidence, func.count()).group_by(model.confidence)).all()
        for conf, n in rows:
            if conf in counts:
                counts[conf] += n
    counts["learned"] = db.scalar(select(func.count()).select_from(Learning)) or 0
    return counts


# ------------------------------------------------------------
# プロフィール・インタビューの進み具合（ダッシュボード用）
# ------------------------------------------------------------
def profile_name(db: Session) -> Optional[str]:
    """profile テーブルの名前。未登録・空なら None（画面では名前を出さない）"""
    name = db.scalar(select(Profile.name).order_by(Profile.id).limit(1))
    return name.strip() if name and name.strip() else None


# 1プロジェクトで埋めたい項目。インタビューの進め方（プロンプト）と同じ順番にしてある
# （項目名, 埋まっているか判定する関数, まだ無いときの質問。{title} にプロジェクト名が入る）
_PROJECT_ITEMS: list[tuple[str, object, str]] = [
    ("期間", lambda p: bool(p.start_ym), "「{title}」には、いつ頃から関わっていましたか？"),
    ("雇用形態", lambda p: bool(p.employment_type), "「{title}」での雇用形態（正社員・SES など）は？"),
    ("立場・役割", lambda p: bool(p.role), "「{title}」では、どんな立場・役割でしたか？"),
    ("チーム人数", lambda p: p.team_size is not None, "「{title}」のチームは何人くらいでしたか？"),
    ("作業", lambda p: bool(p.tasks), "「{title}」で、実際にどんな作業をしていましたか？"),
    ("ツール", lambda p: bool(p.tools), "「{title}」で使っていたツールや技術は？"),
    ("成果", lambda p: bool(p.achievements), "「{title}」での成果や、数字で言えることは？"),
]


def interview_progress(db: Session) -> dict:
    """経歴DBの充実度（0〜100）と、次に聞きたいことを返す。

    充実度 = 全プロジェクトの「埋めたい項目」のうち、埋まっている割合。
    次の質問 = 新しいプロジェクトから順に見て、最初に見つかった未入力の項目。
    確からしさ（確定・想起・推定）は問わない。「聞いたかどうか」の指標。
    """
    projects = list_projects(db)
    if not projects:
        return {
            "completeness": 0, "filled_items": 0, "total_items": 0,
            "next_question": "まずは直近のお仕事について。どんな現場で、どんな仕事をしていましたか？",
            "next_topic": "最初のプロジェクト", "project_id": None,
        }

    filled = 0
    next_q: Optional[tuple[str, str, str]] = None
    for p in projects:
        for topic, is_filled, question in _PROJECT_ITEMS:
            if is_filled(p):
                filled += 1
            elif next_q is None:
                next_q = (topic, question.format(title=p.title), p.id)

    total = len(projects) * len(_PROJECT_ITEMS)
    if next_q is None:
        next_q = ("エピソード", "どのプロジェクトでも構いません。印象に残っている出来事を聞かせてください。", None)
    topic, question, project_id = next_q
    return {
        "completeness": round(filled / total * 100), "filled_items": filled, "total_items": total,
        "next_question": question, "next_topic": topic, "project_id": project_id,
    }


# ------------------------------------------------------------
# 求人のマッチング用（③マッチング担当が読む。書類と同じく「使ってよい事実」だけを根拠にする）
# ------------------------------------------------------------
# 事実の参照ID（LLM に渡し、根拠として返してもらう）
#   proj:P001       プロジェクト
#   task:12         作業
#   tool:P001:3     プロジェクトで使ったツール（project_id と tool_id の組）
#   ach:4           成果
#   learn:2         自己学習（実務経験ではない）
#   vague:task:12   推定の事実（根拠には使えない。「面談で曖昧と伝える」ギャップにだけ使う）
USABLE = ("confirmed", "recalled")
FACT_KIND_USABLE = "usable"
FACT_KIND_LEARNING = "learning"
FACT_KIND_VAGUE = "vague"


def _period(p: Project) -> str:
    if not p.start_ym:
        return "期間不明"
    s = f"{p.start_ym}〜{p.end_ym or '現在'}"
    return s if p.period_confidence in USABLE else f"{s}（期間は推定）"


def matching_facts(db: Session) -> list[dict]:
    """マッチングの根拠にできる事実の一覧。

    各要素：{"ref": 参照ID, "kind": usable|learning|vague, "project": "P001", "label": 画面用の短い説明, "text": LLM 用の説明}
    推定（estimated）の事実は kind=vague で返す（根拠には使わせない）。
    """
    facts: list[dict] = []
    for p in list_projects(db):
        head = f"{p.id} {p.title}"
        if p.confidence in USABLE:
            team = f"・{p.team_size}名{'（推定）' if p.team_size_is_estimate else ''}" if p.team_size else ""
            facts.append({
                "ref": f"proj:{p.id}", "kind": FACT_KIND_USABLE, "project": p.id,
                "label": f"{p.id} プロジェクト",
                "text": f"{head}（{p.employment_type or '雇用形態不明'}・{_period(p)}・役割:{p.role or '不明'}{team}）",
            })
        for t in p.tasks:
            detail = "・".join(x for x in (t.phase, t.ownership, t.initiative) if x)
            text = f"{head} の作業：{t.description}" + (f"（{detail}）" if detail else "")
            usable = t.confidence in USABLE
            facts.append({
                "ref": f"task:{t.id}" if usable else f"vague:task:{t.id}",
                "kind": FACT_KIND_USABLE if usable else FACT_KIND_VAGUE, "project": p.id,
                "label": f"{p.id} 作業：{t.description}", "text": text,
            })
        for pt in p.tools:
            detail = "・".join(x for x in (pt.depth, pt.usage_detail) if x)
            text = f"{head} で使ったツール：{pt.tool.name}" + (f"（{detail}）" if detail else "")
            usable = pt.confidence in USABLE
            ref = f"tool:{p.id}:{pt.tool_id}"
            facts.append({
                "ref": ref if usable else f"vague:{ref}",
                "kind": FACT_KIND_USABLE if usable else FACT_KIND_VAGUE, "project": p.id,
                "label": f"{p.id} ツール：{pt.tool.name}", "text": text,
            })
        for a in p.achievements:
            value = f"（{'約' if a.is_estimate else ''}{a.metric_value}）" if a.metric_value else ""
            usable = a.confidence in USABLE
            facts.append({
                "ref": f"ach:{a.id}" if usable else f"vague:ach:{a.id}",
                "kind": FACT_KIND_USABLE if usable else FACT_KIND_VAGUE, "project": p.id,
                "label": f"{p.id} 成果：{a.description}", "text": f"{head} の成果：{a.description}{value}",
            })
    for lr in db.scalars(select(Learning).order_by(Learning.id)):
        facts.append({
            "ref": f"learn:{lr.id}", "kind": FACT_KIND_LEARNING, "project": None,
            "label": f"自己学習：{lr.title}",
            "text": f"自己学習（実務経験ではない）：{lr.title}" + (f"（{lr.what_built}）" if lr.what_built else ""),
        })
    return facts


def resolve_fact_refs(
    facts: list[dict], refs: list[str], allowed_kinds: tuple[str, ...]
) -> list[dict]:
    """LLM が返した参照IDのうち、実在し、かつ許された種類のものだけを {ref, label, kind} で返す。
    存在しないID・推定の事実を「合う理由」の根拠にしたもの などはここで落ちる。"""
    index = {f["ref"]: f for f in facts}
    out, seen = [], set()
    for r in refs:
        f = index.get(str(r).strip())
        if f and f["kind"] in allowed_kinds and f["ref"] not in seen:
            seen.add(f["ref"])
            out.append({"ref": f["ref"], "label": f["label"], "kind": f["kind"]})
    return out


# ------------------------------------------------------------
# 希望条件（/preferences で入力。求人の採点だけに使い、応募書類には使わない）
# ------------------------------------------------------------
WORK_STYLES = ("フルリモート", "リモート併用", "出社")
EMPLOYMENT_PREFS = ("正社員", "契約社員", "業務委託", "派遣")


def _clean_list(values, *, limit: int = 10, max_len: int = 50, allowed: Optional[tuple[str, ...]] = None) -> list[str]:
    out: list[str] = []
    for v in values or []:
        v = str(v).strip()[:max_len]
        if not v or v in out or (allowed and v not in allowed):
            continue
        out.append(v)
    return out[:limit]


def get_preferences(db: Session) -> dict:
    """希望条件。未登録の項目は空"""
    p = db.scalar(select(Profile).order_by(Profile.id))
    cond = (p.desired_conditions or {}) if p else {}
    return {
        "desired_roles": (p.desired_roles or []) if p else [],
        "salary_min": cond.get("salary_min"),
        "work_styles": cond.get("work_styles", []),
        "locations": cond.get("locations", []),
        "employment_types": cond.get("employment_types", []),
        "notes": cond.get("notes"),
    }


def save_preferences(
    db: Session,
    *,
    desired_roles: list[str],
    salary_min: Optional[int],
    work_styles: list[str],
    locations: list[str],
    employment_types: list[str],
    notes: Optional[str],
) -> dict:
    """希望条件を保存する（プロフィールが無ければ、名前は空のまま作る）"""
    if salary_min is not None and not 0 < int(salary_min) < 10000:
        raise FactDbError("年収の下限は 1〜9999 万円で入力してください")
    p = db.scalar(select(Profile).order_by(Profile.id))
    if p is None:
        p = Profile(name="")
        db.add(p)
    p.desired_roles = _clean_list(desired_roles)
    p.desired_conditions = {
        "salary_min": int(salary_min) if salary_min is not None else None,
        "work_styles": _clean_list(work_styles, allowed=WORK_STYLES),
        "locations": _clean_list(locations),
        "employment_types": _clean_list(employment_types, allowed=EMPLOYMENT_PREFS),
        "notes": (notes or "").strip()[:500] or None,
    }
    db.commit()
    return get_preferences(db)


def has_preferences(prefs: dict) -> bool:
    return any(v not in (None, "", []) for v in prefs.values())


def desired_conditions(db: Session) -> dict:
    """採点のプロンプトに渡す希望条件（日本語の見出し付き）。未登録なら空"""
    prefs = get_preferences(db)
    if not has_preferences(prefs):
        return {}
    labels = {
        "desired_roles": "希望職種", "salary_min": "年収の下限（万円）", "work_styles": "受け入れられる働き方",
        "locations": "希望勤務地", "employment_types": "希望の雇用形態", "notes": "重視すること・避けたいこと",
    }
    return {labels[k]: v for k, v in prefs.items() if v not in (None, "", [])}
