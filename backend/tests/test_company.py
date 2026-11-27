"""企業研究（公式サイトを1ページだけ読む）のテスト。ネットワークには出ない

- 求人サイト・社内のアドレス・http 以外の URL は受け付けない
- robots.txt で禁止されていれば読まない。リダイレクト先が求人サイトでも読まない
- HTML から本文だけを取り出す（script・メニューは除く）
- 書類の掛け合いで、整理した人物像が根拠（company:）として使われ、同じ URL は使い回す
- 読めなかったら、企業研究なしで書類を仕上げる
"""
from __future__ import annotations

import asyncio

import httpx
import pytest
from sqlalchemy import create_engine, inspect, text

from app.agents.documents import runner
from app.agents.documents.demo import DemoAgents
from app.db.migrations import add_missing_columns
from app.services import company, documents, factdb
from app.services.company import CompanyError

PAGE = """<html><head><title>架空テック株式会社｜採用情報</title><script>var x = 1;</script></head>
<body><nav>ホーム 会社概要 お問い合わせ</nav>
<h1>私たちの事業</h1><p>架空テックは、クラウドの運用代行事業を行っています。</p>
<h2>求める人物像</h2><p>自ら課題を見つけて動ける人</p><p>チームで学び合える人</p>
<h2>大切にしている価値観</h2><p>安定こそ最大のサービス</p>
<footer>© 架空テック</footer></body></html>"""


# ---------- URL の確認 ----------
@pytest.mark.parametrize("url", [
    "https://doda.jp/DodaFront/View/JobSearchDetail/j_jid__123/",
    "https://www.rikunabi.com/x", "https://next.rikunabi.com/x",
    "ftp://example.com/", "javascript:alert(1)", "https://user:pass@example.com/",
])
def test_rejects_job_sites_and_bad_urls(url):
    with pytest.raises(CompanyError):
        company.validate_url(url, resolve=False)


def test_rejects_local_addresses():
    for url in ("http://localhost:8000/api/jobs", "http://127.0.0.1/", "http://192.168.0.1/"):
        with pytest.raises(CompanyError):
            company.validate_url(url)


def test_extract_text_skips_script_and_menus():
    title, body = company.extract_text(PAGE)
    assert title == "架空テック株式会社｜採用情報"
    assert "自ら課題を見つけて動ける人" in body
    assert "var x" not in body and "お問い合わせ" not in body and "©" not in body


# ---------- 読む（テスト用の通信） ----------
def _transport(robots: str = "", pages: dict | None = None):
    pages = pages or {}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text=robots) if robots else httpx.Response(404)
        if str(req.url) in pages:
            return pages[str(req.url)]
        return httpx.Response(200, text=PAGE, headers={"content-type": "text/html; charset=utf-8"})

    return httpx.MockTransport(handler)


def _fetch(url, transport):
    return asyncio.run(company.fetch_page(url, transport=transport, resolve=False))


def test_fetch_reads_one_page():
    url, title, body = _fetch("https://kakuu-tech.example/recruit", _transport())
    assert url == "https://kakuu-tech.example/recruit"
    assert "安定こそ最大のサービス" in body


def test_fetch_respects_robots_txt():
    with pytest.raises(CompanyError, match="robots.txt"):
        _fetch("https://kakuu-tech.example/recruit", _transport(robots="User-agent: *\nDisallow: /"))


def test_fetch_rejects_redirect_to_job_site():
    t = _transport(pages={"https://kakuu-tech.example/jobs": httpx.Response(
        302, headers={"location": "https://doda.jp/some/job"})})
    with pytest.raises(CompanyError, match="求人サイト"):
        _fetch("https://kakuu-tech.example/jobs", t)


def test_fetch_rejects_non_html():
    t = _transport(pages={"https://kakuu-tech.example/a.pdf": httpx.Response(
        200, content=b"%PDF", headers={"content-type": "application/pdf"})})
    with pytest.raises(CompanyError, match="HTML"):
        _fetch("https://kakuu-tech.example/a.pdf", t)


# ---------- 書類の掛け合いとつなぐ ----------
@pytest.fixture
def career(db):
    p = factdb.upsert_project(db, title="架空商事のAWS運用", start_ym="2022-04")
    factdb.add_task(db, project_id=p.id, description="障害対応の一次切り分け", ownership="主担当")
    return p


@pytest.fixture
def run(monkeypatch, session_factory):
    monkeypatch.setattr(runner, "SessionLocal", session_factory)
    monkeypatch.setenv("DOCUMENT_DEMO_DELAY", "0")

    def _run(**kw):
        with session_factory() as db:
            doc_id = documents.create_document(db, kind="resume_apply", **kw).id

        async def collect():
            return [ev async for ev in runner.write_document(doc_id, DemoAgents())]

        return asyncio.run(collect())

    return _run


def _final(events):
    return next(e for e in events if e["type"] == "document")["document"]


def test_pasted_company_text_is_used_as_evidence(run, career):
    _, body = company.extract_text(PAGE)
    events = run(company_text="架空テック株式会社\n" + body)
    info = next(e for e in events if e["type"] == "company")["company"]
    assert info["values"] == ["安定こそ最大のサービス"]
    assert "自ら課題を見つけて動ける人" in info["idealCandidate"]
    doc = _final(events)
    refs = [f for sec in doc["sections"] for s in sec["sentences"] for f in s["facts"]]
    assert any(f["kind"] == "company" for f in refs)       # 企業の価値観に触れる文が、根拠付きで残る
    assert doc["company"]["id"] == info["id"]


def test_same_url_is_fetched_once(run, career, monkeypatch):
    calls = []

    async def fake_fetch(url, **kw):
        calls.append(url)
        title, body = company.extract_text(PAGE)
        return url, title, body

    monkeypatch.setattr(company, "fetch_page", fake_fetch)
    monkeypatch.setattr(company, "_check_public_host", lambda host: None)
    run(company_url="https://kakuu-tech.example/recruit")
    events = run(company_url="https://kakuu-tech.example/recruit")
    assert calls == ["https://kakuu-tech.example/recruit"]   # 2回目は保存済みを使う
    assert _final(events)["company"]["company"].startswith("架空テック")


def test_unreadable_page_continues_without_company(run, career, monkeypatch):
    async def fail(url, **kw):
        raise CompanyError("このサイトは robots.txt でプログラムからの読み込みを禁止しています")

    monkeypatch.setattr(company, "fetch_page", fail)
    monkeypatch.setattr(company, "_check_public_host", lambda host: None)
    events = run(company_url="https://kakuu-tech.example/recruit")
    assert any(e["type"] == "notice" for e in events)
    doc = _final(events)
    assert doc["status"] == "done" and doc["company"] is None


def test_job_site_url_is_rejected_when_creating(db, career):
    with pytest.raises(documents.DocumentError, match="求人サイト"):
        documents.create_document(db, kind="resume_apply", company_url="https://doda.jp/x")


# ---------- あとから足した列 ----------
def test_add_missing_columns_to_existing_table(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:  # 列を足す前の documents 表
        conn.execute(text("CREATE TABLE documents (id VARCHAR(20) PRIMARY KEY, kind VARCHAR(30))"))
    assert add_missing_columns(engine) == ["documents.company_url", "documents.company_profile_id"]
    assert add_missing_columns(engine) == []
    cols = {c["name"] for c in inspect(engine).get_columns("documents")}
    assert {"company_url", "company_profile_id"} <= cols
    engine.dispose()
