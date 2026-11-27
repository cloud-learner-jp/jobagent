"""
応募書類を Word（.docx）・PDF に書き出す

- 中身は仕上がった書類（documents.sections）だけ。根拠の参照IDは出さない（提出用）
- 先頭に表題・「◯年◯月◯日現在」・氏名（プロフィールに登録があれば）。自己PR＋志望動機には応募先も
- プロジェクトの見出しは箇条書き、それ以外（職務要約・自己PR など）は段落
- PDF の日本語フォントは、使う文字の分だけ PDF に埋め込む（どのビューア・どの PC でも同じに見える）。
  フォントは環境変数 PDF_FONT_PATH（TrueType の .ttf / .ttc）か、PC に入っている日本語フォントを探して使う。
  見つからなければ、閲覧ソフトの標準の日本語フォント（埋め込まない）に頼る（日本語フォントの無い環境では表示されない）
"""
from __future__ import annotations

import io
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import quote
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Document, Job, Profile
from app.services.documents import DOC_TITLES

JST = timezone(timedelta(hours=9))
PDF_FONT = "JobAgentJP"           # 埋め込むフォントに付ける名前
PDF_FALLBACK_FONT = "HeiseiKakuGo-W5"  # 埋め込めないときの標準フォント
# 探す日本語フォント（TrueType の輪郭を持つもの。reportlab は CFF 形式の .otf を埋め込めない）
PDF_FONT_CANDIDATES = (
    "C:/Windows/Fonts/BIZ-UDGothicR.ttc",   # BIZ UDゴシック（読みやすさ重視の書体）
    "C:/Windows/Fonts/YuGothM.ttc",         # 游ゴシック Medium
    "C:/Windows/Fonts/meiryo.ttc",
    "C:/Windows/Fonts/msgothic.ttc",
    "/usr/share/fonts/opentype/ipaexfont-gothic/ipaexg.ttf",  # Linux：apt の fonts-ipaexfont-gothic
    "/usr/share/fonts/truetype/ipaexfont-gothic/ipaexg.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",          # macOS
)
WORD_FONT = "游ゴシック"

# 書き出す書類の表題（画面の「職務経歴書（応募用）」の括弧は、提出物には付けない）
EXPORT_TITLES = {
    "pr_motivation": "自己PR・志望動機",
    "resume_apply": "職務経歴書",
    "resume_interview": "職務経歴書",
}


class ExportError(ValueError):
    """書き出せない書類（作成中・失敗など）"""


@dataclass
class ExportData:
    """書き出しに使う中身（DB から1回で読み、Word と PDF で共通に使う）"""

    doc_id: str
    kind: str
    title: str
    date_line: str
    name: Optional[str]
    applying_to: Optional[str]
    sections: list[dict]


def load(db: Session, doc_id: str, now: Optional[datetime] = None) -> ExportData:
    doc = db.get(Document, doc_id)
    if doc is None:
        raise ExportError(f"書類 {doc_id} は存在しません")
    if doc.status != "done":
        raise ExportError("仕上がっていない書類は書き出せません")
    profile = db.scalar(select(Profile).order_by(Profile.id))
    job = db.get(Job, doc.job_id) if doc.job_id else None
    applying_to = None
    if job is not None and doc.kind == "pr_motivation":
        applying_to = "　".join(x for x in (job.company, job.title) if x) or None
    d = (now or datetime.now(JST)).astimezone(JST)
    return ExportData(
        doc_id=doc.id, kind=doc.kind, title=EXPORT_TITLES[doc.kind],
        date_line=f"{d.year}年{d.month}月{d.day}日現在",
        name=((profile.name or "").strip() or None) if profile else None,
        applying_to=applying_to, sections=doc.sections or [],
    )


def filename(data: ExportData, ext: str) -> str:
    """ダウンロードのファイル名（例：D003_職務経歴書（面談用）.docx）"""
    return f"{data.doc_id}_{DOC_TITLES[data.kind]}.{ext}"


def content_disposition(name: str) -> str:
    """日本語のファイル名を、どのブラウザでも受け取れる形にする（RFC 5987）"""
    ascii_name = "document" + name[name.rfind("."):]
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"


