#!/usr/bin/env python3
"""上传 SKILL 包与 API 工具到 VicroCode（智能体侧，2026-11-29）。

与 ``vicrocode_deploy.py`` 共用同一套「智能部署令牌」（``vco-wc-``）：

    python scripts/vicrocode_publish_asset.py whoami
    python scripts/vicrocode_publish_asset.py skill --dir ./my-skill
    python scripts/vicrocode_publish_asset.py skill --dir ./my-skill --zip my-skill.zip
    python scripts/vicrocode_publish_asset.py skill --dir ./my-skill --id 42
    python scripts/vicrocode_publish_asset.py tool  --dir ./my-api-tool
    python scripts/vicrocode_publish_asset.py tool  --dir ./my-api-tool --slug image-clean --visibility private

约定：
- 令牌解析顺序与项目上传一致：``--token`` → ``VICROCODE_DEPLOY_TOKEN`` → ``--record`` 指向的
  ``.vicrocode/deploy.json`` → 当前目录的 ``.vicrocode/deploy.json``；
- 令牌只在本机使用，不要写进项目源码、日志或回答；
- SKILL：需要 ``SKILL.md``（frontmatter 只能有 name / description），文件放在
  ``scripts/``、``references/``、``assets/``；只收 UTF-8 文本；
- API 工具：需要 ``main.py``（或 ``--code`` 指定的文件）且定义 ``handler(payload, context)``；
  上游密钥不要写进代码，用平台「密钥托管」，代码里只引用托管标识；
- 上传成功后在 ``<dir>/.vicrocode/asset.json`` 记下 id / slug，下一次同名目录会自动更新。

退出码：0 成功；1 平台拒绝（带 code）；2 本地参数 / 文件问题。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vicrocode_deploy import (  # noqa: E402 - 同目录工具模块
    DEFAULT_SITE,
    SITE_BASES,
    http_call,
    info,
)


def fail(message: str, code: int = 2):
    """本地检查失败：打印原因并以 code 退出（不要吞掉继续跑）。"""
    print(f'ERROR: {message}', file=sys.stderr)
    raise SystemExit(code)

SKILL_COMMAND = '/api/agent-deploy/v1/skills/'
TOOL_COMMAND = '/api/agent-deploy/v1/api-tools/'
WHOAMI_COMMAND = '/api/agent-deploy/v1/whoami/'

TEXT_EXTENSIONS = {'.py', '.md', '.txt', '.json', '.yaml', '.yml', '.toml', '.ini', '.cfg'}
SKILL_IGNORE_DIRS = {'.git', '.vicrocode', 'node_modules', '__pycache__', '.venv', 'venv', 'dist'}
TOOL_IGNORE_DIRS = {'.git', '.vicrocode', '__pycache__', '.venv', 'venv', 'node_modules'}


def _record_file(directory: Path) -> Path:
    return directory / '.vicrocode' / 'asset.json'


def _read_asset_record(directory: Path) -> dict:
    path = _record_file(directory)
    try:
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    except (OSError, ValueError):
        return {}


def _write_asset_record(directory: Path, payload: dict) -> None:
    path = _record_file(directory)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    except OSError:
        pass


def _resolve_token(args, directory: Path) -> tuple[str, str]:
    """返回 (token, base_url)。"""
    record = {}
    explicit = str(getattr(args, 'record', '') or '').strip()
    candidates = [Path(explicit).expanduser()] if explicit else []
    candidates.append(directory / '.vicrocode' / 'deploy.json')
    for path in candidates:
        if path.is_file():
            try:
                record = json.loads(path.read_text(encoding='utf-8'))
                break
            except (OSError, ValueError):
                continue
    token = (
        str(getattr(args, 'token', '') or '').strip()
        or __import__('os').environ.get('VICROCODE_DEPLOY_TOKEN', '').strip()
        or str(record.get('token') or '').strip()
    )
    if not token.startswith('vco-wc-'):
        fail('缺少智能部署令牌：请先在「我的令牌 → 智能部署」创建，然后用 --token 或 --record 传入', 2)
    site = (
        str(getattr(args, 'site', '') or '').strip().lower()
        or str(record.get('site') or '').strip().lower()
        or DEFAULT_SITE
    )
    base_url = str(getattr(args, 'site_base', '') or '').strip().rstrip('/')
    if not base_url:
        base_url = str(record.get('site_base') or '').strip().rstrip('/')
    if not base_url:
        base_url = SITE_BASES.get(site, SITE_BASES[DEFAULT_SITE])
    return token, base_url


def _collect_text_files(directory: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(directory.rglob('*')):
        if not path.is_file():
            continue
        relative = path.relative_to(directory)
        if any(part in SKILL_IGNORE_DIRS for part in relative.parts):
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            files[relative.as_posix()] = path.read_text(encoding='utf-8-sig')
        except UnicodeDecodeError:
            fail(f'文件不是 UTF-8 文本，不能上传：{relative.as_posix()}', 2)
    return files


def _frontmatter(skill_md: str) -> dict[str, str]:
    text = str(skill_md or '')
    if not text.startswith('---'):
        return {}
    parts = text.split('---', 2)
    if len(parts) < 3:
        return {}
    result: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ':' not in line or line.lstrip().startswith('#'):
            continue
        key, value = line.split(':', 1)
        if key.strip() in ('name', 'description'):
            result[key.strip()] = value.strip().strip('"\'')
    return result


def _post(token: str, base_url: str, path: str, manifest: dict, *, archive: Path | None = None):
    if archive is not None:
        files = [('archive', archive.name, archive.read_bytes())]
        status, body = http_call(
            base_url=base_url,
            path=path,
            token=token,
            fields=[('manifest', json.dumps(manifest, ensure_ascii=False))],
            files=files,
        )
    else:
        status, body = http_call(
            base_url=base_url,
            path=path,
            token=token,
            json_body={'manifest': manifest},
        )
    if status >= 400 or body.get('status') == 'error':
        code = body.get('code') or f'HTTP_{status}'
        detail = body.get('message') or ''
        extra = body.get('data') or {}
        fail(f'平台拒绝（{code}）：{detail}' + (f' {json.dumps(extra, ensure_ascii=False)}' if extra else ''), 1)
    return body.get('data') or {}


def command_whoami(args) -> int:
    directory = Path(args.dir or '.').expanduser().resolve()
    token, base_url = _resolve_token(args, directory)
    status, body = http_call(base_url=base_url, path=WHOAMI_COMMAND, token=token, method='GET')
    if status >= 400 or body.get('status') == 'error':
        fail(f"令牌校验失败（{body.get('code') or status}）：{body.get('message') or ''}", 1)
    data = body.get('data') or {}
    info(f"账号：{data.get('username')}  站点：{base_url}")
    info(f"令牌：{data.get('key_name')}（{data.get('key_hint')}）  今日 {data.get('today_request_count')}/{data.get('daily_request_limit')}")
    info('能力：' + ', '.join(data.get('capabilities') or []))
    return 0


def command_skill(args) -> int:
    directory = Path(args.dir).expanduser().resolve()
    if not directory.is_dir():
        fail(f'目录不存在：{directory}', 2)
    skill_md = directory / 'SKILL.md'
    if not skill_md.is_file():
        fail('SKILL 目录里没有 SKILL.md', 2)
    files = _collect_text_files(directory)
    metadata = _frontmatter(files.get('SKILL.md', ''))
    record = _read_asset_record(directory)
    manifest: dict = {
        'files': files,
        'name': args.name or metadata.get('name') or directory.name,
        'description': args.description or metadata.get('description') or '',
    }
    asset_id = args.id or record.get('id')
    if asset_id:
        manifest['skill_id'] = int(asset_id)
    elif args.slug or record.get('slug'):
        manifest['slug'] = args.slug or record.get('slug')

    if args.dry_run:
        info(f'[dry-run] SKILL {directory.name}：{len(files)} 个文件 -> {sorted(files)[:8]}')
        return 0

    token, base_url = _resolve_token(args, directory)
    archive = Path(args.zip).expanduser().resolve() if args.zip else None
    if archive is not None and not archive.is_file():
        fail(f'ZIP 不存在：{archive}', 2)
    data = _post(token, base_url, SKILL_COMMAND, manifest, archive=archive)
    _write_asset_record(directory, {
        'schema': 'vicrocode.asset.v1',
        'kind': 'skill',
        'id': data.get('id'),
        'slug': data.get('slug'),
        'name': data.get('name'),
        'status': data.get('status'),
        'site_base': base_url,
        'file_count': data.get('file_count'),
    })
    info(
        f"{'已更新' if data.get('updated') else '已上传'} SKILL：{data.get('name')} "
        f"#{data.get('id')}（{data.get('status')}，{data.get('file_count')} 个文件）"
    )
    info(f'在线工作区：{base_url}/user-center/skill-development/{data.get("id")}/develop')
    info('提示：现在是草稿；要上架市场，需要在工作区里测试通过后提交审核。')
    return 0


def _tool_code(directory: Path) -> str:
    for name in ('main.py', 'handler.py', 'app.py'):
        path = directory / name
        if path.is_file():
            return path.read_text(encoding='utf-8')
    return ''


def command_tool(args) -> int:
    directory = Path(args.dir).expanduser().resolve()
    if not directory.is_dir():
        fail(f'目录不存在：{directory}', 2)
    code = _tool_code(directory)
    if not code:
        fail('API 工具目录里需要 main.py（定义 handler(payload, context)）', 2)
    if 'def handler' not in code:
        fail('main.py 里必须定义 handler(payload, context) 函数', 2)

    def _schema(name: str) -> dict:
        path = directory / name
        if not path.is_file():
            return {'type': 'object'}
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except ValueError:
            fail(f'{name} 不是合法 JSON', 2)
        return {'type': 'object'}

    record = _read_asset_record(directory)
    manifest: dict = {
        'code': code,
        'input_schema': _schema('input.schema.json'),
        'output_schema': _schema('output.schema.json'),
        'name': args.name or record.get('name') or directory.name,
        'slug': args.slug or record.get('slug') or '',
        'description': args.description or record.get('description') or '',
        'visibility': args.visibility,
    }
    asset_id = args.id or record.get('id')
    if asset_id:
        manifest['endpoint_id'] = int(asset_id)
    extras: dict[str, str] = {}
    for path in sorted(directory.rglob('*')):
        if not path.is_file():
            continue
        relative = path.relative_to(directory)
        if any(part in TOOL_IGNORE_DIRS for part in relative.parts):
            continue
        if relative.as_posix() in ('main.py', 'handler.py', 'app.py', 'input.schema.json', 'output.schema.json'):
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            extras[relative.as_posix()] = path.read_text(encoding='utf-8-sig')
        except UnicodeDecodeError:
            continue
    if extras:
        manifest['files'] = extras

    if args.dry_run:
        info(f'[dry-run] API 工具 {manifest["name"]}：{len(code.splitlines())} 行代码，{len(extras)} 个附加文件')
        return 0

    token, base_url = _resolve_token(args, directory)
    data = _post(token, base_url, TOOL_COMMAND, manifest)
    _write_asset_record(directory, {
        'schema': 'vicrocode.asset.v1',
        'kind': 'api_tool',
        'id': data.get('id'),
        'slug': data.get('slug'),
        'name': data.get('name'),
        'status': data.get('status'),
        'visibility': data.get('visibility'),
        'invoke_url': data.get('invoke_url'),
        'site_base': base_url,
    })
    info(f"{'已更新' if data.get('updated') else '已创建'} API 工具：{data.get('name')} #{data.get('id')}（{data.get('status')}）")
    info(f"调用地址：{base_url}{data.get('invoke_url')}")
    info('下一步：到「我的 API 工具」发布版本、绑定密钥托管，再用 vco_api_ 令牌调用（不要把 vco-wc- 当调用令牌）。')
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='上传 SKILL 包与 API 工具到 VicroCode（智能部署令牌）')
    parser.add_argument('command', choices=['whoami', 'skill', 'tool'])
    parser.add_argument('--dir', default='.', help='要上传的目录（默认当前目录）')
    parser.add_argument('--token', default='', help='智能部署令牌（vco-wc-...）；默认读环境变量或 .vicrocode/deploy.json')
    parser.add_argument('--record', default='', help='从哪个 .vicrocode/deploy.json 读令牌（项目目录里的那份）')
    parser.add_argument('--site', default='', choices=['', 'cn', 'global'])
    parser.add_argument('--site-base', default='')
    parser.add_argument('--id', type=int, default=0, help='更新已有的 SKILL / API 工具')
    parser.add_argument('--slug', default='')
    parser.add_argument('--name', default='')
    parser.add_argument('--description', default='')
    parser.add_argument('--zip', default='', help='直接上传现成的 SKILL ZIP（不给就用目录里的文本文件）')
    parser.add_argument('--visibility', default='private', choices=['private', 'unlisted', 'public'])
    parser.add_argument('--dry-run', action='store_true')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == 'whoami':
        return command_whoami(args)
    if args.command == 'skill':
        return command_skill(args)
    return command_tool(args)


if __name__ == '__main__':
    sys.exit(main())
