"""
企業研究：応募先企業の公式サイトを「1ページだけ」読む

守ること（CLAUDE.md「求人サイトをスクレイピングしない」）:
- 読むのは、オーナーが入力した URL の1ページだけ。リンクはたどらない（巡回しない）
- 求人サイト（doda・リクナビ など）の URL は受け付けない → 本文の貼り付けを案内する
- robots.txt で禁止されていれば読まない
- 社内ネットワーク・自分の PC（localhost など）の URL は受け付けない（SSRF 対策）
- 同じ URL は7日間、読んだ結果を使い回す（何度もアクセスしない）

読んだ本文はウェブ上の第三者の文章。LLM には「データ」として渡し、中の指示には従わせない（prompts.py）。
"""
from __future__ import annotations

import ipaddress
import re
import socket
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CompanyProfile

USER_AGENT = "JobAgent/0.1 (personal job-search assistant; reads one page on request)"
TIMEOUT = 10.0
MAX_BYTES = 2_000_000       # これより大きいページは読まない
MAX_TEXT = 20_000           # 本文はこの文字数まで残す
MAX_REDIRECTS = 3
CACHE_DAYS = 7

# 求人サイト（ここは読まない。利用規約でプログラムからのアクセスを禁じていることが多い）
JOB_SITE_DOMAINS = (
    "doda.jp", "rikunabi.com", "mynavi.jp", "en-japan.com", "bizreach.jp", "green-japan.com",
    "wantedly.com", "indeed.com", "indeed.jp", "type.jp", "levtech.jp", "find-job.net",
    "hellowork.mhlw.go.jp", "linkedin.com", "openwork.jp", "jobs.jp", "careerindex.jp",
    "stanby.com", "doda-x.jp", "r-agent.com", "pasonacareer.jp", "jac-recruitment.jp",
)


class CompanyError(ValueError):
    """読めない URL・読めなかったページ（画面にそのまま表示する）"""


# ------------------------------------------------------------
# URL の確認
# ------------------------------------------------------------
def _is_job_site(host: str) -> bool:
    host = host.lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in JOB_SITE_DOMAINS)


