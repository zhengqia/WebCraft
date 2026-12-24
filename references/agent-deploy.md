## Upload and runtime checks

Use preflight --dry-run to inspect the local package. A root index.html with Python only under tools/, tests/ or scripts/ and no Python dependency manifest is packaged as static during automatic collection. Explicit --only lists are caller-selected. A Python target with a static package requires a platform type check before retrying. Do not add a server to fix a classification mismatch. A bound project always updates its original ID and URL. Never remove the binding or use --create to change an address. Only after confirmed deletion in the cloud may the same local project be published again as new. Report the upload receipt separately from runtime health and functional checks.

# Agent Deploy — 智能体一键上传、更新与自动部署

Read this file whenever the user asks to upload / update / deploy a finished project to
VicroCode (e.g. 「上传到 VicroCode」「更新到 VicroCode」「部署」).

The agent path replaces the manual browser flow of `/project-upload-website` and
`/project-edit-website` with one CLI script. The platform runs the **same server-side
rules** for both, so nothing is skipped.

---

## 1. Prerequisite: the 智能部署 token

The script authenticates with a special token (`vco-wc-...`) instead of a browser login.

- Create it once: `我的令牌 → 智能部署`（国内站 `https://www.vicoco.cn/user-center/my-tokens?tab=api-keys&create=deploy`；国际站对应 `https://www.vicrocode.com/user-center/my-tokens?tab=api-keys&create=deploy`）。
- The token prefix is `vco-wc-`. It only works for `/api/agent-deploy/v1/*` and only for the token owner's own projects.
- The token may be bound to an IP allowlist or an expiry; either will make requests fail with a clear error code.
- First run: pass `--token vco-wc-...` once. The script stores it in `.vicrocode/deploy.json` and reuses it afterwards.

---

## 2. The record file (`.vicrocode/deploy.json`)

The script keeps a local record in the project root so later runs are automatic:

```json
{
  "schema": "vicrocode.agent-deploy.v1",
  "site": "cn",
  "site_base": "https://www.vicoco.cn",
  "token": "vco-wc-...",
  "project_id": 1234,
  "directory_name": "my-tool",
  "run_url": "https://www.vicoco.cn/p/1234/",
  "project_kind": "static",
  "last_upload_at": "2026-09-24T12:00:00+08:00",
  "last_package_hash": "sha256:...",
  "auto_deploy": false,
  "history": []
}
```

Rules:
- This file holds a token, so it is **local only**. Never upload it, commit it, or copy its contents into any file that ships.
- The same folder keeps the project-local dev log: `.vicrocode/dev-log.md` (human readable) and `.vicrocode/dev-log.jsonl` (one JSON object per line). Every develop / modify / upload / run / stop / metadata action appends an entry, so the project carries its own history of what changed and when it was uploaded. It is local-only as well.
- Add `.vicrocode/` to `.gitignore`; the script reminds the user when a `.git` directory or `.gitignore` is present.
- The platform also strips `.vicrocode/` on ingest, in clone snapshots, in source packages, and in source delivery — this is a safety net, not an excuse to ship it.

---

## 3. Commands

Run from the project directory (or pass `--dir <path>`).

| Command | Purpose |
|---|---|
| `whoami` | Validate the token and show the bound account and quota. |
| `preflight` | Detect project type, entry file, dynamic data, sensitive files, and size problems before uploading. Add `--with-files` to also read the page `<title>`/`<meta>`; add `--dry-run` for a local-only scan. |
| `deploy` | Create or update the project. With `--id <project id>`, `--project-name <directory name>`, or an existing record it only updates that app and never creates a new one. Auto-fills title/description/tags/TDK. Prints the run URL. Idempotent; skips when content is unchanged (`--force` to re-upload). |
| `sync` | Finish a develop / modify pass: record the change locally and upload it in one step (`--summary`, `--files`). |
| `screenshot` | Capture desktop / tablet / mobile screenshots of the local project (or of a live URL with `--url`). |
| `log` | Append a develop / modify entry to the project-local dev log without touching the platform. |
| `run` | Start/restart the Python app and poll until success or failure (`--no-wait` to submit and return). |
| `status` | Query deploy status, health, and log tail. |
| `stop` | Stop the running app. |
| `metadata` | Update title/description/tags/TDK/publish status without touching files. |

Common flags: `--dir`, `--site cn|global`, `--site-base https://...`, `--token vco-wc-...`,
`--id 1234`, `--project-name my-tool`, `--create`, `--manifest manifest.json`, `--title`,
`--description`, `--tags a,b`, `--directory-name`, `--publish-status draft|private|approved`, `--json`.

