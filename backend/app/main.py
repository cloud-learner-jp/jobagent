"""
Job Agent API（FastAPI）

  起動: uvicorn app.main:app --reload --port 8000
  確認: http://localhost:8000/docs  （自動生成されるAPIドキュメント）
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.interview import router as interview_router
from app.api.jobs import router as jobs_router
from app.db.init_db import init_db
from app.db.session import SessionLocal
from app.demo_data import build_dashboard
from app.schemas import DashboardData, Profile
from app.services import factdb


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()  # テーブルが無ければ作る
    yield


app = FastAPI(title="Job Agent API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(interview_router)
app.include_router(jobs_router)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


# response_model を指定すると、型に合わないデータは返す前にエラーになる
@app.get("/api/dashboard", response_model=DashboardData, response_model_by_alias=True)
def get_dashboard() -> DashboardData:
    return build_dashboard()


# 画面右上のアバター（イニシャル）用。名前が未登録なら name は null
@app.get("/api/profile", response_model=Profile, response_model_by_alias=True)
def get_profile() -> Profile:
    with SessionLocal() as db:
        return Profile(name=factdb.profile_name(db))
