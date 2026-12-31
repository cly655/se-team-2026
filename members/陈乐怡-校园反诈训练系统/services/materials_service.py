"""素材共创工坊：上传反诈素材/文案，自动提取文本、关键词与分类，审核后支持检索与素材包导出。"""
from __future__ import annotations

import io
import json
import os
import re
import uuid
import zipfile
from datetime import datetime
from xml.etree import ElementTree as ET

from services.intel_service import FRAUD_KEYWORDS, FRAUD_LABELS, LEXICON
from services.rag_assistant_service import STOP_TOKENS, tokenize

GENERAL_CATEGORY = "通用反诈"
MATERIAL_KINDS = {"image": "图片素材", "text": "文案素材", "doc": "文档素材"}
MATERIAL_GROUPS = ("海报", "素材", "文案", "文档")
IMAGE_EXTS = {"png", "jpg", "jpeg", "gif", "webp"}
TEXT_EXTS = {"txt", "md"}
DOC_EXTS = {"docx"}
ALLOWED_EXTS = IMAGE_EXTS | TEXT_EXTS | DOC_EXTS
MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_TEXT_LEN = 2000
MAX_TITLE_LEN = 60
MAX_KEYWORDS = 10
ALL_CATEGORIES = FRAUD_LABELS + [GENERAL_CATEGORY]

MIME_MAP = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
    "txt": "text/plain",
    "md": "text/markdown",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class MaterialError(Exception):
    """素材上传、审核与打包相关的业务异常。"""


def _image_info(data: bytes):
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 26:
        color_type = data[25]
        has_alpha = color_type in (4, 6) or b"tRNS" in data[:4096]
        return "png", int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"), has_alpha
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return "gif", int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little"), b"\x21\xf9\x04" in data
    if data[:2] == b"\xff\xd8":
        idx = 2
        while idx + 9 < len(data):
            if data[idx] != 0xFF:
                idx += 1
                continue
            marker = data[idx + 1]
            if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
                idx += 2
                continue
            if idx + 4 > len(data):
                break
            seg_len = int.from_bytes(data[idx + 2 : idx + 4], "big")
            if marker in (0xC0, 0xC1, 0xC2, 0xC3) and idx + 9 <= len(data):
                height = int.from_bytes(data[idx + 5 : idx + 7], "big")
                width = int.from_bytes(data[idx + 7 : idx + 9], "big")
                return "jpeg", width, height, False
            idx += 2 + seg_len
        return "jpeg", None, None, False
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        if data[12:16] == b"VP8X" and len(data) >= 30:
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
            has_alpha = bool(data[20] & 0x10)
            return "webp", width, height, has_alpha
        return "webp", None, None, False
    return None


def _extract_docx_text(data: bytes, limit: int = 5000) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            xml_bytes = archive.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
    except Exception as exc:  # noqa: BLE001 - 文件损坏或不是有效 docx
        raise MaterialError("无法解析该 Word 文档，请确认文件未损坏") from exc
    parts = []
    for element in root.iter():
        if element.tag.endswith("}t") and element.text:
            parts.append(element.text)
        elif element.tag.endswith("}p"):
            parts.append("\n")
    text = re.sub(r"\n{2,}", "\n", "".join(parts)).strip()
    return text[:limit]


def _extract_text_file(data: bytes, limit: int = 5000) -> str:
    return data.decode("utf-8-sig", errors="ignore").strip()[:limit]


def guess_category(text: str) -> str:
    lower = (text or "").lower()
    scores = {}
    for label, words in FRAUD_KEYWORDS.items():
        scores[label] = sum(lower.count(word.lower()) for word in words)
    best_label, best_score = max(scores.items(), key=lambda item: (item[1], item[0]))
    return best_label if best_score > 0 else GENERAL_CATEGORY


def extract_keywords(text: str, extra_tags: str = "", limit: int = MAX_KEYWORDS) -> list[str]:
    """结合反诈词表与字符 bigram 提取关键词，合并用户填写的标签。"""
    combined = f"{text or ''} {(extra_tags or '').replace('#', ' ').replace('、', ' ').replace(',', ' ')}".lower()
    scores: dict[str, float] = {}
    for word in LEXICON:
        if word.lower() in combined:
            scores[word] = scores.get(word, 0.0) + 3.0
    for token in tokenize(combined):
        if len(token) < 2 or token in STOP_TOKENS:
            continue
        if re.fullmatch(r"[a-z0-9]+", token) and len(token) < 3:
            continue
        scores[token] = scores.get(token, 0.0) + 1.0
    tags = []
    for raw in re.split(r"[,，、#\s]+", extra_tags or ""):
        raw = raw.strip()
        if raw and raw not in tags:
            tags.append(raw[:12])
    ranked = sorted(scores.items(), key=lambda item: (-item[1], -len(item[0]), item[0]))
    result = list(tags)
    for token, _score in ranked:
        if any(token in chosen or chosen in token for chosen in result):
            continue
        result.append(token)
        if len(result) >= limit:
            break
    return result[:limit]


