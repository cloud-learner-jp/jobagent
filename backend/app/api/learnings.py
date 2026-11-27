"""
自己学習 API（/learning の画面）

  GET    /api/learnings                               … 一覧
  POST   /api/learnings                               … 作る
  PUT    /api/learnings/{id}                          … 直す（URL は並べ直し。同じ URL の解析結果は残る）
  DELETE /api/learnings/{id}                          … 消す
  POST   /api/learnings/{id}/links/{link_id}/analyze  … GitHub のリポジトリを読んで解析する（10〜30秒）
"""
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import Field

from app.agents.repo_analyzer.runner import analyze_link
from app.db.session import SessionLocal
from app.schemas import CamelModel, LearningItem
from app.services import factdb, github_repo

router = APIRouter(prefix="/api/learnings")


class LearningInput(CamelModel):
    title: str = Field(..., max_length=200)
    what_built: Optional[str] = Field(None, max_length=4000)
    period: Optional[str] = Field(None, max_length=50)
    urls: list[str] = Field(default_factory=list, max_length=factdb.MAX_LINKS)


def _item(lr) -> LearningItem:
    return LearningItem.model_validate(factdb.learning_to_dict(lr))


@router.get("", response_model=list[LearningItem], response_model_by_alias=True)
def list_learnings() -> list[LearningItem]:
    with SessionLocal() as db:
        return [_item(lr) for lr in factdb.list_learnings(db)]


def _save(learning_id: Optional[int], body: LearningInput) -> LearningItem:
    with SessionLocal() as db:
        try:
            lr = factdb.save_learning(db, learning_id, title=body.title, what_built=body.what_built,
                                      period=body.period, urls=body.urls)
        except factdb.FactDbError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        return _item(lr)


@router.post("", response_model=LearningItem, response_model_by_alias=True)
def create_learning(body: LearningInput) -> LearningItem:
    return _save(None, body)


@router.put("/{learning_id}", response_model=LearningItem, response_model_by_alias=True)
def update_learning(learning_id: int, body: LearningInput) -> LearningItem:
    return _save(learning_id, body)


@router.delete("/{learning_id}", status_code=204)
def delete_learning(learning_id: int) -> None:
    with SessionLocal() as db:
        try:
            factdb.delete_learning(db, learning_id)
        except factdb.FactDbError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e


@router.post("/{learning_id}/links/{link_id}/analyze", response_model=LearningItem, response_model_by_alias=True)
async def analyze(learning_id: int, link_id: int) -> LearningItem:
    try:
        return LearningItem.model_validate(await analyze_link(learning_id, link_id))
    except github_repo.RepoError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