Screenshot flags: `--screenshots a.png,b.png` (the images you captured yourself), `--no-screenshot`
(skip them this time). `--auto-metadata`, `--auto-screenshot` and `--browser <path>` are emergency
fallbacks for when the agent cannot generate the content itself.

`--id` is the explicit upgrade switch: pass the project ID (for example `--id 1234`) and the
upload only updates that app — a new project is never created. The ID is remembered in
`.vicrocode/deploy.json`, so later runs keep updating the same app automatically.

Token resolution order: `--token` → `VICROCODE_DEPLOY_TOKEN` env → record file.
Site resolution order: `--site` → `VICROCODE_SITE` → record file → `cn`.

---

## 4. Manifest shape

`--manifest` accepts a JSON object. Everything is optional; the script auto-fills the rest.

```json
{
  "schema": "vicrocode.agent-deploy.v1",
  "directory_name": "my-tool",
  "project_id": 1234,
  "title": "AI 图片去水印工具",
  "description": "上传图片一键去水印，支持批量处理与下载。",
  "tags": ["图片处理", "AI工具"],
  "seo_title": "AI 图片去水印在线工具 - 免费批量处理",
  "seo_description": "上传图片即可自动去除水印，支持 JPG/PNG。",
  "seo_keywords": "去水印,图片处理,在线工具",
  "faq": [
    { "question": "去水印要收费吗？", "answer": "基础的去水印与下载不收费。" },
    { "question": "需要安装客户端吗？", "answer": "不需要，在浏览器里上传图片即可处理。" },
    { "question": "手机上能用吗？", "answer": "可以，页面已适配移动端。" }
  ],
  "display_options": ["online", "download"],
  "proclass": "website",
  "publish_status": "draft",
  "primary_locale": "zh-CN",
  "dynamic_data_paths": ["data/"],
  "pageindex": "index.html",
  "python": { "entry_file": "app.py", "framework": "flask", "auto_deploy": true }
}
```

- `directory_name`: `^[a-zA-Z0-9_-]+$`; invalid characters are auto-slugified. Unique per author.
- `project_id` vs `directory_name`: give either to target an existing project; the script prefers the record file's values, so later runs update instead of re-create.
- `dynamic_data_paths` is auto-merged from `vicrocode.project.json`'s `runtime_data`.
- `publish_status`: new projects are saved as a `draft` by default — keep it that way unless the user asks to publish. Updating an existing project keeps its current status; **updating files on a draft auto-promotes it to `private`** (platform rule) and the script reports that warning. Use `--publish-status approved` (public area / marketplace) or `private` only when the user asks for it. `approved` is a **submission for administrator review** — see §11.3.
- TDK/description/tags default to the page `<title>`/`<meta>` when the agent did not provide them.

---

## 5. Error codes → actions

The platform returns a stable `code` on failures. Map them to concrete fixes:

| code | Meaning | What to do |
|---|---|---|
| `TOKEN_INVALID` | token missing/revoked/expired | Ask the user to recreate the 智能部署 token. |
| `TOKEN_IP_DENIED` | IP not in the token allowlist | Ask the user to adjust the token IP allowlist. |
| `TOKEN_QUOTA_EXCEEDED` | daily limit reached | Wait or raise the token limit. |
| `DIRECTORY_NAME_INVALID` | name not `^[a-zA-Z0-9_-]+$` | The script already slugifies; if it persists, set `--directory-name` explicitly. |
| `DIRECTORY_NAME_TAKEN` | same author already has that name (not this token) | Choose a new `directory_name`. |
| `NO_ONLINE_FILES` | nothing uploadable | Verify `online_files`/paths; check nothing was filtered as sensitive. |
| `ENTRY_FILE_MISSING` | no `index.html` at root for a static project | Put the entry page at the project root or set `pageindex`. |
| `PROJECT_QUOTA_EXCEEDED` | user project/storage quota | Tell the user to free space. |
| `PYTHON_DEPS_FAILED` / `PYTHON_DEPS_RETRY` | dependency install failed | Fix `requirements.txt` and re-run `deploy` + `run`. |
| `PYTHON_START_FAILED` / `PYTHON_HEALTH_TIMEOUT` | process didn't start or port not healthy | Read the returned log tail, fix code, re-run. |

---

## 6. Python auto-deploy