def _row_to_dict(row) -> dict:
    item = dict(row)
    try:
        item["keywords"] = json.loads(item.get("keywords") or "[]")
    except (TypeError, ValueError):
        item["keywords"] = []
    try:
        item["meta"] = json.loads(item.get("meta_json") or "{}")
    except (TypeError, ValueError):
        item["meta"] = {}
    item["kind_label"] = MATERIAL_KINDS.get(item.get("kind"), "素材")
    item.setdefault("group_name", "文案")
    return item


def submit_material(
    db,
    uploader_id: int,
    title: str,
    content: str = "",
    tags: str = "",
    category: str = "",
    filename: str = "",
    file_bytes: bytes = b"",
    upload_dir: str = "",
    group_name: str = "",
) -> int:
    """提交文本或文件素材，自动提取文本/关键词/分类/分组，初始状态为待审核。"""
    title = (title or "").strip()
    content = (content or "").strip()
    category = (category or "").strip()
    tags = (tags or "").strip()
    filename = os.path.basename((filename or "").strip())
    if not title:
        raise MaterialError("素材标题不能为空")
    if len(title) > MAX_TITLE_LEN:
        raise MaterialError(f"素材标题不能超过 {MAX_TITLE_LEN} 个字")
    if len(content) > MAX_TEXT_LEN:
        raise MaterialError(f"文案内容不能超过 {MAX_TEXT_LEN} 字")
    has_file = bool(filename or file_bytes)
    if not has_file and not content:
        raise MaterialError("请上传素材文件或填写文案内容")
    if category and category not in ALL_CATEGORIES:
        raise MaterialError("素材分类不合法")
    group_name = (group_name or "").strip()
    if group_name and group_name not in MATERIAL_GROUPS:
        raise MaterialError("素材分组不合法")

    stored_name = ""
    original_name = ""
    ext = ""
    mime = None
    size = 0
    kind = "text"
    extracted = ""
    meta: dict = {}

    if has_file:
        if not filename:
            raise MaterialError("请上传有效的素材文件")
        if "." not in filename:
            raise MaterialError("仅支持图片（png/jpg/jpeg/gif/webp）、文本（txt/md）或 Word（docx）素材")
        ext = filename.rsplit(".", 1)[-1].lower()
        if ext not in ALLOWED_EXTS:
            raise MaterialError("仅支持图片（png/jpg/jpeg/gif/webp）、文本（txt/md）或 Word（docx）素材")
        if not file_bytes:
            raise MaterialError("上传的文件为空")
        if len(file_bytes) > MAX_FILE_SIZE:
            raise MaterialError("文件大小不能超过 5MB")
        original_name = filename[:120]
        mime = MIME_MAP.get(ext)
        size = len(file_bytes)
        if ext in IMAGE_EXTS:
            info = _image_info(file_bytes)
            if info is None:
                raise MaterialError("文件内容与扩展名不符，请上传真实的图片文件")
            detected, width, height, has_alpha = info
            expected = "jpeg" if ext in ("jpg", "jpeg") else ext
            if detected != expected:
                raise MaterialError("文件内容与扩展名不符，请上传真实的图片文件")
            kind = "image"
            meta = {"width": width, "height": height, "has_alpha": has_alpha}
        elif ext in TEXT_EXTS:
            kind = "text"
            extracted = _extract_text_file(file_bytes)
        else:
            kind = "doc"
            extracted = _extract_docx_text(file_bytes)

    combined_text = " ".join(part for part in (title, content, extracted, tags) if part)
    final_category = category or guess_category(combined_text)
    keywords = extract_keywords(combined_text, tags)
    if not group_name:
        if kind == "image":
            group_name = "素材" if meta.get("has_alpha") else "海报"
        elif kind == "doc":
            group_name = "文档"
        else:
            group_name = "文案"

    if has_file:
        os.makedirs(upload_dir, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}.{ext}"
        with open(os.path.join(upload_dir, stored_name), "wb") as fh:
            fh.write(file_bytes)

    cur = db.execute(
        "INSERT INTO materials (title, kind, group_name, category, content, filename, original_name, mime, size, "
        "extracted_text, keywords, meta_json, uploader_id, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')",
        (
            title,
            kind,
            group_name,
            final_category,
            content or None,
            stored_name or None,
            original_name or None,
            mime,
            size,
            extracted or None,
            json.dumps(keywords, ensure_ascii=False),
            json.dumps(meta, ensure_ascii=False),
            uploader_id,
        ),
    )
    db.commit()
    return cur.lastrowid


def get_material(db, material_id: int):
    row = db.execute(
        "SELECT m.*, u.real_name AS uploader_name FROM materials m "
        "LEFT JOIN users u ON u.id = m.uploader_id WHERE m.id = ?",
        (material_id,),
    ).fetchone()
    return _row_to_dict(row) if row else None


