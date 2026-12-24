#!/usr/bin/env python3
"""Upload / update a project on VicroCode from the command line, and deploy it.

This script is the agent-facing entry point for the "智能部署" (agent deploy)
token. It talks to ``/api/agent-deploy/v1/*`` with a ``vco-wc-...`` token, so no
browser login is needed.

It keeps a local record file (``<project>/.vicrocode/deploy.json``) with the
token, project id and site, so later runs only need ``deploy --dir .``.

The record file MUST never be uploaded: the platform rejects it too, but this
script filters it out before building the request.

Only the Python standard library is used.

Usage::

    python scripts/vicrocode_deploy.py whoami   --dir . --token vco-wc-xxxx
    python scripts/vicrocode_deploy.py preflight --dir .
    python scripts/vicrocode_deploy.py deploy   --dir . --manifest manifest.json
    python scripts/vicrocode_deploy.py deploy   --dir . --title "AI 去水印工具"
    python scripts/vicrocode_deploy.py deploy   --dir . --id 1234   # 只升级 #1234
    python scripts/vicrocode_deploy.py deploy   --dir . --project-name my-tool   # 按项目名更新
    python scripts/vicrocode_deploy.py sync     --dir . --summary "改了什么" --files a.html,b.js
    python scripts/vicrocode_deploy.py log      --dir . --summary "只记一笔开发记录"
    python scripts/vicrocode_deploy.py screenshot --dir .    # auto screenshots
    python scripts/vicrocode_deploy.py run      --dir .      # start Python deploy
    python scripts/vicrocode_deploy.py status   --dir .      # deploy status
    python scripts/vicrocode_deploy.py stop     --dir .      # stop the app

Before uploading, the agent generates the project name, description, TDK, tags and the
screenshots itself (read the page, write the copy, capture desktop + mobile images) and
passes them in through the manifest and ``--screenshots a.png,b.png``. This script only
checks what is still missing and uploads it; ``--auto-metadata`` / ``--auto-screenshot``
are last-resort fallbacks for when the agent really cannot generate them.

A new project is saved as a draft by default. Updating an existing project keeps its
current publish status (the platform upgrades a draft when files are updated, and the
script reports that warning).

Every develop/upload action is also appended to the project-local dev log
(``<project>/.vicrocode/dev-log.md`` and ``.vicrocode/dev-log.jsonl``), which is
never uploaded.

Exit codes::

    0  success
    1  platform rejected the request (the error code is printed)
    2  usage / local environment problem (missing token, bad directory, ...)
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import html
import http.server
import json
import mimetypes
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

RECORD_DIR = ".vicrocode"
RECORD_FILE = "deploy.json"
RECORD_SCHEMA = "vicrocode.agent-deploy.v1"
MANIFEST_FILENAME = "vicrocode.project.json"
DEVLOG_FILE = "dev-log.md"
DEVLOG_JSONL = "dev-log.jsonl"
DEVLOG_MAX_FILES = 40

# Automatic metadata (mirrors backend/api/services/project_intake_service.derive_metadata limits)
META_TITLE_LIMIT = 100
META_DESCRIPTION_LIMIT = 300
META_KEYWORDS_LIMIT = 200
META_TAG_LIMIT = 5
META_FALLBACK_TAG = "在线工具"
META_TEXT_SCAN_LIMIT = 1500
HTML_ENTRY_CANDIDATES = ("index.html", "index.htm", "main.html", "home.html", "app.html")

# Automatic screenshots
SCREENSHOT_DIR = "screenshots"
SCREENSHOT_VIEWPORTS = (
    ("desktop", 1440, 900),
    ("tablet", 1024, 768),
    ("mobile", 390, 844),
)
MAX_SCREENSHOTS = 5
MIN_SCREENSHOT_BYTES = 2048
SCREENSHOT_TIMEOUT_SECONDS = 90
BROWSER_ENV_VARS = ("VICROCODE_BROWSER", "CHROME_PATH", "CHROMIUM_PATH", "EDGE_PATH")
BROWSER_CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/microsoft-edge",
    "/snap/bin/chromium",
)

SITE_BASES = {
    "cn": "https://www.vicoco.cn",
    "global": "https://www.vicrocode.com",
}
DEFAULT_SITE = "cn"
DEFAULT_TIMEOUT = 300
NETWORK_RETRIES = 3
LOG_TAIL_LINES = 100

# Mirrors backend/api/services/project_intake_service.py
IGNORED_DIR_PARTS = {
    ".vicrocode", ".git", ".hg", ".svn", ".idea", ".vscode", "node_modules",
    "__pycache__", ".venv", "venv", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    ".next", ".nuxt", "runtime", "sourdown", "logs", "log",
    ".vco-home", ".vco-tmp", ".cache", ".pytest_cache", ".nox", ".shots",
}
IGNORED_FILE_NAMES = {
    ".ds_store", "thumbs.db", "desktop.ini", ".npmrc", ".pypirc", ".netrc",
}
IGNORED_FILE_SUFFIXES = (".pyc", ".pyo", ".pyd", ".log")
SECRET_FILE_SUFFIXES = (".pem", ".key", ".pfx", ".p12", ".keystore", ".jks")
SECRET_FILE_PREFIXES = ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519")


def is_temp_probe_name(name: str) -> bool:
    """本机命令 / 智能体留下的临时脚本与冒烟文件（2026-12-19：不再让用户手写 --only 排除）。"""
    lower = str(name or "").lower()
    return (
        lower.startswith((".tmp_", ".probe_", ".probe-", ".verify_", ".check_", ".diag_", ".dump_"))
        or (lower.startswith((".chk-", ".now-", ".shot_")) and lower.endswith((".png", ".jpg", ".jpeg", ".webp", ".py")))
        or lower.startswith("_tmp_")
        or lower.startswith(".smoke-")
        or lower.startswith("_probe")
        or lower.startswith("probe_")
        or lower.startswith(".vco-")
    )

# 公域 / 鬼斧神工属于"提交上架审核"，不是即时生效；必须让智能体知道这是正常等待。
REVIEW_SUBMITTED_NOTICE = (
    "[发布状态] 已提交公域 / 鬼斧神工上架审核：管理员审核通过后其他用户才能看到。"
    "这是正常流程，不是上传失败，请等待审核结果（/project-manage 可查看审核状态），"
    "审核期间不要重复上传、也不要反复改写代码。"
)
DRAFT_NEXT_STEP_NOTICE = (
    "[发布状态] 新项目默认保存为草稿（不公开）。要提交到公域 / 鬼斧神工市场，"
    "可以让我加 --publish-status approved 再更新，或在 /project-manage 里自行发布；"
    "提交后需要管理员审核（状态显示「审核中」），审核通过后才会在公域 / 鬼斧神工展示。"
)
UNCHANGED_STATUS_NOTICE = "[发布状态] 更新不会改变项目原有的公开 / 私域设置。"


def review_was_submitted(data: dict | None, warnings: list | None = None) -> bool:
    """判断本次请求是否把项目提交进了公域 / 鬼斧神工上架审核队列。

    平台在提交后把 ``review_status`` 置为 ``pending``：审核期间项目不会立即出现在市场里，
    这是正常流程，必须让智能体知道要等待，而不是误判成上传失败。
    """
    payload = data if isinstance(data, dict) else {}
    if str(payload.get("review_status") or "").strip().lower() == "pending":
        return True
    items = warnings if warnings is not None else (payload.get("warnings") or [])
    return any("审核" in str(item) for item in items or [])

MAX_SINGLE_FILE_BYTES = 20 * 1024 * 1024
MAX_TOTAL_BYTES = 90 * 1024 * 1024


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def die(message: str, code: int = 2) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return code


def info(message: str) -> None:
    print(message)


def normalize_rel_path(raw: str) -> str:
    text = str(raw or "").replace("\\", "/").strip()
    if text.startswith("./"):
        text = text[2:]
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return ""
    if re.match(r"^[a-zA-Z]:", parts[0]):
        return ""
    return "/".join(parts)


def is_ignored(relative: str) -> bool:
    parts = [part.lower() for part in relative.split("/")]
    if any(part in IGNORED_DIR_PARTS for part in parts[:-1]):
        return True
    if parts[-1] in IGNORED_DIR_PARTS:
        return True
    name = parts[-1]
    if is_temp_probe_name(name):
        return True
    # pip 本地缓存（pip/cache、pip/http-v2 等）是运行期产物，不是项目内容
    normalized = "/".join(parts)
    if re.search(r"(^|/)pip(3)?/(cache|http|http-v\d+|wheels?)(/|$)", normalized):
        return True
    if name in IGNORED_FILE_NAMES:
        return True
    if name == ".env" or name.startswith(".env."):
        return True
    if name.endswith(SECRET_FILE_SUFFIXES):
        return True
    if any(name.startswith(prefix) for prefix in SECRET_FILE_PREFIXES):
        return True
    if name.endswith(IGNORED_FILE_SUFFIXES):
        return True
    return False


def ascii_filename(basename: str, index: int) -> str:
    """HTTP headers must stay ASCII; the real path travels in online_files_paths."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", basename).strip("._")
    if not cleaned:
        cleaned = f"file{index}"
    return cleaned[:120]


# ---------------------------------------------------------------------------
# record file
# ---------------------------------------------------------------------------

def record_path(project_dir: Path) -> Path:
    return project_dir / RECORD_DIR / RECORD_FILE


def read_json_file(path: Path) -> dict:
    """读取 JSON 文件（容忍 Windows 工具写出的 UTF-8 BOM）。"""
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig", errors="ignore"))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def load_record(project_dir: Path) -> dict:
    return read_json_file(record_path(project_dir))