- `run` posts `{"action":"run"}` and polls `deploy/status/`. The platform:
  1. installs dependencies (three mirrors + wheel fallback), assigns a port, starts the process;
  2. health-checks the port (TCP connect + HTTP response);
  3. auto-retries **transient** failures (network, mirror timeouts, port conflicts) up to `max_attempts` (default 3, backoff 5/15/30s);
  4. for **deterministic** failures (missing module, syntax error, missing entry), it stops retrying and returns a structured `error_code` + `suggestion` + the log tail so the agent fixes the code.
- `deploy/status/` returns `deploy_status` (`idle`/`running`/`success`/`failed`), `healthy`, `run_url`, `log_tail`, `attempts`, and, on failure, `error_code`/`error_message`/`suggestion`.
- Log tails are masked (tokens/secrets redacted) and capped at the last 100 lines / 16 KB.

---

## 7. Returned URL

- `run_url` is the user-facing page: `https://www.vicoco.cn/p/{id}/` (CN) or `https://www.vicrocode.com/p/{id}/` (global).
- `proxy_url` is the direct runtime proxy for Python projects (`/api/python-proxy/{id}/`) and is meant for programmatic checks, not for handing to users.

---

## 8. Safety checklist before deploy

1. `preflight` reports no blocking `issues`.
2. `vicrocode.project.json` declares every runtime data path (or `runtime_data: []`).
3. Every declared data file is an empty template (no real records).
4. No `.env`, private keys, `.git/`, `node_modules/`, or `.vicrocode/` would be uploaded (the script filters them and reports what it skipped).
5. The `vco-wc-` token was never written into project source or logs.

---

## 9. Upgrading an existing app (never create a duplicate)

Four ways to target an existing project, in priority order:

1. `--id <project id>` — the user says "升级应用 1234" or gives an ID. The upload becomes a
   strict update of that project (`--id` overrides the record file) and a new project is never
   created. If the ID does not belong to the token owner, the platform answers
   `PROJECT_NOT_FOUND` and the script tells the user to check the ID.
2. `--project-name <project directory name>` — the user names the project instead of the ID.
   The script first asks the platform whether that name already belongs to the account
   (`preflight` answers `target_action: update` plus the matched `project_id`) and then acts on it:
   - matched → prints `[匹配到老项目] <name> → #<id>` and updates it, saving the ID in the record file;
   - not matched → it **stops with an error** instead of quietly creating a duplicate, and tells the
     user to check the name in `/project-manage`, pass `--id`, or add `--create` when a brand-new
     project is really wanted.
   The name is the platform's **project directory name** (`^[a-zA-Z0-9_-]+$`, e.g. `my-tool`), not the
   Chinese title; read it from `/project-manage`, or from `.vicrocode/deploy.json` after the first upload.
   `--project-name` also works with `run` / `status` / `stop` / `metadata`, so those commands can target
   a project by name without uploading anything.
3. The record file `.vicrocode/deploy.json` — it already stores `project_id` from the first
   successful upload, so plain `deploy` / `sync` keeps updating the same app.
4. `directory_name` in the manifest — used only when there is no ID, no name and no record; if that
   name is free, a new project is created.

When neither a record, an ID nor a name exists and the user wants an existing project updated, ask
for the project ID (or the project directory name) before uploading.

```bash
# upgrade app #1234 with the current folder contents
python scripts/vicrocode_deploy.py sync --dir . --id 1234 --summary "修复手机端布局" --files index.html,style.css

# upgrade the project named my-tool (matched by name, never creates a duplicate)
python scripts/vicrocode_deploy.py sync --dir . --project-name my-tool --summary "修复手机端布局" --files index.html

# same, upload only (no local change entry)
python scripts/vicrocode_deploy.py deploy --dir . --id 1234
```

---

## 10. Project-local dev log

The script appends one entry per action to `<project>/.vicrocode/dev-log.md`:

```markdown
## 2026-09-27 21:05:11+0800 — modify [ok]
- 说明：修复手机端布局
- 项目：#1234  https://www.vicoco.cn/p/1234/
- 涉及文件（2）：index.html、style.css
```

- Written automatically by `sync` (action `modify` + `upload`), `deploy` (`upload`, also
  `skipped` / `failed`), `run` (`run`), `stop` and `metadata`.
- Add an entry by hand when you changed something outside the deploy flow:

```bash
python scripts/vicrocode_deploy.py log --dir . --summary "重写导出逻辑" --files app.py
```

- The same data is appended to `.vicrocode/dev-log.jsonl` for scripts.
- Both files stay local: never upload, commit, or deliver them, and keep `.vicrocode/` in
  `.gitignore`.

---

## 11. Metadata and screenshots: the agent generates them