def list_materials(
    db,
    status: str | None = "approved",
    category: str = "",
    kind: str = "",
    tag: str = "",
    keyword: str = "",
    group_name: str = "",
) -> list[dict]:
    sql = (
        "SELECT m.*, u.real_name AS uploader_name FROM materials m "
        "LEFT JOIN users u ON u.id = m.uploader_id "
    )
    where, params = [], []
    if status:
        where.append("m.status = ?")
        params.append(status)
    if category:
        where.append("m.category = ?")
        params.append(category)
    if kind:
        where.append("m.kind = ?")
        params.append(kind)
    if group_name:
        where.append("m.group_name = ?")
        params.append(group_name)
    if where:
        sql += "WHERE " + " AND ".join(where) + " "
    sql += "ORDER BY m.id DESC"
    items = [_row_to_dict(row) for row in db.execute(sql, params).fetchall()]
    tag = (tag or "").strip().lower()
    keyword = (keyword or "").strip().lower()
    if tag:
        items = [item for item in items if any(str(k).lower() == tag for k in item["keywords"])]
    if keyword:
        def matches(item):
            haystack = " ".join(
                [
                    item.get("title") or "",
                    item.get("content") or "",
                    item.get("extracted_text") or "",
                    item.get("category") or "",
                    " ".join(str(k) for k in item["keywords"]),
                ]
            ).lower()
            return keyword in haystack
        items = [item for item in items if matches(item)]
    return items


def list_my_materials(db, user_id: int, limit: int = 20):
    rows = db.execute(
        "SELECT * FROM materials WHERE uploader_id = ? ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return [_row_to_dict(row) for row in rows]


def list_pending_materials(db):
    rows = db.execute(
        "SELECT m.*, u.real_name AS uploader_name FROM materials m "
        "LEFT JOIN users u ON u.id = m.uploader_id "
        "WHERE m.status = 'pending' ORDER BY m.id ASC"
    ).fetchall()
    return [_row_to_dict(row) for row in rows]


def review_material(
    db,
    material_id: int,
    reviewer_id: int,
    reviewer_role: str,
    decision: str,
    note: str = "",
) -> str:
    if reviewer_role not in ("teacher", "admin"):
        raise MaterialError("只有教师或管理员可以审核素材")
    if decision not in ("approve", "reject"):
        raise MaterialError("审核操作不合法")
    row = db.execute("SELECT * FROM materials WHERE id = ?", (material_id,)).fetchone()
    if row is None:
        raise MaterialError("素材不存在")
    if row["status"] != "pending":
        raise MaterialError("该素材已处理，无法重复审核")
    status = "approved" if decision == "approve" else "rejected"
    note = (note or "").strip()[:120]
    db.execute(
        "UPDATE materials SET status = ?, review_note = ?, reviewed_by = ?, "
        "reviewed_at = datetime('now', 'localtime') WHERE id = ?",
        (status, note, reviewer_id, material_id),
    )
    db.commit()
    return status


def material_file_path(material: dict, upload_dir: str) -> str:
    filename = material.get("filename") or ""
    if not filename:
        return ""
    safe_name = os.path.basename(filename)
    return os.path.join(upload_dir, safe_name)


def build_material_pack(
    db,
    upload_dir: str,
    category: str = "",
    tag: str = "",
    keyword: str = "",
    group_name: str = "",
) -> tuple[bytes, int]:
    """把已通过的筛选结果打包成 ZIP（含素材文件、清单与文案合集）。"""
    items = list_materials(
        db, status="approved", category=category, tag=tag, keyword=keyword, group_name=group_name
    )
    if not items:
        raise MaterialError("当前筛选条件下没有可打包的已通过素材")
    buffer = io.BytesIO()
    manifest = [
        "# 校园反诈素材包",
        "",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 筛选条件：分组={group_name or '全部'} / 分类={category or '全部'} / 标签={tag or '全部'} / 关键词={keyword or '全部'}",
        f"- 素材数量：{len(items)}",
        "",
    ]
    copy_lines = ["# 反诈文案合集", ""]
    added = 0
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in items:
            manifest.append(f"## [{item.get('group_name', '素材')} · {item['kind_label']}] {item['title']}")
            manifest.append(f"- 分类：{item['category']}")
            manifest.append(f"- 标签：{'、'.join(item['keywords']) or '—'}")
            manifest.append(f"- 上传者：{item.get('uploader_name') or '同学'}")
            text_body = (item.get("extracted_text") or item.get("content") or "").strip()
            if text_body:
                manifest.append(f"- 提取文本：{text_body[:300]}")
            path = material_file_path(item, upload_dir)
            if item.get("filename") and os.path.exists(path):
                arcname = f"files/{item['id']}_{os.path.basename(item.get('original_name') or item['filename'])}"
                archive.write(path, arcname)
                manifest.append(f"- 文件：{arcname}（{item.get('original_name') or ''}）")
                added += 1
            if text_body:
                copy_lines.append(f"【{item['title']}】")
                copy_lines.append(text_body)
                copy_lines.append("")
                added += 1
            manifest.append("")
        archive.writestr("manifest.md", "\n".join(manifest))
        archive.writestr("文案合集.txt", "\n".join(copy_lines))
    if added == 0:
        raise MaterialError("当前筛选条件下没有可打包的内容")
    return buffer.getvalue(), len(items)