def save_record(project_dir: Path, record: dict) -> Path:
    path = record_path(project_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def warn_if_not_gitignored(project_dir: Path) -> None:
    """The record file holds a token; remind the user to keep it out of git."""
    gitignore = project_dir / ".gitignore"
    if not (project_dir / ".git").is_dir() and not gitignore.is_file():
        return
    try:
        text = gitignore.read_text(encoding="utf-8", errors="ignore") if gitignore.is_file() else ""
    except OSError:
        text = ""
    if RECORD_DIR not in text:
        info(f"提示：建议把 {RECORD_DIR}/ 加入 .gitignore，避免令牌被提交到代码仓库。")


# ---------------------------------------------------------------------------
# project-local development log
# ---------------------------------------------------------------------------

def devlog_paths(project_dir: Path) -> tuple[Path, Path]:
    directory = project_dir / RECORD_DIR
    return directory / DEVLOG_FILE, directory / DEVLOG_JSONL


def split_list(raw: object) -> list[str]:
    """逗号 / 中文逗号 / 空白分隔的字符串转成去重后的列表。"""
    if raw in (None, ""):
        return []
    if isinstance(raw, (list, tuple)):
        items = [str(item) for item in raw]
    else:
        items = re.split(r"[,，\s]+", str(raw))
    result: list[str] = []
    for item in items:
        value = normalize_rel_path(item) or str(item).strip()
        if value and value not in result:
            result.append(value)
    return result


def append_dev_log(
    project_dir: Path,
    *,
    action: str,
    summary: str = "",
    files: list[str] | None = None,
    project_id: int = 0,
    run_url: str = "",
    result: str = "ok",
    detail: str = "",
) -> None:
    """把一次开发 / 修改 / 上传动作追加到项目目录内的开发记录。

    记录只写在 ``.vicrocode/`` 里（不会上传、不会随项目交付），用来回答
    「这个项目什么时候改过、改了什么、有没有传上去」。
    """
    markdown_path, jsonl_path = devlog_paths(project_dir)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S%z")
    file_list = [str(item) for item in (files or []) if str(item).strip()][:DEVLOG_MAX_FILES]
    entry = {
        "at": stamp,
        "action": action,
        "summary": summary,
        "project_id": int(project_id or 0),
        "run_url": run_url,
        "result": result,
        "files": file_list,
    }
    if detail:
        entry["detail"] = detail
    lines = [f"## {stamp} — {action} [{result}]"]
    if summary:
        lines.append(f"- 说明：{summary}")
    if entry["project_id"]:
        target = f"- 项目：#{entry['project_id']}"
        if run_url:
            target += f"  {run_url}"
        lines.append(target)
    elif run_url:
        lines.append(f"- 网址：{run_url}")
    if file_list:
        lines.append(f"- 涉及文件（{len(file_list)}）：" + "、".join(file_list))
    if detail:
        lines.append(f"- 备注：{detail}")
    lines.append("")
    try:
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        is_new = (not markdown_path.exists()) or markdown_path.stat().st_size == 0
        with markdown_path.open("a", encoding="utf-8") as handle:
            if is_new:
                handle.write("# WebCraft 开发与修改记录\n\n")
                handle.write(
                    "本文件由 scripts/vicrocode_deploy.py 自动追加，只保存在本地"
                    "（.vicrocode/ 不会上传、不会随项目交付）。\n\n"
                )
            handle.write("\n".join(lines) + "\n")
        with jsonl_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        info(f"[提示] 开发记录写入失败（不影响本次结果）：{exc}")


def parse_project_id(raw: object) -> int:
    """把 --id / manifest.project_id 之类的输入转成正整数，非法时直接报错退出。"""
    text = str(raw or "").strip().lstrip("#").strip()
    if not text:
        return 0
    if not text.isdigit():
        raise SystemExit(die(f"--id 必须是数字项目 ID，收到的是：{raw}"))
    value = int(text)
    return value if value > 0 else 0


# ---------------------------------------------------------------------------
# automatic project metadata (name / description / TDK / tags)
# ---------------------------------------------------------------------------

_HTML_DROP_RE = re.compile(r"(?is)<(script|style|noscript|template)\b[^>]*>.*?</\1>")
_HTML_TAG_RE = re.compile(r"(?s)<[^>]+>")
_HTML_META_RE = re.compile(r"(?is)<meta\b[^>]*>")
_HTML_ATTR_RE = re.compile(
    r"""(?is)([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))"""
)
_HTML_TITLE_RE = re.compile(r"(?is)<title[^>]*>(.*?)</title>")
_HTML_H1_RE = re.compile(r"(?is)<h1[^>]*>(.*?)</h1>")
_HTML_BODY_RE = re.compile(r"(?is)<body\b[^>]*>(.*?)</body>")
_HTML_BLOCK_BREAK_RE = re.compile(
    r"(?is)</(?:p|div|section|article|header|footer|li|ul|ol|h[1-6]|tr|td|th|table|main|nav|aside|figure)>|<br\s*/?>"
)
_WHITESPACE_RE = re.compile(r"\s+")
_INLINE_SPACE_RE = re.compile(r"[ \t\r\f\v\u00a0]+")
_BLANK_LINE_RE = re.compile(r"\n\s*\n+")
_SENTENCE_RE = re.compile(r"[。！？!?\n\r]+")
_PHRASE_RE = re.compile(
    r"""[\s,，、。.!！?？:：;；|/\\\-—_+=*&%$#@~`()（）\[\]【】<>《》"'\u201c\u201d\u2018\u2019]+"""
)
_HAS_WORD_RE = re.compile(r"[\u4e00-\u9fffA-Za-z]")

_KEYWORD_STOPWORDS = {
    "我们", "你们", "他们", "以及", "可以", "一个", "这个", "那个", "如果", "因为",
    "所以", "但是", "而且", "或者", "这里", "那里", "已经", "没有", "什么", "怎么",
    "如何", "进行", "通过", "需要", "点击", "查看", "更多", "详情", "欢迎",
    "支持", "提供", "使用", "包含", "显示", "选择", "下载", "上传", "生成",
    "the", "and", "for", "with", "that", "this", "you", "your", "are", "not", "can",
    "will", "from", "have", "has", "was", "were", "but", "all", "any", "our", "out",
    "get", "use", "more", "about", "click", "here", "http", "https", "www", "com",
    "div", "span", "class", "style", "script", "html", "body",
}


def _clean_meta_text(value: object, limit: int) -> str:
    if value is None:
        return ""
    text = str(value).replace("\u3000", " ")
    text = _WHITESPACE_RE.sub(" ", text).strip()
    if len(text) > limit:
        text = text[:limit].rstrip()
    return text


def _clean_multiline_text(value: object, limit: int) -> str:
    """保留段落换行（用于切句），但折叠行内多余空白。"""
    if value is None:
        return ""
    text = str(value).replace("\u3000", " ")
    text = _INLINE_SPACE_RE.sub(" ", text)
    text = _BLANK_LINE_RE.sub("\n", text)
    text = text.strip()
    if len(text) > limit:
        text = text[:limit]
    return text


def _phrase_score(value: str) -> int:
    """短语作为关键词的可读性打分：短而具体加分，像句子/残句减分。"""
    score = 0
    length = len(value)
    if 2 <= length <= 4:
        score += 2
    elif length <= 6:
        score += 1
    elif length > 8:
        score -= 2
    if value[:1] in ("把", "被", "在", "和", "的", "与", "及", "或", "对", "为", "用", "从", "给", "让"):
        score -= 1
    if value[-1:] in ("的", "了", "着", "过", "吗", "呢", "吧", "啊", "呀"):
        score -= 2
    if re.search(r"[，,。.；;]", value):
        score -= 2
    return score


def _normalize_tags(value: object) -> list[str]:
    if isinstance(value, (list, tuple)):
        raw_items = [str(item) for item in value]
    elif isinstance(value, str):
        raw_items = re.split(r"[,，、;；\s]+", value)
    else:
        raw_items = []
    items: list[str] = []
    for item in raw_items:
        text = _clean_meta_text(item, 24)
        if text and text not in items:
            items.append(text)
    return items[:META_TAG_LIMIT]


def read_entry_html(project_dir: Path, manifest: dict | None = None) -> tuple[Path | None, str]:
    """定位项目入口 HTML（优先 manifest.pageindex，其次常见首页名）。"""
    candidates: list[str] = []
    if isinstance(manifest, dict):
        declared = normalize_rel_path(manifest.get("pageindex") or manifest.get("home_page_file") or "")
        if declared:
            candidates.append(declared)
    candidates.extend(HTML_ENTRY_CANDIDATES)
    for relative in candidates:
        path = project_dir / relative
        if path.is_file():
            try:
                return path, path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
    try:
        for entry in sorted(project_dir.iterdir()):
            if entry.is_file() and entry.suffix.lower() in {".html", ".htm"}:
                return entry, entry.read_text(encoding="utf-8", errors="replace")
    except OSError:
        pass
    return None, ""


def _meta_attr(attributes: str, *names: str) -> str:
    values: dict[str, str] = {}
    for match in _HTML_ATTR_RE.finditer(attributes):
        key = match.group(1).lower()
        value = match.group(2) or match.group(3) or match.group(4) or ""
        values.setdefault(key, value)
    for name in names:
        value = values.get(name.lower(), "")
        if value:
            return html.unescape(value).strip()
    return ""


def extract_page_meta(raw_html: str) -> dict:
    """从入口 HTML 抽出 title / description / keywords / h1 / 可见文本。"""
    meta = {"title": "", "description": "", "keywords": "", "h1": "", "text": ""}
    if not raw_html:
        return meta
    title_match = _HTML_TITLE_RE.search(raw_html)
    if title_match:
        meta["title"] = _clean_meta_text(html.unescape(_HTML_TAG_RE.sub(" ", title_match.group(1))), META_TITLE_LIMIT)
    h1_match = _HTML_H1_RE.search(raw_html)
    if h1_match:
        meta["h1"] = _clean_meta_text(html.unescape(_HTML_TAG_RE.sub(" ", h1_match.group(1))), META_TITLE_LIMIT)
    for tag in _HTML_META_RE.finditer(raw_html):
        attributes = tag.group(0)
        name = _meta_attr(attributes, "name", "property", "itemprop").lower()
        if name in {"description", "og:description"} and not meta["description"]:
            meta["description"] = _clean_meta_text(_meta_attr(attributes, "content"), META_DESCRIPTION_LIMIT)
        elif name == "keywords" and not meta["keywords"]:
            meta["keywords"] = _clean_meta_text(_meta_attr(attributes, "content"), META_KEYWORDS_LIMIT)
    body_match = _HTML_BODY_RE.search(raw_html)
    body_html = body_match.group(1) if body_match else raw_html
    text = _HTML_DROP_RE.sub(" ", body_html)
    text = _HTML_BLOCK_BREAK_RE.sub("\n", text)
    text = _HTML_TAG_RE.sub(" ", text)
    meta["text"] = _clean_multiline_text(html.unescape(text), META_TEXT_SCAN_LIMIT)
    return meta


def extract_keywords(*texts: str, limit: int = 12) -> list[str]:
    """按来源权重 + 可读性打分挑选中英关键词候选（纯标准库）。"""
    counts: dict[str, int] = {}
    order: list[str] = []
    for index, raw_text in enumerate(texts):
        weight = max(1, 6 - index)
        for phrase in _PHRASE_RE.split(str(raw_text or "")):
            value = phrase.strip()
            if len(value) < 2 or len(value) > 8:
                continue
            if value.isdigit() or not _HAS_WORD_RE.search(value):
                continue
            if value.lower() in _KEYWORD_STOPWORDS:
                continue
            if value not in counts:
                counts[value] = 0
                order.append(value)
            counts[value] += weight
    ranked = sorted(
        counts.items(),
        key=lambda item: (-item[1], -_phrase_score(item[0]), len(item[0]), order.index(item[0])),
    )
    return [item[0] for item in ranked[:limit]]


def _pick_tags(candidates: list[str], limit: int = META_TAG_LIMIT) -> list[str]:
    tags: list[str] = []
    for item in candidates:
        value = item.strip()
        if not value:
            continue
        if any(value == existing or value in existing or existing in value for existing in tags):
            continue
        tags.append(value)
        if len(tags) >= limit:
            break
    return tags


def _compose_description(title: str, page: dict) -> str:
    head = str(page.get("h1") or "").strip() or title
    sentences = [item.strip() for item in _SENTENCE_RE.split(str(page.get("text") or "")) if item.strip()]
    lead = ""
    for sentence in sentences:
        if sentence in {head, title}:
            continue
        if head and sentence.startswith(head):
            sentence = sentence[len(head):].strip(" ：:，,-、")
        if sentence and sentence not in {head, title}:
            lead = sentence
            break
    if lead and lead != head:
        text = f"{head}：{lead}" if len(head) <= 30 else lead
    else:
        text = head or lead
    if not text:
        text = f"{title}：打开即可在线使用"
    return _clean_meta_text(text, META_DESCRIPTION_LIMIT)


def derive_project_metadata(project_dir: Path, manifest: dict | None = None) -> dict:
    """自动生成项目名 / 描述 / TDK / 标签。

    优先级与平台一致：manifest 显式填写 → 页面 meta → 本地推导兜底。
    返回的 6 个字段可直接写回 manifest 后上传。
    """
    manifest = manifest if isinstance(manifest, dict) else {}
    _entry_path, raw_html = read_entry_html(project_dir, manifest)
    page = extract_page_meta(raw_html)
    directory_name = normalize_rel_path(manifest.get("directory_name") or "") or project_dir.name

    title = (
        _clean_meta_text(manifest.get("title"), META_TITLE_LIMIT)
        or _clean_meta_text(page.get("title"), META_TITLE_LIMIT)
        or _clean_meta_text(page.get("h1"), META_TITLE_LIMIT)
        or directory_name
    )
    description = (
        _clean_meta_text(manifest.get("description"), META_DESCRIPTION_LIMIT)
        or _clean_meta_text(page.get("description"), META_DESCRIPTION_LIMIT)
        or _compose_description(title, page)
    )

    candidates = extract_keywords(
        manifest.get("seo_keywords") or "",
        page.get("keywords") or "",
        page.get("h1") or "",
        title,
        description,
        page.get("text") or "",
        limit=16,
    )
    tags = _normalize_tags(manifest.get("tags")) or _pick_tags(candidates)
    if not tags:
        tags = [META_FALLBACK_TAG]

    seo_title = _clean_meta_text(manifest.get("seo_title"), META_TITLE_LIMIT) or title
    seo_description = _clean_meta_text(manifest.get("seo_description"), META_DESCRIPTION_LIMIT) or description
    keyword_items = tags + [item for item in candidates if item not in tags]
    seo_keywords = _clean_meta_text(manifest.get("seo_keywords"), META_KEYWORDS_LIMIT) or _clean_meta_text(
        ",".join(keyword_items[:10]),
        META_KEYWORDS_LIMIT,
    )
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "seo_title": seo_title,
        "seo_description": seo_description,
        "seo_keywords": seo_keywords,
    }