# ------------------------------------------------------------
# Word（.docx）
# ------------------------------------------------------------
def to_docx(data: ExportData) -> bytes:
    from docx import Document as WordDocument
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt

    w = WordDocument()
    # 本文の文字：日本語のフォントは eastAsia にも指定しないと、Word が英字用のフォントで表示する
    normal = w.styles["Normal"]
    normal.font.name = WORD_FONT
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), WORD_FONT)

    def para(text: str, *, size: float = 10.5, bold: bool = False, align=None, style: Optional[str] = None):
        p = w.add_paragraph(style=style)
        run = p.add_run(text)
        run.font.size = Pt(size)
        run.bold = bold
        if align is not None:
            p.alignment = align
        return p

    para(data.title, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    para(data.date_line, size=9, align=WD_ALIGN_PARAGRAPH.RIGHT)
    if data.name:
        para(f"氏名　{data.name}", size=10.5, align=WD_ALIGN_PARAGRAPH.RIGHT)
    if data.applying_to:
        para(f"応募先：{data.applying_to}", size=10)

    for sec in data.sections:
        h = para(sec["heading"], size=12, bold=True)
        h.paragraph_format.space_before = Pt(12)
        _bottom_border(h, OxmlElement, qn)
        if sec.get("project"):
            for s in sec["sentences"]:
                para(s["text"], style="List Bullet")
        else:
            para("".join(s["text"] for s in sec["sentences"]))

    buf = io.BytesIO()
    w.save(buf)
    return buf.getvalue()


def _bottom_border(paragraph, OxmlElement, qn) -> None:
    """見出しの下に線を引く（python-docx に専用の機能が無いので、Word の XML を直接足す）"""
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in {"w:val": "single", "w:sz": "6", "w:space": "1", "w:color": "808080"}.items():
        bottom.set(qn(k), v)
    borders.append(bottom)
    p_pr.append(borders)


# ------------------------------------------------------------
# PDF
# ------------------------------------------------------------
def to_pdf(data: ExportData) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

    # wordWrap="CJK"：日本語を文字単位で折り返す（英語のように空白でしか折り返さないと、はみ出す）
    base = dict(fontName=pdf_font(), wordWrap="CJK")
    title = ParagraphStyle("title", fontSize=16, leading=22, alignment=TA_CENTER, spaceAfter=4 * mm, **base)
    meta = ParagraphStyle("meta", fontSize=9, leading=13, alignment=TA_RIGHT, **base)
    heading = ParagraphStyle("heading", fontSize=12, leading=17, spaceBefore=5 * mm, **base)
    body = ParagraphStyle("body", fontSize=10.5, leading=17, **base)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=4 * mm, firstLineIndent=-4 * mm)

    story = [Paragraph(escape(data.title), title), Paragraph(escape(data.date_line), meta)]
    if data.name:
        story.append(Paragraph(escape(f"氏名　{data.name}"), meta))
    if data.applying_to:
        story += [Spacer(1, 2 * mm), Paragraph(escape(f"応募先：{data.applying_to}"), body)]
    for sec in data.sections:
        story += [Paragraph(escape(sec["heading"]), heading),
                  HRFlowable(width="100%", thickness=0.6, color=colors.grey, spaceBefore=1, spaceAfter=2 * mm)]
        if sec.get("project"):
            story += [Paragraph(escape(f"・{s['text']}"), bullet) for s in sec["sentences"]]
        else:
            story.append(Paragraph(escape("".join(s["text"] for s in sec["sentences"])), body))

    buf = io.BytesIO()
    SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
        title=data.title, author=data.name or "",
    ).build(story)
    return buf.getvalue()


def pdf_font() -> str:
    """PDF に使う日本語フォントを登録して、その名前を返す（2回目からは登録済みのものを使う）"""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont

    registered = pdfmetrics.getRegisteredFontNames()
    if PDF_FONT in registered:
        return PDF_FONT
    paths = [os.getenv("PDF_FONT_PATH") or "", *PDF_FONT_CANDIDATES]
    for path in paths:
        if path and os.path.exists(path):
            try:
                # .ttc（複数の書体が1つのファイルに入っている）は、最初の書体を使う
                pdfmetrics.registerFont(TTFont(PDF_FONT, path, subfontIndex=0))
                return PDF_FONT
            except Exception:  # 形式が合わない（CFF の .otf など）なら次を試す
                continue
    if PDF_FALLBACK_FONT not in registered:
        pdfmetrics.registerFont(UnicodeCIDFont(PDF_FALLBACK_FONT))
    return PDF_FALLBACK_FONT