The project name, description, TDK, tags and screenshots are **the agent's own deliverable** — read
the project, write the copy and capture the images yourself. Never make the user type them into a
form, and never treat the script's `--auto-metadata` / `--auto-screenshot` fallbacks as the normal
path: they exist only for the case where you genuinely cannot produce the content.

### 11.1 Prepare these before uploading

1. **Title** (≤ 100 characters): a concrete product name plus what it does, e.g.
   `AI 图片去水印工具 - 免费在线批量处理`. Start from the page `<h1>` / `<title>` and sharpen the
   wording yourself.
2. **Description** (≤ 300 characters): one or two sentences about what the user inputs and what they
   get. Never a generic template such as "由开发智能体构建并上传到 VicroCode 的应用".
3. **Tags** (≤ 5): concrete words for the feature area; avoid vague filler such as "工具" / "在线".
4. **TDK**: `seo_title` / `seo_description` / `seo_keywords` (keywords ≤ 200 characters). Keep them
   aligned with the real page content; no keyword stuffing.
5. **Screenshots** (policy updated 2026-12-02): a **first publish** may include at most **3** images
   (desktop + mobile is enough). On a **later modification**, decide by what actually changed:
   - visible UI barely changed (bug fix, copy, data, SEO, backend) → **upload none**
     (`--no-screenshot`); the platform keeps the existing images;
   - the UI changed noticeably (layout, a new major section/page, an obvious redesign) → replace them
     with at most 3 fresh images. When you upload a new set, the platform **replaces** the old set
     (the desktop client sets `replace_screenshots`), so the project never accumulates duplicates.
   Images must show the real finished UI above the fold with data loaded — not an empty shell, a
   loading state, or an error page.
6. **FAQ** (3 pairs, `faq` in `vicrocode.project.json`): the questions a real visitor asks before using
   the tool — is it free, do I need to install or sign up, does it work on a phone. Answer only from
   what the app actually does; never invent prices, quotas, or features. They render as a visible
   "常见问题" block plus `FAQPage` structured data, which is what AI answer engines quote.
7. **Version note** (2026-12-02): pass `--version-note "<one line: what changed>"`. Do **not** pass
   `--version` unless the user asks for a specific number — the platform increments the patch number
   automatically on every file update (1.0.0 → 1.0.1 → …), and the note appears in 版本管理 on the
   edit page within seconds.
8. **Publish status**: leave it alone by default (see 11.3).

Put the text into `vicrocode.project.json` (or pass `--title` / `--description` / `--tags`), and pass
the images with `--screenshots desktop.png,mobile.png` only when the screenshot rule above says so.

### 11.2 Check your own work

`python scripts/vicrocode_deploy.py preflight --dir . --dry-run` lists what you have already provided,
what is still missing (`[待生成]`), whether cached screenshots exist, and the platform field limits.
Use it as your checklist before every upload, and fix the missing items instead of shipping them.

### 11.3 Publish status (draft / private / public)

- **New project** → saved as a draft; nothing is public yet. Report it as: "已保存为草稿；要提交到公域 /
  鬼斧神工市场，可以让我加 `--publish-status approved` 更新，或在 `/project-manage` 里自行发布；
  提交后需要管理员审核（审核中），审核通过后才会公开展示。"
- **Existing project** → the upload keeps its current status. Never push a public project back to
  private, and never make a draft public on your own.
- The platform refuses to keep a draft while files are updated: it promotes the project to `private`
  and returns a warning — pass that warning on to the user instead of hiding it.
- Only pass `--publish-status approved` (public area / marketplace) or `private` when the user asks
  for that specific outcome.

**Public area / 鬼斧神工 submission is reviewed by an administrator — waiting is normal:**

- Uploading to the public area or the 鬼斧神工 marketplace **only submits the project for review**.
  The platform sets `publish_status=approved` together with `review_status=pending` and returns the
  warning "项目已提交上架审核，审核通过后其他用户才能看到。"; the script then prints
  `[发布状态] 已提交公域 / 鬼斧神工上架审核…请等待审核结果`.
- Report it exactly like that: "已提交公域 / 鬼斧神工上架审核，管理员审核通过后其他用户才能看到，
  请等待审核结果（可在 `/project-manage` 查看审核状态）。" Never say the release is live, and never
  say the upload failed.
- A project that does not appear in the marketplace yet, or whose status is 审核中 / pending, is
  **not** a failed upload. Do not re-upload it, do not switch publish status back and forth, and do
  not rewrite code while waiting — just tell the user the review is in progress.
- Review times are decided by administrators; if the user asks for progress, check
  `/project-manage` (or `metadata`) instead of uploading again.