# ---------------------------------------------------------------------------
# agent-provided metadata checks
# ---------------------------------------------------------------------------

AGENT_METADATA_FIELDS = ("title", "description", "tags", "seo_title", "seo_description", "seo_keywords")


def _missing_agent_metadata(manifest: dict) -> list[str]:
    """返回智能体还没提供的元数据字段。

    正常情况下这些字段由智能体读页面后自己写好再上传；脚本只在
    ``--auto-metadata`` 时才用本地推导兜底。
    """
    missing: list[str] = []
    for field in AGENT_METADATA_FIELDS:
        value = manifest.get(field)
        if isinstance(value, (list, tuple)):
            if not value:
                missing.append(field)
        elif not str(value or "").strip():
            missing.append(field)
    return missing


# ---------------------------------------------------------------------------
# screenshots (captured on demand — the agent decides when to use them)
# ---------------------------------------------------------------------------

def find_browser(explicit: str = "") -> str:
    """定位可用的 Chromium 内核浏览器（Chrome / Edge / Chromium）。"""
    candidates = [explicit]
    candidates.extend(os.environ.get(name, "") for name in BROWSER_ENV_VARS)
    candidates.extend(BROWSER_CANDIDATES)
    for candidate in candidates:
        value = str(candidate or "").strip().strip('"')
        if value and Path(value).is_file():
            return value
    for name in ("msedge", "google-chrome", "google-chrome-stable", "chrome", "chromium", "chromium-browser", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            return found
    return ""


def _serve_directory(directory: Path):
    """临时静态服务器：让截图走 http://127.0.0.1，行为更接近真实同源环境。"""
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _capture_one(browser: str, url: str, target: Path, width: int, height: int) -> tuple[bool, str]:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        try:
            target.unlink()
        except OSError:
            pass
    tail_args = [
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--mute-audio",
        "--force-device-scale-factor=1",
        f"--window-size={width},{height}",
        "--virtual-time-budget=8000",
        f"--screenshot={target}",
        url,
    ]
    errors: list[str] = []
    for headless_flag in ("--headless=new", "--headless"):
        args = [browser, headless_flag] + tail_args
        try:
            completed = subprocess.run(
                args,
                capture_output=True,
                timeout=SCREENSHOT_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(str(exc))
            continue
        if target.is_file() and target.stat().st_size >= MIN_SCREENSHOT_BYTES:
            return True, ""
        detail = (completed.stderr or b"").decode("utf-8", errors="replace").strip()
        errors.append(detail[:200] or f"退出码 {completed.returncode}")
    return False, "；".join(item for item in errors if item)[:300]


def _reusable_screenshots(target_dir: Path, project_dir: Path) -> list[Path]:
    """截图比源码新时直接复用，避免每次上传都重截一遍。"""
    shots = [target_dir / f"{name}.png" for name, _width, _height in SCREENSHOT_VIEWPORTS]
    for path in shots:
        if not path.is_file() or path.stat().st_size < MIN_SCREENSHOT_BYTES:
            return []
    oldest_shot = min(path.stat().st_mtime for path in shots)
    source_suffixes = {".html", ".htm", ".css", ".js", ".jsx", ".ts", ".tsx", ".json"}
    newest_source = 0.0
    for current, dirs, names in os.walk(project_dir):
        dirs[:] = [name for name in dirs if name.lower() not in IGNORED_DIR_PARTS]
        for name in names:
            if Path(name).suffix.lower() not in source_suffixes:
                continue
            try:
                newest_source = max(newest_source, (Path(current) / name).stat().st_mtime)
            except OSError:
                continue
    if newest_source and newest_source > oldest_shot:
        return []
    return shots


def generate_screenshots(
    project_dir: Path,
    manifest: dict | None = None,
    *,
    url: str = "",
    browser: str = "",
    out_dir: Path | None = None,
    force: bool = False,
) -> tuple[list[Path], str]:
    """自动生成 3 张不同尺寸的截图（桌面 / 平板 / 手机）。

    返回 (截图列表, 说明文本)。失败不抛异常，调用方决定是否继续上传。
    """
    target_dir = out_dir or (project_dir / RECORD_DIR / SCREENSHOT_DIR)
    if not url and out_dir is None and not force:
        fresh = _reusable_screenshots(target_dir, project_dir)
        if fresh:
            return fresh, (
                f"复用已有 {len(fresh)} 张截图（源码未更新；如需重截请加 --force 或删除 "
                f"{RECORD_DIR}/{SCREENSHOT_DIR}/）"
            )
    browser_path = find_browser(browser)
    if not browser_path:
        return [], (
            "未找到 Chrome / Edge 浏览器，已跳过自动截图"
            "（可用 --browser 指定浏览器路径，或用 --screenshots 自己提供图片）"
        )

    server = None
    try:
        if url:
            target_url = url
        else:
            entry_path, _raw_html = read_entry_html(project_dir, manifest or {})
            root = entry_path.parent if entry_path is not None else project_dir
            server = _serve_directory(root)
            port = server.server_address[1]
            relative = entry_path.name if entry_path is not None else ""
            target_url = f"http://127.0.0.1:{port}/{relative}"
        shots: list[Path] = []
        failures: list[str] = []
        for name, width, height in SCREENSHOT_VIEWPORTS:
            target = target_dir / f"{name}.png"
            ok, reason = _capture_one(browser_path, target_url, target, width, height)
            if ok:
                shots.append(target)
            else:
                failures.append(f"{name}: {reason or '截图失败'}")
        if not shots:
            return [], "自动截图失败：" + "；".join(failures)[:300]
        note = f"已自动生成 {len(shots)} 张截图（{target_url}）"
        if failures:
            note += "；部分尺寸失败：" + "；".join(failures)[:200]
        return shots, note
    finally:
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# local manifest
# ---------------------------------------------------------------------------

def read_project_manifest(project_dir: Path) -> dict:
    """Read vicrocode.project.json (runtime data declaration)."""
    return read_json_file(project_dir / MANIFEST_FILENAME)


def declared_runtime_data(manifest: dict) -> list[str]:
    if not isinstance(manifest, dict):
        return []
    storage = manifest.get("storage")
    raw = None
    if isinstance(storage, dict):
        raw = storage.get("paths") or storage.get("runtime_data")
    if raw is None:
        raw = (
            manifest.get("runtime_data")
            or manifest.get("dynamic_data_paths")
            or manifest.get("data_paths")
            or []
        )
    if not isinstance(raw, list):
        return []
    result = []
    for item in raw:
        value = item if isinstance(item, str) else (item or {}).get("path", "")
        path = normalize_rel_path(value)
        if path and path not in result:
            result.append(path)
    return result


# ---------------------------------------------------------------------------
# file scan
# ---------------------------------------------------------------------------

def referenced_local_assets(project_dir: Path) -> list[str]:
    """页面里通过相对路径引用的本地资源（src/href），用于检查有没有漏传。"""
    found: list[str] = []
    for html in sorted(project_dir.glob("*.html")) + sorted(project_dir.glob("*.htm")):
        try:
            text = html.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for raw in re.findall(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", text, re.IGNORECASE):
            value = str(raw or "").strip()
            if not value or value.startswith(("#", "data:", "mailto:", "javascript:", "//")):
                continue
            if re.match(r"^[a-z][a-z0-9+.-]*:", value, re.IGNORECASE):
                continue  # 外部 http(s) / 协议链接
            rel = normalize_rel_path(value.split("#", 1)[0].split("?", 1)[0])
            if rel and rel not in found:
                found.append(rel)
    return found


def ensure_referenced_assets(
    project_dir: Path,
    files: list[tuple[str, Path]],
    explicit: list[str] | None = None,
) -> tuple[list[tuple[str, Path]], list[str]]:
    """自动补全页面相对引用但漏传的本地文件（2026-12-19）。

    用户实测：AI 用 --only 手写文件清单时漏了 assets/vco-theme.css，
    线上页面样式丢失、又反复排查几十步。这里在收集完成后自动把漏掉的本地引用补进来，
    同时列出不存在但被页面引用的文件提醒。
    """
    missing: list[str] = []
    existing = {relative for relative, _ in files}
    for rel in referenced_local_assets(project_dir):
        if rel in existing:
            continue
        target = project_dir / rel
        if not target.is_file():
            # 只在明确是本地静态页的常规资源时提醒；路由 / 动态相对 URL 忽略
            if re.search(r"\.(css|js|mjs|svg|png|jpe?g|gif|webp|ico|webmanifest|json|woff2?|ttf|mp4|webm)$", rel, re.IGNORECASE):
                missing.append(rel)
            continue
        if is_ignored(rel):
            continue
        files.append((rel, target))
        explicit and explicit.append(rel)
    files.sort(key=lambda item: item[0])
    return files, missing


def static_page_package(files: list[tuple[str, Path]]) -> bool:
    names = {name.lower() for name, _ in files}
    return "index.html" in names and not any(name.endswith(".py") for name in names)


def filter_static_helpers(files, skipped, manifest=None):
    """Only omit development Python from an index-only site. Never strip a backend."""
    scripts = [name for name, _ in files if name.lower().endswith(".py")]
    if not scripts or not any(name.lower() == "index.html" for name, _ in files):
        return files, skipped
    python = (manifest or {}).get("python")
    if isinstance(python, dict) and (python.get("entry_file") or python.get("auto_deploy")):
        return files, skipped
    if any(Path(name).name.lower() in {"app.py", "main.py", "run.py", "server.py", "wsgi.py",
                                      "asgi.py", "manage.py", "index.py"} for name in scripts):
        return files, skipped
    if not all(name.lower().startswith(("tools/", "tests/", "scripts/", "_vco_tools/")) for name in scripts):
        return files, skipped
    if any(Path(name).name.lower() in ("requirements.txt", "pyproject.toml") for name, _ in files):
        return files, skipped
    return [(name, path) for name, path in files if name not in scripts], skipped + scripts


def collect_files(project_dir: Path, explicit: list[str] | None = None, manifest=None) -> tuple[list[tuple[str, Path]], list[str]]:
    """Return (files, skipped) where files is [(relative, absolute)]."""
    files: list[tuple[str, Path]] = []
    skipped: list[str] = []
    if explicit:
        for raw in explicit:
            relative = normalize_rel_path(raw)
            if not relative or is_ignored(relative):
                skipped.append(raw)
                continue
            absolute = project_dir / relative
            if absolute.is_file():
                files.append((relative, absolute))
            else:
                skipped.append(f"{raw} (不存在)")
        return filter_static_helpers(sorted(files, key=lambda item: item[0]), skipped, manifest)

    for current, dirs, names in os.walk(project_dir):
        dirs[:] = [name for name in dirs if name.lower() not in IGNORED_DIR_PARTS]
        current_path = Path(current)
        for name in sorted(names):
            absolute = current_path / name
            relative = normalize_rel_path(str(absolute.relative_to(project_dir).as_posix()))
            if not relative:
                continue
            if is_ignored(relative):
                skipped.append(relative)
                continue
            files.append((relative, absolute))
    return filter_static_helpers(sorted(files, key=lambda item: item[0]), skipped, manifest)


def collect_publish_package(project_dir, args, manifest):
    """预检和实际上传共用最终文件清单，避免 --only 或页面补资源重新带入辅助脚本。"""
    files, skipped = collect_files(project_dir, args.only, manifest)
    files = _drop_manifest_file(files, args, project_dir)
    files, missing = ensure_referenced_assets(project_dir, files, args.only)
    files, skipped = filter_static_helpers(files, skipped, manifest)
    declared = [p.casefold().rstrip('/') for p in declared_runtime_data(manifest or {})]
    safe = []
    for name, path in files:
        key = name.casefold()
        if (is_ignored(name) or not path.resolve().is_relative_to(project_dir.resolve()) or path.is_symlink()
                or key.split('/')[0] in ('data', 'user_data', 'userdata', 'uploads', 'backups', 'sessions')
                or re.search(r'\.(db|sqlite3?|db3)(-wal|-shm|-journal)?$|(?:^|/)(admin-init\.txt|secret_key|ledger_token|license_api\.json|credentials\.json)$', key)
                or any(key == p or key.startswith(p + '/') for p in declared)):
            skipped.append(name)
            continue
        if path.suffix.lower() in ('.js', '.ts', '.py', '.json', '.toml', '.yaml', '.yml', '.html', '.ini', '.env', '.md'):
            if re.search(rb'(?:vco-wc-|sk-(?:proj-)?)[a-zA-Z0-9_-]{24,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----', path.read_bytes()):
                raise ValueError(f'检测到可能的明文密钥，已停止上传，请先移除：{name}')
        safe.append((name, path))
    return safe, skipped, missing


def package_hash(files: list[tuple[str, Path]]) -> str:
    digest = hashlib.sha256()
    for relative, absolute in files:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        try:
            with absolute.open("rb") as handle:
                while True:
                    chunk = handle.read(1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk)
        except OSError:
            digest.update(b"<unreadable>")
        digest.update(b"\n")
    return f"sha256:{digest.hexdigest()}"


def stamp_asset_versions(files: list[tuple[str, Path]]) -> list[tuple[str, Path, bytes | None]]:
    """按文件内容给 HTML 里的本地 css/js 引用加版本号（上传时的字节，不写回本地）。

    线上 /p/ 的静态资源经 302 跳到 data.vicoco.cn（CDN 缓存 7 天），文件名又不变，
    所以重新发布后浏览器仍拿旧 style.css —— 用户看到「传了但没生效」。
    这里把引用改写成 ?v=<内容摘要前 10 位>：内容没变地址不变（继续命中缓存），
    内容一变地址立刻变（绕过 7 天缓存）。"""
    digest_of: dict[str, str] = {}
    for relative, absolute in files:
        if not relative.lower().endswith((".css", ".js")):
            continue
        try:
            digest_of[relative] = hashlib.sha256(absolute.read_bytes()).hexdigest()[:10]
        except OSError:
            continue
    result: list[tuple[str, Path, bytes | None]] = []
    for relative, absolute in files:
        content: bytes | None = None
        if digest_of and relative.lower().endswith((".html", ".htm")):
            try:
                raw = absolute.read_bytes()
                text = raw.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                raw, text = b"", ""
            if text:

                def _version(match: re.Match) -> str:
                    head, attr, quote, path = match.group(1), match.group(2), match.group(3), match.group(4)
                    rel = normalize_rel_path(path.split("?", 1)[0].split("#", 1)[0])
                    stamp = digest_of.get(rel)
                    if not stamp or re.search(r"[?&]v=", path):
                        return match.group(0)
                    sep = "&" if "?" in path else "?"
                    return f"{head}{attr}={quote}{path}{sep}v={stamp}{quote}"

                updated = re.sub(
                    r"""(<(?:link|script)\b[^>]*?)((?:href|src))=(['"])([^'"]+)\3""",
                    _version,
                    text,
                    flags=re.IGNORECASE,
                )
                if updated != text:
                    content = updated.encode("utf-8")
        result.append((relative, absolute, content))
    return result


def check_sizes(files: list[tuple[str, Path]]) -> list[str]:
    problems: list[str] = []
    total = 0
    for relative, absolute in files:
        try:
            size = absolute.stat().st_size
        except OSError:
            continue
        total += size
        if size > MAX_SINGLE_FILE_BYTES:
            problems.append(f"{relative} 单文件超过 20MB，请改用外部资源或不放入该项目")
    if total > MAX_TOTAL_BYTES:
        problems.append(f"项目总大小 {total / 1048576:.1f}MB 超过 90MB，请精简后再上传")
    return problems


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def encode_multipart(
    fields: list[tuple[str, str]],
    files: list[tuple[str, str, bytes]],
) -> tuple[bytes, str]:
    """Build a multipart/form-data body with only the standard library."""
    boundary = f"----VicroCodeAgent{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for name, value in fields:
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        parts.append(str(value).encode("utf-8"))
        parts.append(b"\r\n")
    for name, filename, content in files:
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(
            f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        parts.append(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
        parts.append(content)
        parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def http_call(
    *,
    base_url: str,
    path: str,
    token: str,
    method: str = "POST",
    fields: list[tuple[str, str]] | None = None,
    files: list[tuple[str, str, bytes]] | None = None,
    json_body: dict | None = None,
    idempotency_key: str = "",
    timeout: int = DEFAULT_TIMEOUT,
) -> tuple[int, dict]:
    url = f"{base_url.rstrip('/')}{path}"
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "VicroCode-WebCraft-Deploy/1.0",
    }
    data = None
    if json_body is not None:
        data = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif files is not None:
        data, content_type = encode_multipart(fields or [], files)
        headers["Content-Type"] = content_type
    elif fields:
        data = urllib.parse.urlencode(fields).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if idempotency_key:
        headers["X-Idempotency-Key"] = idempotency_key[:64]

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    last_error: Exception | None = None
    for attempt in range(1, NETWORK_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
                return response.status, _safe_json(body)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            return exc.code, _safe_json(body)
        except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as exc:
            last_error = exc
            if attempt < NETWORK_RETRIES:
                time.sleep(2 * attempt)
                continue
    raise RuntimeError(f"网络请求失败（已重试 {NETWORK_RETRIES} 次）：{last_error}")


def _safe_json(body: str) -> dict:
    try:
        payload = json.loads(body) if body else {}
    except ValueError:
        return {"status": "error", "code": "INVALID_RESPONSE", "message": (body or "")[:500]}
    return payload if isinstance(payload, dict) else {"status": "error", "code": "INVALID_RESPONSE", "message": str(payload)[:500]}


# ---------------------------------------------------------------------------
# config resolution
# ---------------------------------------------------------------------------

def resolve_config(args) -> tuple[str, str, dict]:
    """Return (token, base_url, record)."""
    project_dir = Path(args.dir).expanduser().resolve()
    record = load_record(project_dir)
    token = (
        str(getattr(args, "token", "") or "").strip()
        or os.environ.get("VICROCODE_DEPLOY_TOKEN", "").strip()
        or str(record.get("token") or "").strip()
    )
    site = (
        str(getattr(args, "site", "") or "").strip().lower()
        or os.environ.get("VICROCODE_SITE", "").strip().lower()
        or str(record.get("site") or "").strip().lower()
        or DEFAULT_SITE
    )
    base_url = str(getattr(args, "site_base", "") or "").strip().rstrip("/")
    if not base_url:
        base_url = str(record.get("site_base") or "").strip().rstrip("/")
    if not base_url:
        base_url = SITE_BASES.get(site, SITE_BASES[DEFAULT_SITE])
    return token, base_url, record


def build_manifest(args, project_dir: Path, record: dict) -> dict:
    manifest: dict = {}
    manifest_path = str(getattr(args, "manifest", "") or "").strip()
    if manifest_path:
        path = Path(manifest_path)
        if not path.is_absolute():
            path = project_dir / path
        if not path.is_file():
            raise SystemExit(die(f"manifest 文件不存在：{path}"))
        loaded = read_json_file(path)
        if not loaded:
            raise SystemExit(die(f"manifest 为空或不是合法 JSON 对象：{path}"))
        manifest.update(loaded)

    for field, attr in (
        ("title", "title"),
        ("description", "description"),
        ("publish_status", "publish_status"),
        ("directory_name", "directory_name"),
        ("pageindex", "pageindex"),
        ("version", "version"),
        ("version_note", "version_note"),
    ):
        value = str(getattr(args, attr, "") or "").strip()
        if value:
            manifest[field] = value
    tags = str(getattr(args, "tags", "") or "").strip()
    if tags:
        manifest["tags"] = [item.strip() for item in re.split(r"[,，]", tags) if item.strip()]

    if record.get("project_id") and not manifest.get("project_id"):
        manifest["project_id"] = record["project_id"]
    if record.get("directory_name") and not manifest.get("directory_name"):
        manifest["directory_name"] = record["directory_name"]
    if record.get("site") and not manifest.get("site"):
        manifest["site"] = record["site"]

    # --project-name：按老项目名（项目目录名）更新，优先级高于记录里的目录名。
    project_name = str(getattr(args, "project_name", "") or "").strip()
    if project_name:
        manifest["directory_name"] = project_name

    # --id 优先级最高：明确指定「升级哪个应用」时，只更新该项目，绝不新建。
    explicit_id = parse_project_id(getattr(args, "project_id", ""))
    if explicit_id:
        previous = manifest.get("project_id")
        if previous not in (None, "", explicit_id, str(explicit_id)):
            info(f"[提示] --id {explicit_id} 覆盖了记录里的项目 #{previous}，本次只升级 #{explicit_id}。")
        manifest["project_id"] = explicit_id

    project_manifest = read_project_manifest(project_dir)
    declared = declared_runtime_data(project_manifest)
    if declared and not manifest.get("dynamic_data_paths"):
        manifest["dynamic_data_paths"] = declared
    return manifest


def site_base_for_manifest(manifest: dict, fallback: str) -> str:
    site = str(manifest.get("site") or "").strip().lower()
    if site in SITE_BASES:
        return SITE_BASES[site]
    return fallback


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

def command_whoami(args) -> int:
    token, base_url, _record = resolve_config(args)
    if not token:
        return die("缺少智能部署令牌：请用 --token vco-wc-xxx 或设置 VICROCODE_DEPLOY_TOKEN")
    status, payload = http_call(base_url=base_url, path="/api/agent-deploy/v1/whoami/", token=token, method="GET")
    if status >= 400 or payload.get("status") != "ok":
        return die(payload.get("message") or f"令牌校验失败（HTTP {status}）", 1)
    data = payload.get("data") or {}
    info(f"令牌可用：{data.get('username')} / {data.get('key_name')} / 剩余额度 "
         f"{data.get('daily_request_limit')} - {data.get('today_request_count')}")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def command_preflight(args) -> int:
    token, base_url, record = resolve_config(args)
    project_dir = Path(args.dir).expanduser().resolve()
    if not project_dir.is_dir():
        return die(f"目录不存在：{project_dir}")

    manifest = build_manifest(args, project_dir, record)
    missing_metadata = _missing_agent_metadata(manifest)
    derived_metadata: dict = {}
    if missing_metadata and getattr(args, "auto_metadata", False):
        derived_metadata = derive_project_metadata(project_dir, manifest)
        for key, value in derived_metadata.items():
            if not manifest.get(key):
                manifest[key] = value
        missing_metadata = _missing_agent_metadata(manifest)
    files, skipped, missing_assets = collect_publish_package(project_dir, args, manifest)
    local_kind = "static" if static_page_package(files) else "python" if any(n.lower().endswith(".py") for n, _ in files) else "unknown"
    if not args.json:
        info(f"[本地预检] 类型：{local_kind}；文件数：{len(files)}")
    if not args.json and local_kind == "static" and record.get("project_kind") == "python":
        info("[类型冲突] 旧记录是 Python，本地包是静态站。先核对 status，不要通过重构或补 app.py 改变项目。")
    problems = check_sizes(files)
    cached_shots = _reusable_screenshots(project_dir / RECORD_DIR / SCREENSHOT_DIR, project_dir)
    browser_path = find_browser(str(getattr(args, "browser", "") or ""))
    if missing_assets:
        info("[提示] 页面引用了但本地不存在的文件（线上会 404，请确认）：" + "、".join(missing_assets))

    if args.dry_run or not token:
        payload = {
            "status": "ok",
            "data": {
                "dry_run": True,
                "project_kind": local_kind,
                "file_count": len(files),
                "files": [relative for relative, _ in files][:200],
                "skipped": skipped,
                "problems": problems,
                "manifest": manifest,
                "missing_agent_metadata": missing_metadata,
                "auto_metadata_fallback": derived_metadata,
                "screenshots": {
                    "cached": [path.name for path in cached_shots],
                    "browser": browser_path,
                    "viewports": [f"{name} {width}x{height}" for name, width, height in SCREENSHOT_VIEWPORTS],
                },
            },
        }
        if not token:
            info("未检测到令牌，已执行本地预检（配置令牌后可做平台预检）。")
        if not args.json:
            if missing_metadata:
                info("[待生成] 上传前请自己生成这些内容并写进 manifest：" + "、".join(missing_metadata))
            else:
                info("元数据齐全：项目名 / 描述 / TDK / 标签都已提供。")
            info(f"项目名：{manifest.get('title', '') or '-'}")
            info(f"描述：{manifest.get('description', '') or '-'}")
            info(f"标签：{'、'.join(manifest.get('tags') or []) or '-'}")
            info(f"TDK：{manifest.get('seo_title', '') or '-'} / {manifest.get('seo_description', '') or '-'} / {manifest.get('seo_keywords', '') or '-'}")
            if cached_shots:
                info(f"截图：已有 {len(cached_shots)} 张本地截图（{RECORD_DIR}/{SCREENSHOT_DIR}/）")
            else:
                info("截图：还没有。请自己截好桌面 + 移动两张，再用 --screenshots a.png,b.png 上传。")
            if browser_path:
                info(f"本机浏览器：{browser_path}（需要脚本兜底截图时才用 --auto-screenshot）")
        return _print_payload(payload, args.json, problems)

    body_files: list[tuple[str, str, bytes]] = []
    if getattr(args, "with_files", False):
        for index, (relative, absolute) in enumerate(files):
            body_files.append((
                f"online_files[{index}]",
                ascii_filename(Path(relative).name, index),
                absolute.read_bytes(),
            ))
        fields: list[tuple[str, str]] = [
            ("manifest", json.dumps(manifest, ensure_ascii=False)),
            ("online_files_paths", json.dumps(
                {str(index): relative for index, (relative, _) in enumerate(files)}, ensure_ascii=False)),
        ]
    else:
        # 轻量预检：只把文件清单交给平台，不上传文件本体
        manifest_with_paths = dict(manifest)
        manifest_with_paths["file_paths"] = [relative for relative, _ in files]
        fields = [("manifest", json.dumps(manifest_with_paths, ensure_ascii=False))]

    status, payload = http_call(
        base_url=base_url,
        path="/api/agent-deploy/v1/preflight/",
        token=token,
        fields=fields,
        files=body_files or None,
    )
    if status >= 400:
        return die(payload.get("message") or f"预检失败（HTTP {status}）", 1)
    data = payload.get("data") or {}
    if skipped:
        data.setdefault("warnings", []).extend(
            [f"本地已跳过：{item}" for item in skipped]
        )
    if problems:
        data.setdefault("issues", []).extend(
            [{"code": "SIZE_LIMIT", "message": item, "fix": "精简文件后重试"} for item in problems]
        )
        data["ok"] = False
    return _print_payload(payload, args.json, problems, exit_on_issues=bool(data.get("issues")))


def _print_payload(payload: dict, as_json: bool, problems: list[str] | None = None, *, exit_on_issues: bool = False) -> int:
    data = payload.get("data") or {}
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif data.get("dry_run"):
        info(f"本地预检：共 {data.get('file_count', 0)} 个文件将上传")
        for relative in data.get("files") or []:
            info(f"  {relative}")
        for item in data.get("skipped") or []:
            info(f"  [跳过] {item}")
        for problem in problems or []:
            info(f"[问题] {problem}")
    else:
        info(f"目标动作：{data.get('target_action', '-')}  目录名：{data.get('directory_name', '-')}")
        if data.get("run_url"):
            info(f"当前网址：{data['run_url']}")
        info(f"项目类型：{data.get('project_kind', '-')}  文件数：{(data.get('stats') or {}).get('file_count', '-')}")
        auto = data.get("auto_fill") or {}
        if auto:
            info(f"自动生成标题：{auto.get('title', '')}")
            info(f"自动生成描述：{auto.get('description', '')}")
        for issue in data.get("issues") or []:
            info(f"[问题] {issue.get('code')}: {issue.get('message')} → {issue.get('fix', '')}")
        for warning in data.get("warnings") or []:
            info(f"[提示] {warning}")
        for problem in problems or []:
            info(f"[问题] {problem}")
    issues = data.get("issues") or []
    if exit_on_issues and issues:
        return 1
    return 0


def _probe_project_by_name(token: str, base_url: str, directory_name: str) -> dict:
    """用一次轻量预检看看这个项目名是否已有项目（返回 preflight 的 data）。

    平台按「项目目录名」匹配作者自己的项目，命中时 target_action=update 且返回 project_id。
    """
    name = str(directory_name or "").strip()
    if not token or not name:
        return {}
    status, payload = http_call(
        base_url=base_url,
        path="/api/agent-deploy/v1/preflight/",
        token=token,
        fields=[("manifest", json.dumps({"directory_name": name}, ensure_ascii=False))],
    )
    if status >= 400 or payload.get("status") != "ok":
        return {}
    return payload.get("data") or {}


def _project_state(token: str, base_url: str, project_id: int) -> dict:
    """查目标项目当前状态（失败时返回空字典，不影响主流程）。"""
    if not token or not project_id:
        return {}
    status, payload = http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/status/",
        token=token,
        method="GET",
    )
    if status >= 400:
        return {}
    return payload.get("data") or {}


def _stop_project(token: str, base_url: str, project_id: int) -> bool:
    """停止运行中的项目（幂等：本来没运行也算成功）。"""
    if not token or not project_id:
        return False
    status, payload = http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/",
        token=token,
        json_body={"action": "stop"},
    )
    if status >= 400 or payload.get("status") != "ok":
        info(f"[提示] 停止未成功：{payload.get('message') or status}")
        return False
    return True


def _start_project(token: str, base_url: str, project_id: int) -> tuple[int, dict]:
    return http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/",
        token=token,
        json_body={"action": "run", "max_attempts": 3},
    )


def _drop_manifest_file(
    files: list[tuple[str, Path]],
    args,
    project_dir: Path,
) -> list[tuple[str, Path]]:
    """``--manifest meta.json`` 是给脚本看的，别把它当源码传上去。"""
    raw = str(getattr(args, "manifest", "") or "").strip()
    if not raw:
        return files
    path = Path(raw)
    if not path.is_absolute():
        path = project_dir / path
    try:
        relative = normalize_rel_path(str(path.resolve().relative_to(project_dir)))
    except (ValueError, OSError):
        return files
    if not relative:
        return files
    return [(item_relative, item_absolute) for item_relative, item_absolute in files if item_relative != relative]


def _resolve_screenshots(args, project_dir: Path, manifest: dict) -> tuple[list[Path], str]:
    """决定本次上传用哪些截图：智能体指定 > 复用已有 > 明确跳过 > 兜底生成。"""
    explicit = split_list(getattr(args, "screenshots", ""))
    if explicit:
        shots: list[Path] = []
        missing: list[str] = []
        for relative in explicit:
            path = project_dir / relative
            if path.is_file():
                shots.append(path)
            else:
                missing.append(relative)
        note = f"使用指定的 {len(shots)} 张截图"
        if missing:
            note += "；未找到：" + "、".join(missing)
        return shots[:MAX_SCREENSHOTS], note
    if getattr(args, "no_screenshot", False):
        return [], "已按 --no-screenshot 跳过截图"
    cached = _reusable_screenshots(project_dir / RECORD_DIR / SCREENSHOT_DIR, project_dir)
    if cached:
        return cached, f"复用已有的 {len(cached)} 张截图（{RECORD_DIR}/{SCREENSHOT_DIR}/）"
    # 2026-11-30：静态 / 网页项目默认自动截图。
    # 以前默认返回空列表，上传后项目没有封面，网站那边只能显示默认 logo
    # （用户反馈「项目图片总是不会显示」）。这里只截网页应用本体，不截智能体窗口。
    auto = generate_screenshots(
        project_dir,
        manifest,
        browser=str(getattr(args, "browser", "") or ""),
        force=bool(getattr(args, "force", False)),
    )
    if auto[0]:
        return auto
    if getattr(args, "auto_screenshot", False):
        return auto
    return [], (
        auto[1]
        or "未提供截图：请先自己截好桌面 + 移动两张，再用 --screenshots a.png,b.png 上传"
    )


def command_deploy(args) -> int:
    token, base_url, record = resolve_config(args)
    project_dir = Path(args.dir).expanduser().resolve()
    if not project_dir.is_dir():
        return die(f"目录不存在：{project_dir}")
    if not token:
        return die(
            "缺少智能部署令牌。请先在 VicroCode「我的令牌 - 智能部署」创建令牌，"
            "然后用 --token vco-wc-xxx 传一次（之后会记录在 .vicrocode/deploy.json）。"
        )

    manifest = build_manifest(args, project_dir, record)
    explicit_id = parse_project_id(getattr(args, "project_id", ""))
    project_name = str(getattr(args, "project_name", "") or "").strip()
    if record.get('project_id'):
        bound = int(record['project_id'])
        if (getattr(args, 'create', False) or int(manifest.get('project_id') or 0) != bound
                or (project_name and project_name != record.get('directory_name'))):
            return die('本地项目已绑定云端地址，必须先从云端删除才能发布到新地址。')
        if record.get('directory_name'):
            manifest['directory_name'] = record['directory_name']
    if getattr(args, "create", False) and (not project_name or explicit_id):
        return die("--create 需指定新的 --project-name，不能同时指定 --id")
    if explicit_id:
        info(f"[升级模式] 目标项目 #{explicit_id}：只更新文件，不会新建项目。")

    # 项目名 / 描述 / TDK / 标签：由智能体读页面后自己生成并写进 manifest；
    # 脚本只做完整性检查，只有显式加 --auto-metadata 时才用本地推导兜底。
    missing_metadata = _missing_agent_metadata(manifest)
    if missing_metadata and getattr(args, "auto_metadata", False):
        derived = derive_project_metadata(project_dir, manifest)
        for key, value in derived.items():
            if not manifest.get(key):
                manifest[key] = value
        info("[兜底] 已用脚本推导补全：" + ("、".join(_missing_agent_metadata(manifest)) or "（已补全）"))
        missing_metadata = _missing_agent_metadata(manifest)
    if missing_metadata:
        info("[待生成] 下列内容应由你在上传前读页面后生成并写进 manifest：" + "、".join(missing_metadata))
        info("         做法见 references/agent-deploy.md 第 11 节；脚本仅在 --auto-metadata 时做质量有限的兜底。")

    # 用项目名更新老项目：先探测这个名字是否已有项目，避免名字写错时误建一个重复项目。
    if project_name and not explicit_id:
        if getattr(args, "create", False) and record.get("project_id") and record.get("directory_name") == project_name:
            return die("同名项目已绑定，未创建或覆盖。新建请使用不同目录名。")
        record_name = str(record.get("directory_name") or "").strip()
        if not (int(record.get("project_id") or 0) and record_name == project_name):
            probe = _probe_project_by_name(token, base_url, project_name)
            probe_id = int(probe.get("project_id") or 0)
            if str(probe.get("target_action") or "") == "update" and probe_id:
                if getattr(args, "create", False):
                    return die("目标名称已存在，未覆盖旧项目。请核对目录名。")
                probe_url = str(probe.get("run_url") or "")
                info(f"[匹配到老项目] 项目名 {project_name} → #{probe_id}{('（' + probe_url + '）') if probe_url else ''}，本次为更新。")
                manifest["project_id"] = probe_id
                record["project_id"] = probe_id
                record["directory_name"] = project_name
                if probe_url:
                    record["run_url"] = probe_url
            elif getattr(args, "create", False):
                if probe.get("target_action") != "create":
                    return die("未能确认目录名可用，已停止，未覆盖原项目。")
                # 先前的编号和哈希不能参与新目标的去重、停机或上传。
                record = {k: v for k, v in record.items() if k not in (
                    "project_id", "directory_name", "run_url", "project_kind", "last_package_hash")}
                manifest.pop("project_id", None)
                info(f"[新建] 项目名 {project_name} 没有匹配到已有项目，已按 --create 新建。")
            else:
                info(f"[未找到项目] 没有找到项目名「{project_name}」对应的已上传项目。")
                info("  1) 核对项目名：在 /project-manage 里查看项目的「目录名」（只能是字母、数字、下划线、连字符）；")
                info("  2) 或者直接给项目 ID：--id 1234；")
                info("  3) 确实要新建一个新项目，请加 --create。")
                return die(f"项目名 {project_name} 未匹配到已有项目", 2)

    files, skipped, missing_assets = collect_publish_package(project_dir, args, manifest)
    if missing_assets:
        info("[提示] 页面引用了但本地不存在的文件（线上会 404，请确认）：" + "、".join(missing_assets))
    if not files:
        return die("没有可上传的文件（检查 --only 或目录是否为空）")
    problems = check_sizes(files)
    if problems and not args.force:
        for problem in problems:
            info(f"[问题] {problem}")
        append_dev_log(
            project_dir,
            action="upload",
            summary="上传前本地检查未通过",
            files=[relative for relative, _ in files],
            result="failed",
            detail="；".join(problems),
        )
        return die("存在体积超限的文件，请精简后重试（或用 --force 跳过本地检查）", 1)

    target_id = int(manifest.get("project_id") or record.get("project_id") or 0)
    static_site = static_page_package(files)
    static_target = _project_state(token, base_url, target_id) if static_site and target_id else {}
    recorded_python = target_id == int(record.get("project_id") or 0) and record.get("project_kind") == "python"
    if static_site and target_id and static_target.get("is_python", recorded_python):
        return die("STATIC_TARGET_MISMATCH：静态包对应的线上目标为 Python，未停服或上传。先核对平台类型；无需补 app.py。请核对云端旧文件是否含辅助脚本，保留原网址。", 1)

    # 截图：默认自动生成（桌面 / 平板 / 手机），也可用 --screenshots 指定或 --no-screenshot 关闭
    screenshot_paths, screenshot_note = _resolve_screenshots(args, project_dir, manifest)
    if screenshot_note:
        info(f"[截图] {screenshot_note}")

    digest = package_hash(files)
    options_hash = hashlib.sha256(json.dumps({k:v for k,v in manifest.items() if k != 'project_id'}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if (
        record.get('last_options_hash') == options_hash and
        not args.force
        and target_id and target_id == int(record.get("project_id") or 0)
        and record.get("last_package_hash") == digest
        and int(record.get("screenshot_count") or 0) == len(screenshot_paths)
    ):
        info("内容与上次上传完全一致，已跳过上传（如需强制重传请加 --force）。")
        if record.get("run_url"):
            info(f"网址：{record['run_url']}")
        append_dev_log(
            project_dir,
            action="upload",
            summary="内容与上次完全一致，未重复上传",
            files=[relative for relative, _ in files],
            project_id=int(record.get("project_id") or 0),
            run_url=str(record.get("run_url") or ""),
            result="skipped",
        )
        return 0

    body_files: list[tuple[str, str, bytes]] = []
    paths: dict[str, str] = {}
    stamped = stamp_asset_versions(files)
    for index, (relative, absolute, override) in enumerate(stamped):
        try:
            content = override if override is not None else absolute.read_bytes()
        except OSError as exc:
            return die(f"读取文件失败：{relative} ({exc})")
        body_files.append((f"online_files[{index}]", ascii_filename(Path(relative).name, index), content))
        paths[str(index)] = relative
    for index, shot in enumerate(screenshot_paths[:MAX_SCREENSHOTS]):
        try:
            body_files.append((f"screenshot_files[{index}]", shot.name, shot.read_bytes()))
        except OSError as exc:
            info(f"[提示] 截图读取失败：{shot}（{exc}）")

    fields = [
        ("manifest", json.dumps(manifest, ensure_ascii=False)),
        ("online_files_paths", json.dumps(paths, ensure_ascii=False)),
    ]
    # Python 项目：平台不允许在运行中更新文件（可能直接拒绝，也可能静默不生效），
    # 所以先停、传完再自动恢复上线，避免出现「改了代码但网址没变」。
    target_state = static_target if static_site else _project_state(token, base_url, target_id)
    deploy_status = str(target_state.get("deploy_status") or "")
    is_python_target = bool(target_state.get("is_python"))
    was_live = bool(target_state.get("healthy")) or deploy_status in ("success", "running")
    # 上次部署失败说明进程已崩：也要先停一次，清掉平台残留的「运行中」记录
    restart_after = was_live or deploy_status == "failed"
    stopped_for_upload = False
    if is_python_target and restart_after:
        info("检测到 Python 项目已部署过：先停止，以便写入新文件…")
        stopped_for_upload = _stop_project(token, base_url, target_id)

    def _upload_once() -> tuple[int, dict]:
        shot_hint = f"，{len(screenshot_paths)} 张截图" if screenshot_paths else ""
        info(f"正在上传 {len(files)} 个文件{shot_hint}到 {base_url} …")
        # 幂等键必须每次请求都唯一：平台会缓存同键请求的响应，
        # 若按键推导（例如含内容哈希），重复上传同一份内容会被当成重复请求，
        # 结果「返回成功但不写文件」。内容未变化的去重由上面的 last_package_hash 在本地完成。
        return http_call(
            base_url=base_url,
            path="/api/agent-deploy/v1/deploy/",
            token=token,
            fields=fields,
            files=body_files,
            idempotency_key=uuid.uuid4().hex,
        )

    status, payload = _upload_once()
    if status >= 400 and static_site and "正在运行中" in str(payload.get("message") or ""):
        return die("STATIC_TARGET_MISMATCH：静态包遇到运行中的后端，未停服，先核对项目类型。", 1)
    if status >= 400 and "正在运行中" in str(payload.get("message") or ""):
        # 兜底：状态查询没看出在运行，但平台仍拒绝更新 → 停止后重试一次
        info("[提示] 项目正在运行导致更新被拒：先停止后重试…")
        if _stop_project(token, base_url, target_id):
            stopped_for_upload = True
            restart_after = True
            status, payload = _upload_once()
    if status >= 400 or payload.get("status") != "ok":
        code = payload.get("code") or f"HTTP_{status}"
        info(f"[失败] {code}: {payload.get('message')}")
        if code == "DIRECTORY_NAME_TAKEN":
            info("建议：换一个 directory_name，或先用 --directory-name 指定唯一名称。")
        if code == "PROJECT_NOT_FOUND":
            info("建议：确认 --id 对应的项目属于当前令牌账号；如果要新建项目，请去掉 --id。")
        if stopped_for_upload:
            # 为了上传把线上停掉了，上传又失败：赶紧恢复运行，避免留下一个挂掉的站点
            info("[提示] 上传失败，正在把项目恢复到运行状态…")
            _start_project(token, base_url, target_id)
        append_dev_log(
            project_dir,
            action="upload",
            summary=f"上传失败：{code}",
            files=[relative for relative, _ in files],
            project_id=target_id,
            result="failed",
            detail=str(payload.get("message") or ""),
        )
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1

    data = payload.get("data") or {}
    run_url = str(data.get("run_url") or "")
    record.update({
        "schema": RECORD_SCHEMA,
        "token": token,
        "site": str(manifest.get("site") or record.get("site") or DEFAULT_SITE),
        "site_base": site_base_for_manifest(manifest, base_url),
        "project_id": data.get("project_id"),
        "cloud_version": data.get("version") or "",
        "directory_name": data.get("directory_name"),
        "run_url": run_url,
        "project_kind": "python" if data.get("is_python") else "static",
        "last_upload_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "last_package_hash": digest,
        "last_options_hash": options_hash,
        "file_count": len(files),
        "screenshot_count": len(screenshot_paths),
    })
    if manifest.get("python", {}).get("auto_deploy") if isinstance(manifest.get("python"), dict) else False:
        record["auto_deploy"] = True
    history = record.get("history")
    if not isinstance(history, list):
        history = []
    history = history[-19:] + [{
        "at": record["last_upload_at"],
        "action": data.get("action") or "deploy",
        "project_id": data.get("project_id"),
        "file_count": len(files),
    }]
    record["history"] = history
    if not args.no_save:
        save_record(project_dir, record)
        warn_if_not_gitignored(project_dir)

    info(f"上传成功（{data.get('action')}）：项目 #{data.get('project_id')}")
    info(f"网址：{run_url}")
    info("[上传回执] 文件已接收，页面及业务功能尚未验收。")
    warnings = [str(item) for item in (data.get("warnings") or [])]
    for warning in warnings:
        info(f"[提示] {warning}")
    if review_was_submitted(data, warnings):
        info(REVIEW_SUBMITTED_NOTICE)
    elif data.get("created") or str(data.get("action") or "") == "create":
        info(DRAFT_NEXT_STEP_NOTICE)
    elif not any(("私域" in item) or ("草稿" in item) for item in warnings):
        info(UNCHANGED_STATUS_NOTICE)
    uploaded_files = [relative for relative, _ in files]
    append_dev_log(
        project_dir,
        action="upload",
        summary=(
            f"已{'更新' if data.get('action') == 'update' else '新建'}项目并上传 {len(uploaded_files)} 个文件"
        ),
        files=uploaded_files,
        project_id=int(data.get("project_id") or 0),
        run_url=run_url,
        result="ok",
        detail=f"平台动作：{data.get('action') or 'deploy'}",
    )
    online = 'online' in manifest.get('display_options', ['online'])
    if not online:
        info("仅本地运行，已跳过云端启动和健康检查。")
    if online and data.get("is_python") and static_site:
        return die("STATIC_TARGET_MISMATCH：文件已接收，但云端类型与静态包不符。请核对平台类型，不重构、不反复重传。", 1)
    if online and data.get("is_python"):
        info(f"Python 项目：入口 {data.get('entry_file') or '-'}，框架 {data.get('framework') or '-'}")
        deployed_id = int(data.get("project_id") or 0)
        if restart_after:
            info("正在自动重新部署，保持/恢复网址可访问…")
            run_status, run_payload = _start_project(token, base_url, deployed_id)
            if run_status >= 400 or run_payload.get("status") != "ok":
                info(
                    f"[提示] 自动重新部署未提交成功：{run_payload.get('message') or run_status}"
                    "，请手动执行 run"
                )
                append_dev_log(
                    project_dir,
                    action="run",
                    summary="自动重新部署提交失败",
                    project_id=deployed_id,
                    run_url=run_url,
                    result="failed",
                    detail=str(run_payload.get("message") or run_status),
                )
                return 1
            elif getattr(args, "no_wait", False):
                info("已提交重新部署，可用 status 查看进度。")
                append_dev_log(
                    project_dir,
                    action="run",
                    summary="已提交重新部署（未等待结果）",
                    project_id=deployed_id,
                    run_url=run_url,
                    result="pending",
                )
            else:
                exit_code = _poll_deploy(args, token, base_url, deployed_id)
                append_dev_log(
                    project_dir,
                    action="run",
                    summary="自动重新部署完成" if exit_code == 0 else "自动重新部署失败",
                    project_id=deployed_id,
                    run_url=run_url,
                    result="ok" if exit_code == 0 else "failed",
                )
                return exit_code
        else:
            info("如需部署上线，请运行：python scripts/vicrocode_deploy.py run --dir .")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _project_id(args) -> tuple[str, str, dict, int]:
    token, base_url, record = resolve_config(args)
    project_dir = Path(args.dir).expanduser().resolve()
    manifest = build_manifest(args, project_dir, record)
    project_id = int(manifest.get("project_id") or record.get("project_id") or 0)
    project_name = str(getattr(args, "project_name", "") or "").strip()
    if not project_id and token and project_name:
        # 允许 run / status / stop / metadata 也用项目名定位老项目
        probe = _probe_project_by_name(token, base_url, project_name)
        if str(probe.get("target_action") or "") == "update":
            project_id = int(probe.get("project_id") or 0)
    return token, base_url, record, project_id


def command_run(args) -> int:
    token, base_url, _record, project_id = _project_id(args)
    if not token:
        return die("缺少令牌：请先执行一次 deploy，或传入 --token vco-wc-xxx")
    if not project_id:
        return die("未找到 project_id：请先执行一次 deploy")

    # 平台的上传只写文件、不会替换运行中的进程，而 start 又是幂等的
    # （已在运行会直接返回成功），所以「部署过」就必须重启，否则可能：
    #   1. 新代码不生效（进程还在跑老代码）；
    #   2. 崩溃后残留的「已运行」记录把 start 拦住，导致救不回来。
    action = "restart" if getattr(args, "restart", False) else "run"
    state_status, state_payload = http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/status/",
        token=token,
        method="GET",
    )
    if state_status < 400:
        state = state_payload.get("data") or {}
        deploy_status = str(state.get("deploy_status") or "")
        if state.get("healthy") or deploy_status in ("success", "failed"):
            if action != "restart":
                info(f"检测到项目已部署过（{deploy_status or 'unknown'}）：本次将重启以加载最新代码")
            action = "restart"

    status, payload = http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/",
        token=token,
        json_body={"action": action, "max_attempts": args.max_attempts},
    )
    if status >= 400 or payload.get("status") != "ok":
        info(f"[失败] {payload.get('code') or status}: {payload.get('message')}")
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1
    data = payload.get("data") or {}
    info(f"部署任务已提交：状态 {data.get('deploy_status', '-')}")
    project_dir = Path(args.dir).expanduser().resolve()
    if not args.no_wait:
        exit_code = _poll_deploy(args, token, base_url, project_id)
        append_dev_log(
            project_dir,
            action="run",
            summary=f"部署{'成功' if exit_code == 0 else '失败'}",
            project_id=project_id,
            result="ok" if exit_code == 0 else "failed",
        )
        return exit_code
    append_dev_log(
        project_dir,
        action="run",
        summary=f"已提交部署（{action}），未等待结果",
        project_id=project_id,
        result="pending",
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _poll_deploy(args, token: str, base_url: str, project_id: int) -> int:
    deadline = time.time() + args.wait_seconds
    last_status = ""
    while time.time() < deadline:
        status, payload = http_call(
            base_url=base_url,
            path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/status/",
            token=token,
            method="GET",
        )
        if status >= 400:
            info(f"[失败] {payload.get('message') or status}")
            return 1
        data = payload.get("data") or {}
        current = str(data.get("deploy_status") or "")
        if current != last_status:
            info(f"部署状态：{current}")
            last_status = current
        if current in {"success", "running"} and data.get("healthy"):
            info(f"部署成功：{data.get('run_url') or ''}")
            if data.get("log_tail"):
                info("最近日志：")
                info("\n".join(str(data["log_tail"]).splitlines()[-20:]))
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        if current in {"failed", "error", "timeout"}:
            info(f"[失败] {data.get('error_code') or 'DEPLOY_FAILED'}: {data.get('error_message') or ''}")
            if data.get("suggestion"):
                info(f"建议：{data['suggestion']}")
            if data.get("log_tail"):
                info("日志尾部：")
                info("\n".join(str(data["log_tail"]).splitlines()[-LOG_TAIL_LINES:]))
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 1
        time.sleep(args.interval)
    return die(f"等待部署结果超时（{args.wait_seconds}s），可用 status 命令继续查询", 1)


def command_status(args) -> int:
    token, base_url, _record, project_id = _project_id(args)
    if not token or not project_id:
        return die("缺少令牌或 project_id：请先执行一次 deploy")
    status, payload = http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/status/",
        token=token,
        method="GET",
    )
    if status >= 400:
        return die(payload.get("message") or f"查询失败（HTTP {status}）", 1)
    data = payload.get("data") or {}
    info(f"部署状态：{data.get('deploy_status', '-')}  健康：{data.get('healthy')}  is_python={data.get('is_python', '未知')}")
    if data.get("error_code") == "PYTHON_ENTRY_MISSING":
        info("先用 preflight --dry-run 检查本地包。纯静态站应核对线上项目类型，不必改写网站。")
    if data.get("run_url"):
        info(f"网址：{data['run_url']}")
    for key in ("error_code", "error_message", "suggestion"):
        if data.get(key):
            info(f"{key}: {data[key]}")
    if data.get("log_tail"):
        info("日志尾部：")
        info("\n".join(str(data["log_tail"]).splitlines()[-LOG_TAIL_LINES:]))
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def command_stop(args) -> int:
    token, base_url, _record, project_id = _project_id(args)
    if not token or not project_id:
        return die("缺少令牌或 project_id：请先执行一次 deploy")
    status, payload = http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/deploy/",
        token=token,
        json_body={"action": "stop"},
    )
    if status >= 400 or payload.get("status") != "ok":
        return die(payload.get("message") or f"停止失败（HTTP {status}）", 1)
    info("已提交停止请求。")
    append_dev_log(
        Path(args.dir).expanduser().resolve(),
        action="stop",
        summary="已停止运行中的项目",
        project_id=project_id,
        result="ok",
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def command_metadata(args) -> int:
    token, base_url, _record, project_id = _project_id(args)
    if not token or not project_id:
        return die("缺少令牌或 project_id：请先执行一次 deploy")
    body: dict = {}
    for field in ("title", "description", "publish_status", "seo_title", "seo_description", "seo_keywords"):
        value = str(getattr(args, field, "") or "").strip()
        if value:
            body[field] = value
    tags = str(getattr(args, "tags", "") or "").strip()
    if tags:
        body["tags"] = [item.strip() for item in re.split(r"[,，]", tags) if item.strip()]
    if not body:
        return die("没有要更新的字段（可用 --title / --description / --tags / --seo-title 等）")
    status, payload = http_call(
        base_url=base_url,
        path=f"/api/agent-deploy/v1/projects/{project_id}/metadata/",
        token=token,
        method="PATCH",
        json_body=body,
    )
    if status >= 400 or payload.get("status") != "ok":
        return die(payload.get("message") or f"更新失败（HTTP {status}）", 1)
    info("项目信息已更新。")
    metadata_data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    metadata_warnings = [str(item) for item in (metadata_data.get("warnings") or [])]
    for warning in metadata_warnings:
        info(f"[提示] {warning}")
    if review_was_submitted(metadata_data, metadata_warnings):
        info(REVIEW_SUBMITTED_NOTICE)
    append_dev_log(
        Path(args.dir).expanduser().resolve(),
        action="metadata",
        summary="已更新项目信息：" + "、".join(sorted(body.keys())),
        project_id=project_id,
        result="ok",
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def command_screenshot(args) -> int:
    """为本地项目（或已上线网址）自动生成截图。"""
    project_dir = Path(args.dir).expanduser().resolve()
    if not project_dir.is_dir():
        return die(f"目录不存在：{project_dir}")
    record = load_record(project_dir)
    manifest = build_manifest(args, project_dir, record)
    out_dir = str(getattr(args, "out", "") or "").strip()
    out_path: Path | None = None
    if out_dir:
        out_path = Path(out_dir).expanduser()
        if not out_path.is_absolute():
            out_path = project_dir / out_path
    target_url = str(getattr(args, "url", "") or "").strip()
    shots, note = generate_screenshots(
        project_dir,
        manifest,
        url=target_url,
        browser=str(getattr(args, "browser", "") or ""),
        out_dir=out_path,
        force=bool(getattr(args, "force", False)),
    )
    if note:
        info(note)
    for path in shots:
        info(f"  {path}")
    if args.json:
        print(json.dumps(
            {
                "status": "ok" if shots else "error",
                "screenshots": [str(path) for path in shots],
                "note": note,
            },
            ensure_ascii=False,
            indent=2,
        ))
    if not shots:
        return 1
    append_dev_log(
        project_dir,
        action="screenshot",
        summary=f"生成 {len(shots)} 张截图",
        project_id=int(record.get("project_id") or 0),
        run_url=target_url or str(record.get("run_url") or ""),
        result="ok",
    )
    return 0


def command_log(args) -> int:
    """只往项目目录写一条开发记录（不联网、不上传）。"""
    project_dir = Path(args.dir).expanduser().resolve()
    if not project_dir.is_dir():
        return die(f"目录不存在：{project_dir}")
    summary = str(getattr(args, "summary", "") or "").strip()
    if not summary:
        return die('请用 --summary 说明这次开发/修改做了什么，例如 --summary "完成登录页改版"')
    record = load_record(project_dir)
    project_id = parse_project_id(getattr(args, "project_id", "")) or int(record.get("project_id") or 0)
    append_dev_log(
        project_dir,
        action=str(getattr(args, "action", "") or "modify").strip() or "modify",
        summary=summary,
        files=split_list(getattr(args, "files", "")),
        project_id=project_id,
        run_url=str(record.get("run_url") or ""),
        result=str(getattr(args, "result", "") or "ok").strip() or "ok",
    )
    info(f"已记录到 {RECORD_DIR}/{DEVLOG_FILE}（同时写入 {DEVLOG_JSONL}）")
    return 0


def command_sync(args) -> int:
    """改完即上传：先记录这次修改，再执行 deploy。

    有本地记录或显式 ``--id`` 时只会更新原项目，不会新建。
    """
    project_dir = Path(args.dir).expanduser().resolve()
    if not project_dir.is_dir():
        return die(f"目录不存在：{project_dir}")
    summary = str(getattr(args, "summary", "") or "").strip()
    record = load_record(project_dir)
    if summary:
        append_dev_log(
            project_dir,
            action="modify",
            summary=summary,
            files=split_list(getattr(args, "files", "")),
            project_id=parse_project_id(getattr(args, "project_id", "")) or int(record.get("project_id") or 0),
            run_url=str(record.get("run_url") or ""),
            result="ok",
        )
    else:
        info("[提示] 未提供 --summary：本次只上传，不会记录「改了什么」，建议下次补上。")
    return command_deploy(args)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(target, *, with_token: bool = True, with_manifest: bool = False):
        target.add_argument("--dir", default=".", help="项目根目录（默认当前目录）")
        target.add_argument("--json", action="store_true", help="输出原始 JSON")
        target.add_argument(
            "--id",
            dest="project_id",
            default="",
            help="要升级的项目 ID：只更新这个应用，不会新建（例如 --id 1234）",
        )
        target.add_argument(
            "--project-name",
            dest="project_name",
            default="",
            help="按老项目名（项目目录名）更新，例如 --project-name my-tool；名字对不上时不会新建",
        )
        if with_token:
            target.add_argument("--token", default="", help="智能部署令牌 vco-wc-...（只首次需要）")
            target.add_argument("--site", default="", help="站点：cn / global")
            target.add_argument("--site-base", default="", help="自定义站点基址")
        if with_manifest:
            target.add_argument("--manifest", default="", help="额外 manifest JSON 文件")
            target.add_argument("--title", default="", help="项目标题")
            target.add_argument("--description", default="", help="项目描述")
            target.add_argument("--tags", default="", help="标签，逗号分隔")
            target.add_argument("--directory-name", default="", help="项目目录名")
            target.add_argument("--pageindex", default="", help="首页文件名")
            target.add_argument("--publish-status", default="", help="draft / private / approved")
            target.add_argument("--version", default="", help="版本号；不填由平台自动 +0.0.1")
            target.add_argument("--version-note", default="", dest="version_note", help="这一版改了什么（一句话）")
            target.add_argument("--only", nargs="*", default=None, help="只上传指定相对路径")

    p = sub.add_parser("whoami", help="校验令牌")
    add_common(p)
    p.set_defaults(func=command_whoami)

    p = sub.add_parser("preflight", help="上传前预检")
    add_common(p, with_manifest=True)
    p.add_argument("--dry-run", action="store_true", help="只做本地检查，不请求平台")
    p.add_argument("--with-files", action="store_true", help="连文件一起预检（能读到页面标题）")
    p.add_argument("--auto-metadata", action="store_true", help="兜底：脚本推导元数据（正常应由智能体自己生成）")
    p.add_argument("--browser", default="", help="兜底截图用的 Chrome / Edge 可执行文件路径")
    p.set_defaults(func=command_preflight)

    def add_deploy_flags(target):
        target.add_argument("--force", action="store_true", help="忽略本地体积检查与内容未变化跳过")
        target.add_argument("--create", action="store_true", help="配合 --project-name：名字没匹配到时也新建项目")
        target.add_argument("--no-save", action="store_true", help="不写入 .vicrocode/deploy.json")
        target.add_argument("--no-wait", action="store_true", help="自动重新部署后不等待结果")
        target.add_argument("--interval", type=float, default=5.0, help="轮询间隔秒")
        target.add_argument("--wait-seconds", type=float, default=180.0, help="自动重新部署最长等待秒")
        target.add_argument("--screenshots", default="", help="本次上传的截图，逗号分隔（相对项目根）")
        target.add_argument("--no-screenshot", action="store_true", help="本次不传截图")
        target.add_argument("--auto-screenshot", action="store_true", help="兜底：脚本用本机浏览器自动截图（正常应由智能体自己截）")
        target.add_argument("--auto-metadata", action="store_true", help="兜底：脚本推导项目名/描述/TDK/标签（正常应由智能体自己生成）")
        target.add_argument("--browser", default="", help="兜底截图用的 Chrome / Edge 可执行文件路径")

    p = sub.add_parser("deploy", help="上传或更新项目（有记录或 --id 时只更新，不新建）")
    add_common(p, with_manifest=True)
    add_deploy_flags(p)
    p.set_defaults(func=command_deploy)

    p = sub.add_parser("sync", help="改完即上传：记录这次修改并更新项目（不会新建）")
    add_common(p, with_manifest=True)
    add_deploy_flags(p)
    p.add_argument("--summary", default="", help="这次改了什么（写入项目目录的开发记录）")
    p.add_argument("--files", default="", help="本次涉及的文件，逗号分隔（写入记录）")
    p.set_defaults(func=command_sync)

    p = sub.add_parser("screenshot", help="为项目（或线上网址）自动生成截图")
    add_common(p, with_token=False)
    p.add_argument("--url", default="", help="要截图的网址；默认截本地项目")
    p.add_argument("--browser", default="", help="Chrome / Edge 可执行文件路径")
    p.add_argument("--out", default="", help="截图输出目录（默认 .vicrocode/screenshots）")
    p.add_argument("--force", action="store_true", help="强制重新截图，不复用已有图片")
    p.set_defaults(func=command_screenshot)

    p = sub.add_parser("log", help="只往项目目录写一条开发记录（不联网）")
    add_common(p, with_token=False)
    p.add_argument("--summary", default="", help="这次开发/修改做了什么")
    p.add_argument("--files", default="", help="涉及的文件，逗号分隔")
    p.add_argument("--action", default="modify", help="记录类型：modify / develop / fix …")
    p.add_argument("--result", default="ok", help="结果标记：ok / failed / pending")
    p.set_defaults(func=command_log)

    p = sub.add_parser("run", help="部署/重启 Python 项目并等待结果")
    add_common(p)
    p.add_argument("--max-attempts", type=int, default=3, help="平台自动重试次数上限")
    p.add_argument("--interval", type=float, default=5.0, help="轮询间隔秒")
    p.add_argument("--wait-seconds", type=float, default=300.0, help="最长等待秒")
    p.add_argument("--no-wait", action="store_true", help="提交后立即返回")
    p.add_argument("--restart", action="store_true", help="强制重启（默认仅在已在线时自动重启）")
    p.set_defaults(func=command_run)

    p = sub.add_parser("status", help="查询部署状态与日志")
    add_common(p)
    p.set_defaults(func=command_status)

    p = sub.add_parser("stop", help="停止运行中的项目")
    add_common(p)
    p.set_defaults(func=command_stop)

    p = sub.add_parser("metadata", help="单独更新项目标题/描述/TDK/标签")
    add_common(p)
    p.add_argument("--seo-title", default="", dest="seo_title")
    p.add_argument("--seo-description", default="", dest="seo_description")
    p.add_argument("--seo-keywords", default="", dest="seo_keywords")
    p.set_defaults(func=command_metadata)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        return die("已取消", 2)
    except RuntimeError as exc:
        return die(str(exc), 1)


if __name__ == "__main__":
    sys.exit(main())