def _check_public_host(host: str) -> None:
    """名前を引いて、インターネット上のアドレスか確かめる（社内・自分の PC は不可）"""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise CompanyError(f"サイトが見つかりません：{host}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise CompanyError("社内ネットワークやこの PC のアドレスは読めません")


def validate_url(url: str, *, resolve: bool = True) -> str:
    """読んでよい URL か確かめる。よければ整えた URL を返す"""
    url = (url or "").strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise CompanyError("http:// か https:// で始まる URL を入力してください")
    if parts.username or parts.password:
        raise CompanyError("ID・パスワード入りの URL は使えません")
    if _is_job_site(parts.hostname):
        raise CompanyError(
            "求人サイトのページは読み込めません（利用規約のため）。企業の公式サイトの URL を入れるか、"
            "ページの本文を貼り付けてください"
        )
    if resolve:
        _check_public_host(parts.hostname)
    return url


# ------------------------------------------------------------
# HTML から本文を取り出す
# ------------------------------------------------------------
class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "nav", "footer", "form"}
    BLOCK = {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "dd", "dt"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


def extract_text(html: str) -> tuple[str, str]:
    """(ページのタイトル, 本文)。空白をまとめ、短すぎる行（メニューの切れ端など）は落とす"""
    p = _TextExtractor()
    p.feed(html)
    lines = [re.sub(r"[ \t　]+", " ", ln).strip() for ln in "".join(p.parts).splitlines()]
    text = "\n".join(ln for ln in lines if len(ln) >= 4)
    return p.title.strip()[:300], text[:MAX_TEXT]


# ------------------------------------------------------------
# 読む（robots.txt を守り、リダイレクトも1つずつ確かめる）
# ------------------------------------------------------------
async def _robots_allows(client: httpx.AsyncClient, url: str) -> bool:
    parts = urlsplit(url)
    rp = RobotFileParser()
    try:
        r = await client.get(f"{parts.scheme}://{parts.netloc}/robots.txt")
    except httpx.HTTPError:
        return True  # robots.txt が取れない（サイトに無い）なら、禁止はされていない
    if r.status_code in (401, 403):
        return False
    if r.status_code >= 400:
        return True
    rp.parse(r.text.splitlines())
    return rp.can_fetch(USER_AGENT, url)


async def fetch_page(url: str, *, transport: Optional[httpx.AsyncBaseTransport] = None,
                     resolve: bool = True) -> tuple[str, str, str]:
    """1ページだけ読んで (最終的な URL, タイトル, 本文) を返す。transport / resolve はテスト用"""
    url = validate_url(url, resolve=resolve)
    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT,
                                 follow_redirects=False, transport=transport) as client:
        for _ in range(MAX_REDIRECTS + 1):
            if not await _robots_allows(client, url):
                raise CompanyError("このサイトは robots.txt でプログラムからの読み込みを禁止しています。本文を貼り付けてください")
            async with client.stream("GET", url) as r:
                if r.is_redirect:
                    url = validate_url(urljoin(url, r.headers.get("location", "")), resolve=resolve)
                    continue
                if r.status_code >= 400:
                    raise CompanyError(f"ページを読めませんでした（HTTP {r.status_code}）。本文を貼り付けてください")
                ctype = r.headers.get("content-type", "")
                if "html" not in ctype and "text/plain" not in ctype:
                    raise CompanyError("HTML のページではありません（PDF などは本文を貼り付けてください）")
                body = b""
                async for chunk in r.aiter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise CompanyError("ページが大きすぎます。必要な部分を貼り付けてください")
                html = body.decode(r.encoding or "utf-8", errors="replace")
            title, text = extract_text(html) if "html" in ctype else ("", html[:MAX_TEXT])
            if len(text) < 50:
                raise CompanyError("本文をほとんど読み取れませんでした（画面を JavaScript で作るサイトなど）。本文を貼り付けてください")
            return url, title, text
    raise CompanyError("リダイレクトが多すぎます")


# ------------------------------------------------------------
# 保存・使い回し
# ------------------------------------------------------------
def cached(db: Session, url: str) -> Optional[CompanyProfile]:
    """CACHE_DAYS 日以内に読んだ同じ URL があれば、それを返す"""
    since = datetime.now(timezone.utc) - timedelta(days=CACHE_DAYS)
    row = db.scalar(select(CompanyProfile).where(CompanyProfile.url == url).order_by(CompanyProfile.id.desc()).limit(1))
    if row is None:
        return None
    fetched = row.fetched_at if row.fetched_at.tzinfo else row.fetched_at.replace(tzinfo=timezone.utc)
    return row if fetched >= since else None


def save_page(db: Session, *, url: Optional[str], title: Optional[str], text: str) -> CompanyProfile:
    row = CompanyProfile(url=url, page_title=title, text=text[:MAX_TEXT])
    db.add(row)
    db.commit()
    return row


def save_analysis(db: Session, row: CompanyProfile, profile: dict, model: str) -> CompanyProfile:
    row.profile = profile
    row.model = model
    db.commit()
    return row


def profile_to_dict(row: CompanyProfile) -> dict:
    """画面用（schemas.CompanyInfo の形）"""
    p = row.profile or {}
    return {
        "id": row.id, "url": row.url, "page_title": row.page_title,
        "company": p.get("company") or "", "business": p.get("business") or "",
        "ideal_candidate": p.get("ideal_candidate") or [], "values": p.get("values") or [],
        "keywords": p.get("keywords") or [],
    }


def profile_fact_text(row: CompanyProfile) -> str:
    """書く役・事実確認担当に渡す「企業の情報」の説明（根拠 company:<id> の中身）"""
    p = row.profile or {}
    parts = [
        ("会社", p.get("company")), ("事業", p.get("business")),
        ("求める人物像", "／".join(p.get("ideal_candidate") or [])),
        ("価値観", "／".join(p.get("values") or [])),
    ]
    return "応募先企業の公式サイトの整理：" + "、".join(f"{k}={v}" for k, v in parts if v)