### 11.4 Screenshot tooling (optional helpers)

If you need a capture tool, the script provides one — review the result before uploading:

```bash
python scripts/vicrocode_deploy.py screenshot --dir .                                     # local project
python scripts/vicrocode_deploy.py screenshot --dir . --url https://www.vicoco.cn/p/1234/  # live page
```

Images land in `.vicrocode/screenshots/` (local only, never uploaded as project source) and are
reused while the source is unchanged. `--auto-screenshot` / `--auto-metadata` are emergency fallbacks:
if you use them, say so when reporting the result. The platform keeps up to 5 screenshots and uses
the first one as the cover image.

### 11.5 Releasing this skill

Run `python scripts/selftest.py --with-browser` before shipping a change to the skill itself: it
checks the package shape, version consistency, script syntax, secret scan, and the metadata /
screenshot pipeline.

---

## 12. SKILL 包与 API 工具（同一个令牌）

项目本身用本文件的 `deploy` / `sync`。如果这次交付还包括 **SKILL 包**或**平台托管的 API 工具**，
用同一个 `vco-wc-` 令牌的另一个脚本（详见 [upload-skill-and-api-tool.md](upload-skill-and-api-tool.md)）：

```bash
python scripts/vicrocode_publish_asset.py skill --dir ./my-skill
python scripts/vicrocode_publish_asset.py tool  --dir ./my-api-tool --visibility private
python scripts/vicrocode_publish_asset.py whoami
```

要点：
- SKILL 上传成功是**草稿**，要在在线工作区测试通过后提交审核；报告时别说成"已上架"。
- API 工具上传成功也是**草稿**，要发布版本、绑定密钥托管后才能被调用；调用令牌是 `vco_api_`，不是 `vco-wc-`。
- 上游真实密钥只能放「密钥托管」，不许写进代码、SKILL 或回答里。

---

## 13. 客户侧：把项目部署到客户本机

项目作者在上传时勾了「支持 OrianX 本地部署」后，客户在项目页会看到「部署到本地」按钮，
复制到的提示词大概长这样：

```
请帮我把 VicroCode 项目 #120「心理学测评网站」部署到本机。
调用 deploy_project_locally 工具（projectId=120 ），它会下载源码压缩包、解压到工作区、
安装依赖并启动（Python 项目会自动建环境并起后端）。
```

- 收到这种请求时，**直接调用 `deploy_project_locally`**（桌面端工具），不要让客户手动下载再解压；
- 这个工具用的就是客户自己的登录态走 `/api/project-detail/<id>/download/`：作者本人免费，
  其他人按源码标价扣金币，已购买过就直接给下载链接；
- 如果工具返回「需要先购买源码」，把这句话原样告诉客户，并说明在项目页点「下载源码」完成购买后再试；
- 部署完成后把本地地址、启动方式、项目目录告诉客户；Python 项目若启动失败，按 `run` 的诊断思路排查依赖。

### 13.1 升级与自动更新

客户装到本机之后，作者继续用 `sync --id <项目号>` 升级并上传即可，不需要重新发交付包：

1. 平台在每次上传后重新打包源码（`sourdown/{用户名}.zip`），**包的修改时间 + 大小就是版本号**；
2. 桌面端用 `GET /api/project-release/<projectId>/` 只问版本号（公开接口，不返回源码、不扣费）：
   ```json
   {
     "status": "success",
     "project_id": 120,
     "title": "心理学测评网站",
     "version": "1764650000-183245",
     "updated_at": "2026-12-02T03:13:20+00:00",
     "support_local_deploy": true,
     "has_source": true,
     "is_python": true
   }
   ```
3. 版本和本地记录的不一样 → 应用地址栏前面出现绿色「有新版本」；点一下走同一个
   `/api/project-detail/<id>/download/` 通道下载，覆盖源码目录，**保留** `runtime/`、`.venv/`、
   `node_modules/`、`.git/` 和用户数据，Python 项目补装新增依赖并重启后端；
4. 发布过独立应用的客户同样能升级：交付包里带着云端项目关联和发布时的版本基线。

对作者的要求：

- 每次上传都会变成客户的一个新版本，**没有实际改动就不要重复上传**；
- 客户数据只能放 `runtime/`（或 `runtime/storage/`），源码目录里的文件会被升级覆盖；
- 版本检测和下载都需要客户机器联网并登录 VicroCode，不要承诺离线升级；
- 源码标价 / 可下载没有打开时，客户点升级会被拒绝，需要先按项目页提示购买或解锁。
