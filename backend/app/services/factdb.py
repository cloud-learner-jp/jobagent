"""
経歴ファクトDBの読み書き（エージェントのツールとAPIの両方から使う）

ここに処理をまとめておくと、
  - エージェント（LLM）からの書き込み
  - デモモードの台本からの書き込み
  - 画面表示用の読み出し
がすべて同じルールを通るので、データの一貫性を保てる。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session, selectinload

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
    FieldLabel,
    InterviewLog,
    LabelChange,
    Learning,
    LearningLink,
    Profile,
    Project,
    ProjectTool,
    Task,
    Tool,
)

CONF_LABEL = {"confirmed": "確定", "recalled": "想起", "estimated": "推定"}

# 確からしさの低い順。比べるときに使う（「迷ったら低い方」のルール、ラベルを下げない判定など）
_CONF_RANK = {"estimated": 0, "recalled": 1, "confirmed": 2}


# ------------------------------------------------------------
# 項目ごとのラベルと、ラベル変更の記録
# ------------------------------------------------------------
# プロジェクトの項目名（field_labels.field）。期間は start_ym / end_ym をまとめて "period" と呼ぶ
PROJECT_FIELDS = ("period", "company", "client_industry", "employment_type", "role", "team_size", "summary")


def trigger_for(source: Optional[str], *, force: bool = False) -> str:
    """情報源から、ラベルが変わったきっかけの種類を決める"""
    if force:
        return "manual"
    return {"document": "document", "ai_suggested": "choice", "memory": "user_statement"}.get(source or "", "system")


def _latest_answer_log_id(db: Session, session_id: Optional[str]) -> Optional[int]:
    """インタビュー中なら、直前に本人が答えた質問の履歴 ID（ラベル変更のきっかけとして紐づける）"""
    if not session_id:
        return None
    return db.scalar(
        select(InterviewLog.id)
        .where(InterviewLog.session_id == session_id, InterviewLog.user_answer.is_not(None))
        .order_by(InterviewLog.id.desc())
        .limit(1)
    )


def log_label_change(
    db: Session, *, entity_type: str, entity_id: str, field: Optional[str] = None,
    old_confidence: Optional[str] = None, new_confidence: Optional[str] = None,
    old_source: Optional[str] = None, new_source: Optional[str] = None,
    old_approximate: Optional[bool] = None, new_approximate: Optional[bool] = None,
    trigger: str = "system", session_id: Optional[str] = None, note: Optional[str] = None,
) -> Optional[LabelChange]:
    """ラベルの変更を1件記録する（何も変わっていなければ記録しない）。commit は呼び出し側"""
    if (old_confidence, old_source, old_approximate) == (new_confidence, new_source, new_approximate):
        return None
    change = LabelChange(
        entity_type=entity_type, entity_id=str(entity_id), field=field,
        old_confidence=old_confidence, new_confidence=new_confidence,
        old_source=old_source, new_source=new_source,
        old_approximate=old_approximate, new_approximate=new_approximate,
        trigger=trigger, session_id=session_id,
        interview_log_id=_latest_answer_log_id(db, session_id), note=note,
    )
    db.add(change)
    return change


def get_field_labels(db: Session, entity_type: str, entity_ids: list) -> dict[str, dict[str, FieldLabel]]:
    """{entity_id: {field: FieldLabel}}。項目ごとのラベルが無い事実は入らない"""
    if not entity_ids:
        return {}
    rows = db.scalars(
        select(FieldLabel).where(
            FieldLabel.entity_type == entity_type, FieldLabel.entity_id.in_([str(i) for i in entity_ids])
        )
    )
    out: dict[str, dict[str, FieldLabel]] = {}
    for r in rows:
        out.setdefault(r.entity_id, {})[r.field] = r
    return out


def set_field_label(
    db: Session, *, entity_type: str, entity_id: str, field: str, overall: str,
    confidence: Optional[str] = None, approximate: Optional[bool] = None, source: Optional[str] = None,
    force: bool = False, session_id: Optional[str] = None,
) -> Optional[FieldLabel]:
    """1つの項目のラベルを付ける。commit は呼び出し側。

    - overall：その事実全体のラベル。項目のラベルが全体と同じで概数でもなければ、行は持たない（消す）
    - 一度付けた項目のラベルは下げない（全体のラベルと同じルール）。直したいときは force=True
    - 変わったら label_changes に記録する
    """
    _check(confidence, CONFIDENCE, "confidence")
    if not force:
        confidence = cap_confidence(confidence, source)
    entity_id = str(entity_id)
    row = db.scalar(select(FieldLabel).where(
        FieldLabel.entity_type == entity_type, FieldLabel.entity_id == entity_id, FieldLabel.field == field))
    old_conf = row.confidence if row else overall
    old_approx = bool(row.approximate) if row else False
    new_conf = old_conf
    if confidence:
        lowering = _CONF_RANK[confidence] < _CONF_RANK[old_conf]
        # 行がまだ無い（全体のラベルを引き継いでいる）なら、低いラベルも付けてよい（それがこの仕組みの目的）
        if not lowering or force or row is None:
            new_conf = confidence
    new_approx = old_approx if approximate is None else bool(approximate)

    log_label_change(
        db, entity_type=entity_type, entity_id=entity_id, field=field,
        old_confidence=old_conf, new_confidence=new_conf,
        old_approximate=old_approx, new_approximate=new_approx,
        trigger=trigger_for(source, force=force), session_id=session_id,
    )
    if new_conf == overall and not new_approx:
        if row is not None:
            db.delete(row)  # 全体と同じになったので、項目ごとの行はいらない
        return None
    if row is None:
        row = FieldLabel(entity_type=entity_type, entity_id=entity_id, field=field)
        db.add(row)
    row.confidence, row.approximate = new_conf, new_approx
    if source:
        row.source = source
    return row


def effective_confidence(labels: dict, field: str, overall: str) -> str:
    """項目のラベル（無ければ全体のラベル）"""
    fl = labels.get(field)
    return fl.confidence if fl else overall


class FactDbError(ValueError):
    """入力値の誤り。エージェントにはこのメッセージを返して言い直させる。

    決まった値の確認（_check）で断ったときは、どの項目（field）のどの値（value）を断ったかも持つ
    （AI がラベルを選び直したことを、画面で本人に見せるため）
    """

    def __init__(self, message: str, *, field: Optional[str] = None, value: Optional[str] = None):
        super().__init__(message)
        self.field = field
        self.value = value


def _check(value: Optional[str], allowed: tuple[str, ...], field: str) -> Optional[str]:
    if value is None or value == "":
        return None
    if value not in allowed:
        raise FactDbError(f"{field} は {list(allowed)} のいずれかで指定してください（受け取った値: {value}）",
                          field=field, value=value)
    return value


def cap_confidence(confidence: Optional[str], source: Optional[str]) -> Optional[str]:
    """選択肢から選んだ回答（source=ai_suggested）は「確定」にしない（「想起」まで）。

    AI の選択肢を見て選んだだけでは、本人がはっきり覚えているとは言えないため。
    エラーにして言い直させると、AI が source を memory に変えて確定のまま通す恐れがあるので、黙って下げる。
    本人が本当に覚えていれば、画面の「直す」で確定にできる（relabel_fact。こちらは下げない）
    """
    if source == "ai_suggested" and confidence == "confirmed":
        return "recalled"
    return confidence


def log_ai_cap(db: Session, *, kind: str, entity_id: str, session_id: Optional[str] = None) -> None:
    """選択肢から選んだ回答なので、AI が指定した確定を想起に下げて保存したことを残す。commit は呼び出し側"""
    log_label_change(
        db, entity_type=SAVED_KIND_ENTITY[kind], entity_id=str(entity_id),
        old_confidence="confirmed", new_confidence="recalled",
        trigger="system", session_id=session_id,
        note="AI が confirmed を指定したが、選択肢から選んだ回答（ai_suggested）なので recalled で保存した",
    )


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
    session_id: Optional[str] = None,
) -> Project:
    """プロジェクトを新規作成、または project_id を指定して更新する。

    更新時のルール（「一部の項目を足すために呼び直したら、全体のラベルが下がった」を防ぐ）：
      - 渡された項目（空でないもの）だけを書き換える。
      - プロジェクト全体の confidence は **下げない**（上げるのは可）。
        低いラベルが渡されたら、それは「今回渡した項目があいまい」という意味なので、
        今回渡した項目それぞれに、項目ごとのラベル（field_labels）として付ける。
      - period_confidence（期間のラベル）・team_size_is_estimate（人数が概数）も field_labels に入れる。
      - ラベルが変わったら label_changes に記録する（session_id があれば、直前の回答に紐づける）。
      - source（最初に何から登録したか）は変えない。
      - 本当に全体を下げたい／source を直したいとき（オーナーの手動修正など）は force=True。
        エージェントのツールからは force を渡さない。
    """
    _check(employment_type, EMPLOYMENT, "employment_type")
    _check(period_confidence, CONFIDENCE[:3], "period_confidence")
    _check(confidence, CONFIDENCE, "confidence")
    _check(source, SOURCE, "source")
    if not force:
        # 選択肢から選んだ回答は確定にしない（更新で source を渡さなければ、最初に登録したときの source で判断）
        existing = db.get(Project, project_id) if project_id else None
        cap_src = source or (existing.source if existing else None)
        confidence = cap_confidence(confidence, cap_src)
        period_confidence = cap_confidence(period_confidence, cap_src)

    # 今回渡された項目（あいまいなら、項目ごとのラベルを付ける対象）
    given = {
        "period": bool(start_ym or end_ym), "company": bool(company), "client_industry": bool(client_industry),
        "employment_type": bool(employment_type), "role": bool(role), "team_size": bool(team_size),
        "summary": bool(summary),
    }
    field_conf: dict[str, str] = {}  # 項目 → その項目に付けるラベル
    label_source = source  # 項目ごとのラベルの情報源（更新時は全体の source を変えないので、別に覚えておく）

    if project_id:
        p = _require_project(db, project_id)
        if confidence and not force and _CONF_RANK[confidence] < _CONF_RANK[p.confidence]:
            # 全体のラベルは据え置き、あいまいさは今回渡した項目ごとに残す（情報を捨てない）
            field_conf = {f: confidence for f, g in given.items() if g}
            confidence = None
        elif confidence and confidence != p.confidence:
            log_label_change(
                db, entity_type="project", entity_id=p.id,
                old_confidence=p.confidence, new_confidence=confidence,
                old_source=p.source, new_source=source if force and source else p.source,
                trigger=trigger_for(source, force=force), session_id=session_id,
            )
        if not force:
            source = None
    else:
        if not title:
            raise FactDbError("新しいプロジェクトには title が必要です")
        p = Project(id=_next_project_id(db), title=title,
                    confidence=confidence or cap_confidence("confirmed", source) or "confirmed")
        db.add(p)

    if given["period"] and period_confidence:
        field_conf["period"] = period_confidence

    fields = dict(
        title=title, company=company, client_industry=client_industry,
        employment_type=employment_type, start_ym=start_ym, end_ym=end_ym,
        role=role, team_size=team_size, summary=summary,
        confidence=confidence, source=source,
    )
    for k, v in fields.items():
        if v is not None and v != "":
            setattr(p, k, v)
    db.flush()

    # 項目ごとのラベル（期間・人数など）。全体と同じなら行は作られない
    approx = {"team_size": True} if team_size and team_size_is_estimate else {}
    for f in sorted(set(field_conf) | set(approx)):
        set_field_label(
            db, entity_type="project", entity_id=p.id, field=f, overall=p.confidence,
            confidence=field_conf.get(f), approximate=approx.get(f), source=label_source,
            force=force, session_id=session_id,
        )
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
    confidence: Optional[str] = None,
    source: Optional[str] = None,
) -> Task:
    """作業を1件記録する。confidence・source が空なら確定・本人の記憶（本人が話したこと）"""
    _require_project(db, project_id)
    t = Task(
        project_id=project_id,
        description=description,
        phase=_check(phase, PHASE, "phase"),
        ownership=_check(ownership, OWNERSHIP, "ownership"),
        initiative=_check(initiative, INITIATIVE, "initiative"),
        frequency=frequency or None,
        source=_check(source, SOURCE, "source") or "memory",
    )
    t.confidence = cap_confidence(_check(confidence, CONFIDENCE, "confidence") or "confirmed", t.source)
    db.add(t)
    db.commit()
    return t


def update_task(db: Session, *, task_id: int, session_id: Optional[str] = None, **changes) -> Task:
    t = db.get(Task, task_id)
    if t is None:
        raise FactDbError(f"作業 {task_id} は存在しません")
    checks = {"phase": PHASE, "ownership": OWNERSHIP, "initiative": INITIATIVE,
              "confidence": CONFIDENCE, "source": SOURCE}
    # ラベルが変わるなら記録する（例：推定 → 資料で確認して確定）
    new_src = changes.get("source") or t.source
    new_conf = changes.get("confidence") or t.confidence
    if changes.get("confidence") and new_conf in _CONF_RANK:
        new_conf = changes["confidence"] = cap_confidence(new_conf, new_src)
    if new_conf in _CONF_RANK and new_src in SOURCE:
        log_label_change(
            db, entity_type="task", entity_id=str(t.id), old_confidence=t.confidence, new_confidence=new_conf,
            old_source=t.source, new_source=new_src, trigger=trigger_for(changes.get("source") or None),
            session_id=session_id,
        )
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
    confidence: Optional[str] = None,
    source: Optional[str] = None,
    session_id: Optional[str] = None,
) -> ProjectTool:
    """プロジェクトで使ったツールを記録する。記録済みなら保存し直す。

    - 新規：confidence・source が空なら確定・本人の記憶
    - 保存し直し：空の項目は変えない（以前は空でも確定で上書きしていたため、想起が勝手に確定に上がっていた）
    """
    _require_project(db, project_id)
    _check(confidence, CONFIDENCE, "confidence")
    _check(source, SOURCE, "source")
    _check(depth, DEPTH, "depth")
    _check(category, TOOL_CATEGORY, "category")
    tool = db.scalar(select(Tool).where(Tool.name == tool_name))
    if tool is None:
        tool = Tool(name=tool_name, category=category or None)  # 空文字は「未設定」（DB の CHECK 制約に通らないため）
        db.add(tool)
        db.flush()
    pt = db.get(ProjectTool, (project_id, tool.id))
    if pt is None:
        pt = ProjectTool(project_id=project_id, tool_id=tool.id)
        db.add(pt)
        new_src = source or "memory"
        new_conf = cap_confidence(confidence or "confirmed", new_src)
    else:
        new_src = source or pt.source
        new_conf = cap_confidence(confidence, new_src) if confidence else pt.confidence
        # 記録済みのツールを、別のラベルで保存し直した（例：想起 → 資料で確認して確定）
        log_label_change(
            db, entity_type="project_tool", entity_id=f"{project_id}:{tool.id}",
            old_confidence=pt.confidence, new_confidence=new_conf,
            old_source=pt.source, new_source=new_src,
            trigger=trigger_for(source or "memory"), session_id=session_id,
        )
    pt.usage_detail = usage_detail or pt.usage_detail
    pt.depth = depth or pt.depth
    pt.confidence = new_conf
    pt.source = new_src
    db.commit()
    return pt


def add_achievement(
    db: Session,
    *,
    project_id: str,
    description: str,
    metric_value: Optional[str] = None,
    is_estimate: bool = False,
    confidence: Optional[str] = None,
    source: Optional[str] = None,
) -> Achievement:
    """成果を1件記録する。confidence・source が空なら確定・本人の記憶"""
    _require_project(db, project_id)
    a = Achievement(
        project_id=project_id,
        description=description,
        metric_value=metric_value or None,
        is_estimate=bool(is_estimate),
        source=_check(source, SOURCE, "source") or "memory",
    )
    a.confidence = cap_confidence(_check(confidence, CONFIDENCE, "confidence") or "confirmed", a.source)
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
    confidence: Optional[str] = None,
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


def _project_labels(p: Project) -> dict:
    """そのプロジェクトの項目ごとのラベル {field: FieldLabel}"""
    db = object_session(p)
    return get_field_labels(db, "project", [p.id]).get(p.id, {}) if db else {}


def project_to_dict(p: Project) -> dict:
    labels = _project_labels(p)
    return {
        "id": p.id,
        "title": p.title,
        "company": p.company,
        "employmentType": p.employment_type,
        "startYm": p.start_ym,
        "endYm": p.end_ym,
        # 期間のラベル（項目ごとのラベルが無ければ全体のラベル）。期間が未入力なら None
        "periodConfidence": effective_confidence(labels, "period", p.confidence) if p.start_ym else None,
        # 全体と違う項目だけ（例：{"teamSize": {"confidence": "confirmed", "approximate": true}}）
        "fieldLabels": {
            _camel(f): {"confidence": fl.confidence, "approximate": bool(fl.approximate)} for f, fl in labels.items()
        },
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
#   repo:5          自己学習に付けたリポジトリの解析結果（learning_links.id。実務経験ではない）
#   vague:task:12   推定の事実（根拠には使えない。「面談で曖昧と伝える」ギャップにだけ使う）
USABLE = ("confirmed", "recalled")
FACT_KIND_USABLE = "usable"
FACT_KIND_LEARNING = "learning"
FACT_KIND_VAGUE = "vague"


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(w.capitalize() for w in rest)


def _period(p: Project, labels: dict) -> str:
    if not p.start_ym:
        return "期間不明"
    s = f"{p.start_ym}〜{p.end_ym or '現在'}"
    return s if effective_confidence(labels, "period", p.confidence) in USABLE else f"{s}（期間は推定）"


def _team(p: Project, labels: dict) -> str:
    if not p.team_size:
        return ""
    fl = labels.get("team_size")
    if fl and fl.confidence not in USABLE:
        note = "（推定）"
    elif fl and fl.approximate:
        note = "（概数）"
    else:
        note = ""
    return f"・{p.team_size}名{note}"


def matching_facts(db: Session) -> list[dict]:
    """マッチングの根拠にできる事実の一覧。

    各要素：{"ref": 参照ID, "kind": usable|learning|vague, "project": "P001", "label": 画面用の短い説明, "text": LLM 用の説明}
    推定（estimated）の事実は kind=vague で返す（根拠には使わせない）。
    """
    facts: list[dict] = []
    projects = list_projects(db)
    all_labels = get_field_labels(db, "project", [p.id for p in projects])
    for p in projects:
        head = f"{p.id} {p.title}"
        labels = all_labels.get(p.id, {})
        if p.confidence in USABLE:
            team = _team(p, labels)
            facts.append({
                "ref": f"proj:{p.id}", "kind": FACT_KIND_USABLE, "project": p.id,
                "label": f"{p.id} プロジェクト",
                "text": f"{head}（{p.employment_type or '雇用形態不明'}・{_period(p, labels)}・役割:{p.role or '不明'}{team}）",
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
    for lr in list_learnings(db):
        detail = "・".join(x for x in (lr.period, lr.what_built) if x)
        facts.append({
            "ref": f"learn:{lr.id}", "kind": FACT_KIND_LEARNING, "project": None,
            "label": f"自己学習：{lr.title}",
            "text": f"自己学習（実務経験ではない）：{lr.title}" + (f"（{detail}）" if detail else ""),
        })
        for link in lr.links:
            if link.analysis:
                facts.append({
                    "ref": f"repo:{link.id}", "kind": FACT_KIND_LEARNING, "project": None,
                    "label": f"自己学習：{lr.title} のリポジトリ {link.analysis.get('full_name') or link.url}",
                    "text": repo_fact_text(lr, link),
                })
    return facts


def repo_fact_text(lr: Learning, link: LearningLink) -> str:
    """リポジトリの解析結果を、書類を書く役に渡す説明文にする"""
    a = link.analysis or {}
    ev = a.get("ai_evidence") or {}
    coding = "、".join(x["name"] for x in ev.get("coding_agents") or [])
    frameworks = "、".join(x["name"] for x in ev.get("agent_frameworks") or [])
    url = "" if a.get("private") else f"・URL {a.get('html_url') or link.url}"
    rows = [
        f"自己学習・個人開発（実務経験ではない）：{lr.title} のリポジトリ {a.get('full_name') or link.url}"
        f"（{a.get('period') or '期間不明'}・コミット{a.get('commit_count') or 0}件{url}）",
        a.get("authorship") or "",
        f"{'作ったもの' if a.get('own_commits') != 0 else 'リポジトリの内容'}：{a.get('summary') or ''}",
        f"主な機能：{'／'.join(a.get('features') or [])}",
        f"使った技術：{'、'.join(a.get('technologies') or [])}",
        f"実装から読み取れること：{'／'.join(a.get('learned') or [])}",
    ]
    mine = a.get("own_commits") != 0   # 0 件なら他の人のリポジトリ（本人が AI を使ったわけではない）
    if coding:
        rows.append(f"{'AIコーディングエージェントを使って開発' if mine else 'このリポジトリはAIコーディングエージェントで開発されている'}（確認済みの痕跡）：{coding}")
    if frameworks:
        rows.append(f"{'AIエージェント・LLM のライブラリを使って開発' if mine else 'このリポジトリが使っているAI・LLM のライブラリ'}（確認済み）：{frameworks}")
    if a.get("ai_usage"):
        rows.append(f"AIの使い方：{a['ai_usage']}")
    return "。".join(r.rstrip("。") for r in rows if r and not r.endswith("：")) + "。"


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


# ------------------------------------------------------------
# 自己学習（/learning で登録。実務経験とは分けて、書類の「自己研鑽」の欄に使う）
# ------------------------------------------------------------
MAX_LINKS = 10


def list_learnings(db: Session) -> list[Learning]:
    return list(db.scalars(select(Learning).options(selectinload(Learning.links)).order_by(Learning.id)))


def save_learning(
    db: Session, learning_id: Optional[int], *, title: str, what_built: Optional[str] = None,
    period: Optional[str] = None, urls: Optional[list[str]] = None,
) -> Learning:
    """自己学習を作る・直す。URL は入れ直す（外した URL は消え、同じ URL の解析結果は残る。並びは登録順）"""
    from app.services import github_repo

    title = (title or "").strip()
    if not title:
        raise FactDbError("タイトルを入力してください")
    clean: list[str] = []
    for u in urls or []:
        if not (u or "").strip():
            continue
        try:
            u = github_repo.validate_link(u)
        except github_repo.RepoError as e:
            raise FactDbError(str(e)) from e
        if u not in clean:
            clean.append(u)
    if len(clean) > MAX_LINKS:
        raise FactDbError(f"URL は {MAX_LINKS} 件までです")

    if learning_id is None:
        lr = Learning(title=title[:200])
        db.add(lr)
    else:
        lr = db.get(Learning, learning_id)
        if lr is None:
            raise FactDbError(f"自己学習 {learning_id} は存在しません")
        lr.title = title[:200]
    lr.what_built = (what_built or "").strip() or None
    lr.period = (period or "").strip()[:50] or None
    lr.repo_url = None   # 古い列は使わない（links に移した）
    keep = {link.url: link for link in lr.links}
    lr.links = [keep.get(u) or LearningLink(url=u) for u in clean]
    db.commit()
    db.refresh(lr)
    return lr


def delete_learning(db: Session, learning_id: int) -> None:
    lr = db.get(Learning, learning_id)
    if lr is None:
        raise FactDbError(f"自己学習 {learning_id} は存在しません")
    db.delete(lr)
    db.commit()


def save_link_analysis(
    db: Session, link: LearningLink, *, analysis: Optional[dict] = None,
    error: Optional[str] = None, model: Optional[str] = None,
) -> None:
    """リポジトリの解析結果（または失敗の理由）を保存する。失敗しても前回の結果は残す"""
    if analysis is not None:
        link.analysis = analysis
        link.model = model
        link.analyzed_at = datetime.now(timezone.utc)
    link.analysis_error = error
    db.commit()


def learning_to_dict(lr: Learning) -> dict:
    """画面用（schemas.LearningItem の形）"""
    from app.services import github_repo

    def at(dt):
        return None if dt is None else (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()

    return {
        "id": lr.id, "title": lr.title, "what_built": lr.what_built, "period": lr.period,
        "links": [{
            "id": link.id, "url": link.url,
            "is_github": github_repo.parse_github_url(link.url) is not None,
            "analysis": link.analysis, "analysis_error": link.analysis_error,
            "analyzed_at": at(link.analyzed_at),
        } for link in lr.links],
    }


# ------------------------------------------------------------
# 画面から本人がラベルを直す・AI の選び直しを記録する
# ------------------------------------------------------------
# 画面の保存チップの種類（kind）→ label_changes の entity_type
SAVED_KIND_ENTITY = {"project": "project", "task": "task", "tool": "project_tool",
                     "achievement": "achievement", "episode": "episode"}
# 決まった値で断ったときに「ラベルの選び直し」として扱う項目
LABEL_FIELDS = ("confidence", "source", "period_confidence")


def _fact_row(db: Session, kind: str, entity_id: str):
    """保存チップの種類と ID から、その事実の行を取る。無ければ None。

    ツールの ID は「プロジェクトID:ツールID」（例：P001:3）
    """
    if kind == "project":
        return db.get(Project, entity_id)
    if kind == "tool":
        project_id, _, tool_id = entity_id.partition(":")
        return db.get(ProjectTool, (project_id, int(tool_id))) if tool_id.isdigit() else None
    model = {"task": Task, "achievement": Achievement, "episode": Episode}.get(kind)
    if model is None or not entity_id.isdigit():
        return None
    return db.get(model, int(entity_id))


def fact_confidence(db: Session, kind: str, entity_id: str) -> Optional[str]:
    """その事実の今のラベル（削除済み・不明なら None）。保存した会話を画面に戻すときに、最新のラベルで出す"""
    row = _fact_row(db, kind, str(entity_id))
    return row.confidence if row is not None else None


def manually_relabeled(db: Session, kind: str, entity_id: str) -> bool:
    """本人が画面からラベルを直したことがあるか（保存した会話を戻すとき、選び直しの警告を「確認済み」で出す）"""
    entity = SAVED_KIND_ENTITY.get(kind)
    return entity is not None and db.scalar(
        select(LabelChange.id).where(LabelChange.entity_type == entity, LabelChange.entity_id == str(entity_id),
                                     LabelChange.trigger == "manual").limit(1)
    ) is not None


def relabel_fact(db: Session, *, kind: str, entity_id: str, confidence: str,
                 session_id: Optional[str] = None) -> str:
    """本人が画面からラベルを直す（AI を通さない）。上げることも下げることもできる。

    label_changes に「手動修正（manual）」として残す。項目ごとのラベル（field_labels）はそのまま
    """
    if kind not in SAVED_KIND_ENTITY:
        raise FactDbError(f"事実の種類が不正です：{kind}")
    _check(confidence, CONFIDENCE, "confidence")
    if not confidence:
        raise FactDbError("ラベルを指定してください")
    row = _fact_row(db, kind, str(entity_id))
    if row is None:
        raise FactDbError("その事実は見つかりません（削除された可能性があります）")
    log_label_change(
        db, entity_type=SAVED_KIND_ENTITY[kind], entity_id=str(entity_id),
        old_confidence=row.confidence, new_confidence=confidence,
        trigger="manual", session_id=session_id, note="画面から本人が修正",
    )
    row.confidence = confidence
    db.commit()
    return confidence


def log_ai_relabel(db: Session, *, kind: str, entity_id: str, field: str, rejected: str,
                   saved: Optional[str], session_id: Optional[str] = None) -> None:
    """AI が決まっていない値を指定して断られ、別の値を選び直して保存したことを残す。commit は呼び出し側。

    断った値はラベルではないので old_confidence には入れず、note に書く
    """
    log_label_change(
        db, entity_type=SAVED_KIND_ENTITY[kind], entity_id=str(entity_id),
        old_confidence=None, new_confidence=saved if field != "source" else None,
        old_source=None, new_source=saved if field == "source" else None,
        trigger="system", session_id=session_id,
        note=f"AI が最初に指定した {field}「{rejected}」は決まっていない値のため断り、AI が「{saved}」を選び直した",
    )
