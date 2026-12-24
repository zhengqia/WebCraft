---
name: webcraft
version: 1.3.5
display_name: WebCraft 网站构建
display_name_en: WebCraft
description: Build, repair, secure, and package VicroCode-ready website apps and hosted Python API tools with correct runtime routing, storage, iframe behavior, monetization, AI/API integration, Credential Vault proxying, endpoint handler and schema contracts, restricted dependencies, testing, review, upload, and publishing. Use when an agent must create or adapt a VicroCode/WebCraft HTML/JS/React/Vite/Flask/Python/SQLite app, develop an API endpoint under API Endpoint Hosting, replace hard-coded API keys with hosted identifiers, prepare clone-ready source, or repair VicroCode project checks.
description_zh: 构建、修复、加固并打包符合 VicroCode 规范的网站应用与托管 Python API 工具，覆盖运行时路由、存储、iframe 行为、变现、AI/模型接入、凭证托管代理、端点与数据结构契约、受限依赖、测试、审核、上传与发布全流程。当智能体需要创建或改造 VicroCode/WebCraft 的 HTML/JS/React/Vite/Flask/Python/SQLite 应用、在 API 端点托管下开发接口、把硬编码密钥替换为托管标识、准备可克隆交付的源码，或修复 VicroCode 项目检查时使用。
description_en: Build, repair, secure, and package VicroCode-ready website apps and hosted Python API tools with correct runtime routing, storage, iframe behavior, monetization, AI/API integration, Credential Vault proxying, endpoint handler and schema contracts, restricted dependencies, testing, review, upload, and publishing. Use when an agent must create or adapt a VicroCode/WebCraft HTML/JS/React/Vite/Flask/Python/SQLite app, develop an API endpoint under API Endpoint Hosting, replace hard-coded API keys with hosted identifiers, prepare clone-ready source, or repair VicroCode project checks.
---

# WebCraft

> **开发 AI 必读**：动手写代码 / 改文件 / 跑命令前，必须先通过 `use_skill('webcraft')` 加载本技能（桌面端工具层会拦住未读就写文件 / 跑命令的行为），并按最新规范执行。

Build VicroCode-aligned website applications without treating the SDK as the default architecture.

## Start Here

Before doing any implementation work:

1. Read [references/version-and-site-selection.md](references/version-and-site-selection.md).
2. Read [references/vicrocode-rules.md](references/vicrocode-rules.md).
3. If the task needs AI or model capability, also read [references/ai-model-integration.md](references/ai-model-integration.md) and use the built-in **modelhub** skill for model selection / call code. When the OrianX desktop user is already logged in, use modelhub's desktop path (`POST /api/charge/verify-user` + the session) instead of asking for a third-party key; never print the key.
4. If the task needs pricing, monetization, or upload/publish guidance, also read [references/pricing-and-publish.md](references/pricing-and-publish.md).
5. If the app calls any authenticated API, uses Credential Vault, or must support cloning, read [references/credential-proxy-and-cloning.md](references/credential-proxy-and-cloning.md).
6. If the task targets API Endpoint Hosting, read [references/api-endpoint-development.md](references/api-endpoint-development.md) and use its separate handler/workspace contract instead of website runtime conventions.
7. If the task includes LanceDB, SQLite, file/Python managers, quotas, or administrator resource governance, read [references/knowledge-database-management.md](references/knowledge-database-management.md).
8. Use [references/dialogue-template.md](references/dialogue-template.md) as the default conversation pattern when required information is still missing.
9. Load [references/vicrocode-platform-playbook.md](references/vicrocode-platform-playbook.md) when the user needs a platform resource, beginner setup guidance, model-center integration, upload/publish help, SEO, or multilingual routing.
10. Read [references/runtime-data-and-cloning-isolation.md](references/runtime-data-and-cloning-isolation.md) whenever the project stores state in files (JSON / JS / CSV) instead of SQLite, or whenever the project may be cloned, delivered, or sold as source. This is mandatory before finishing such a project.
11. Read [references/agent-deploy.md](references/agent-deploy.md) and use `scripts/vicrocode_deploy.py` for every develop / modify / upload cycle:
    - when the user asks to upload, update, or deploy (e.g. "上传到 VicroCode", "更新到 VicroCode", "部署", "升级应用"), never send them to the browser upload page;
    - when you modify or repair an existing project, upload the result yourself at the end of the change (default command: `sync`) — do not wait for the user to ask again;
    - when the user gives a project ID (e.g. "升级应用 1234"), pass `--id 1234`; when the user names the project instead, pass `--project-name <project directory name>` (e.g. `--project-name my-tool`). Both only update that app — the script verifies the name against the platform and refuses to create a duplicate when it does not match;
    - record every develop / modify action in the project directory (`log`, or automatically through `sync` / `deploy`);
    - never ask the user to type the project name, description, TDK, tags or screenshots — **generate them yourself before uploading**: read the page and write the copy; pass **at most 3 screenshots** (`vicrocode.project.json` / `--screenshots a.png,b.png`) and only when they are worth uploading (see the screenshot rule below). The script only reports what is still missing; do not lean on its `--auto-metadata` / `--auto-screenshot` fallbacks unless you truly cannot generate the content;
    - **screenshot rule (2026-12-02)**: a first publish may include at most 3 images (usually desktop + mobile). For a later modification, look at what actually changed: if the visible UI did not change much (bug fix, copy tweak, backend logic, data/SEO only), **do not upload any screenshot** (`--no-screenshot`) — reusing the existing ones is correct. Only when the UI changed noticeably (layout, new major section/page, obvious visual redesign) replace them, again with at most 3 fresh images. The platform keeps the old ones when you upload nothing, and replaces them when you upload a new set;
    - **version rule (2026-12-02)**: let the platform increment the version automatically (do not pass `--version` unless the user asks for a specific number). Always pass a one-line `--version-note "<what changed in this version>"`, e.g. `--version-note "新增睡眠建议与 10 行速查表"`; it shows up in 版本管理 on the edit page;
    - publish status: a new project is saved as a draft by default, and updating an existing project keeps its current status. Say so when you report the result, and only pass `--publish-status approved` (public area / marketplace) or `private` when the user asks to publish;
    - the public area and the 鬼斧神工 marketplace are **administrator-reviewed**: submitting only enters the review queue (`review_status=pending`), so report "已提交公域 / 鬼斧神工上架审核，管理员审核通过后其他用户才能看到，请等待审核结果" and never present it as an upload failure. Waiting is the normal path — do not re-upload or change code while the review is pending.
12. Read [references/platform-capability-map.md](references/platform-capability-map.md) whenever the user asks whether the platform can do something, or when the task needs a secret, an AI model, a searchable knowledge base, a database, a reusable API, or a published skill. Prefer platform-hosted capabilities over self-hosting or buying third-party infrastructure, and guide the user to create the resource in the platform UI.
13. Read [references/skill-development-and-publishing.md](references/skill-development-and-publishing.md) when the user wants to package a capability as a VicroCode SKILL, publish or update a skill in the marketplace, or ship a remote self-update package (zip + json).
14. Read [references/upload-skill-and-api-tool.md](references/upload-skill-and-api-tool.md) and use `scripts/vicrocode_publish_asset.py` whenever the deliverable includes a **SKILL package** or a **hosted API tool**:
    - `python scripts/vicrocode_publish_asset.py skill --dir ./my-skill` uploads / updates a SKILL archive with the same 智能部署 token (no browser login); it lands as a draft, so report "已上传为草稿，需在工作区测试通过后提交审核";
    - `python scripts/vicrocode_publish_asset.py tool --dir ./my-api-tool --visibility private` creates / updates a HostedEndpoint (`handler(payload, context)`), so core logic and upstream keys stay on the platform instead of shipping inside the front-end source;
    - when the user sells their app, default to this split: core logic → API tool, real keys → Credential Vault, project → calls `/api/v1/tools/<slug>/invoke/` with a `vco_api_` token. Never use the `vco-wc-` deploy token as a call token, and never print the token.
15. When the user links several existing projects and wants a unified admin backend, or wants core logic hidden behind a hosted API tool, read [references/management-backend.md](references/management-backend.md) before writing code:
    - read each linked project first, then ask **one question at a time** (what to manage, who logs in, how customers log in, time limits, payment, which logic to protect);
    - do not default to "free / no limit / own accounts" — those answers change the whole backend;
    - give a short plan and wait for confirmation before creating the development task; the backend may also need changes inside the linked projects.
    - when the requirement says **customers log in with their VicroCode username / show the current VicroCode user**:
      * call same-origin `POST /api/charge/verify-user` (`credentials: 'include'` / same-origin cookie; no extra domain) and read `{ success, data: { is_logged_in, username, nickname } }`;
      * the app **must visibly display the logged-in username** somewhere users can see it — e.g. a top-right / header greeting like 「心易，您好！」 or 「你好，<用户名>」 (use `nickname || username`), with an avatar/initial if available;
      * never only use the username internally without showing it; never fake/prefill a name; never ask the user to type their VicroCode password; if `is_logged_in` is false (or a local deployment has no platform session), show a friendly 「请先登录 VicroCode 账号」 / 「本地模式」 state and fall back to the app's own local account when required;
      * read `references/management-backend.md` §2.5 for the full identity contract.
16. **User-facing copy must be understandable to non-technical users (mandatory for every screen, state and error):**
    - NEVER show raw technical details to end users: no `127.0.0.1` / `localhost`, local ports (`8811`, `8812`), full URLs/API paths, HTTP status codes (`404`, `500`, `502`), exception names/stack traces, environment variable names, Python module names, JSON parsing errors or server console messages in visible UI text;
    - Write what happened and what the user can do next, in plain Chinese (or the app's UI language). Example: instead of 「授权服务未连接（http://127.0.0.1:8812）：暂时不能开始新的转换…」 write 「暂时连不上授权服务，请检查网络后点重试；已有任务、教程预览和下载仍然可用。」;
    - Map common failures to friendly messages: network/timeout → 「网络有点慢，请稍后重试」; permission/expired → 「授权已到期/未授权，请联系管理员续期」; server error → 「服务暂时开小差了，请稍后再试」; empty/loading/disabled states must also explain what is happening and the next step;
    - Log technical details to `console` only; do not render raw `error.message` if it may contain URLs, ports, tracebacks or English exception text.
17. If the customer should run the app on their own computer (OrianX desktop / VicroCode local deployment), also read the "OrianX Local Deployment" section below and [references/agent-deploy.md](references/agent-deploy.md) §13:
    - make sure the project has 「支持 OrianX 本地部署」 **and** 「可下载源码」 enabled, otherwise the project page has no 「部署到本地」 entry;
    - upgrades are normal uploads: change the code, then `sync --id <project id>`; the platform repacks the source, and installed clients automatically see a green 「有新版本」 button;
    - never tell the customer to download and unzip again by hand while an upgrade is available.
18. Before writing any UI code, apply the **beginner-friendly copy checklist** and **visible VicroCode username greeting** rules above even if the user did not mention them; they are product-wide rules, not optional enhancements.

## Idea Discovery

When the user wants to build something but does not know what to build yet, do not jump into implementation. Help them convert a vague idea into an input-to-output workflow first.

Ask or propose around these points:

- Who will use it and in what situation.
- What the user will input: text, images, files, URLs, forms, API data, or uploaded media.
- What the app should process or decide.
- What the app should output: a page, report, generated image/video/audio, downloadable file, database record, or API response.
- What a successful first version looks like.
- What can be deferred from the minimum viable version.

If the user is still unsure, give 3-5 concrete app directions in `input -> output` form, then ask them to pick or combine one. Example:

- `topic + target audience -> short video script + shot list`
- `uploaded photos -> style-consistent gallery + downloadable ZIP`
- `product description -> landing page copy + SEO title + publish-ready HTML`
- `CSV file -> charts + summary report + export`

## Workflow

1. Detect the target product first:
   - VicroCode website application
   - VicroCode hosted API endpoint
   - VicroCode SKILL package
   - platform resource request (hosted credential, knowledge base, database, model key, file storage)
   If it is an API endpoint, follow `references/api-endpoint-development.md` and do not generate a Flask/FastAPI server, frontend, `/p/{id}` route, `python-proxy` route, SQLite database, or website runtime tree. If it is a SKILL package, follow `references/skill-development-and-publishing.md` and keep its own package shape, review flow, and fee disclosure. If the user asks where a platform capability lives, follow `references/platform-capability-map.md` and guide the user instead of building a workaround.
2. Detect or ask for the target site flavor first:
   - Chinese / domestic site
   - English / global site
3. Detect whether this is:
   - a brand-new website app
   - an existing website app that needs modification, repair, or migration
4. If it is an existing app, audit before redesign:
   - current routes and entry points
   - current backend shape
   - current storage and SQLite paths
   - current AI integration points
   - current publish/deploy assumptions
   - current breakage symptoms
5. Use the VicroCode visual baseline by default: warm off-white surfaces, explicit dark foregrounds, restrained borders, Aether navigation, and readable 14px+ body copy. Read the palette reference before introducing a new visual system.
6. Classify the project:
   - static frontend
   - frontend + Python/Flask
   - frontend + Python + SQLite
   - generation/media workflow
7. If the app includes Python (`v120` 起：**先分析需求，再定版本**):
   - 先读需求与依赖清单（`requirements.txt` / `pyproject.toml` / 代码 import），判断需要哪个版本：老项目（Flask 1.x、旧版 numpy / pandas、`collections.Callable` 这类 3.10+ 已移除的写法）→ `3.9` / `3.10`；常规项目 → `3.10` / `3.11`；新项目或明确要用新语法（`match`、`typing.Self`、`except*`）→ `3.11` / `3.12`。
   - 由你在 `3.9` / `3.10` / `3.11` / `3.12` 里选**一个**并说明理由（哪条依赖 / 哪段代码决定了它），不要把选择权丢回给不懂技术的用户。
   - 用户已经指定了版本就照用户的；用户没有任何环境要求时，**不要为了兼容而降低功能**，而是把对应版本装上：在 VicroCode 桌面端用「设置 → 运行环境」安装 `Python.Python.3.x`（也可以 `winget install -e --id Python.Python.3.x`），装完再继续。
   - 交付给客户的项目要在 `README` / `requirements.txt` 注释里写清目标版本，客户侧缺这个版本时同样自动安装，不要静默回退到系统 Python。
8. Fix pathing and persistence before UI polish:
   - entry route
   - same-origin platform API
   - `python-proxy` routing
   - platform-managed `runtime/storage` and `runtime/*.db`
   - refresh persistence and sync safety
9. Prefer no-SDK implementation for new apps.
10. If the app is an existing project, prefer minimal-compatible changes over unnecessary rewrites.
11. If the app needs AI capability:
   - collect the provider, base URL, endpoint, auth method, model, and capability type first
   - route calls by the provider's real protocol family and endpoint type
   - do not push any platform-managed model API by default
   - when Credential Vault or cloning is required, collect the hosted API identifier instead of asking the user to paste the raw secret into chat or source code
12. If the app needs monetization:
   - distinguish project access/download coin pricing from model API billing
   - explain which actions should charge coins and why
   - make coin deduction happen only after the charged action succeeds
   - if the action fails, do not deduct coins and do not design silent pre-charge behavior
   - propose pricing in coins with clear rationale
13. If the app stores records in files instead of SQLite (JSON / JS / CSV), treat data delivery
   isolation as part of the build, not an afterthought:
   - create `vicrocode.project.json` in the project root and list every runtime data path in
     `runtime_data`; this is what lets the developer upload in one click
   - keep the uploaded copy of every declared file an empty template, never real records
   - resolve all runtime writes to the platform runtime directory, never to a path built from
     `__file__`
   - run `scripts/scan_runtime_data.py <project-dir>` and fix anything it reports before upload
14. If the app is meant to be published on VicroCode:
   - guide the user to `/project-upload-website`
   - then direct them to `/project-manage` for post-upload management
   - when cloning is planned, create each hosted API in `/credential-vault` before upload, replace direct provider calls, remove sensitive files, then run the project rule and API-connectivity check before submitting clone review
15. End with a concrete acceptance check:
   - route correctness
   - refresh survival
   - runtime file placement
   - upload/publish destination
   - language package and locale switching behavior when the app is public-facing
   - AI/model provider config handling
    - hosted API proxy behavior, secret-removal scan, platform API-connectivity results, and clone binding when relevant
    - monetization or charging logic when relevant
    - declared runtime data paths, empty-template contents, and the `scan_runtime_data.py` result when the app uses file storage
16. Always close the loop for an existing or a new project:
    - run `python scripts/vicrocode_deploy.py sync --dir <project> --summary "<what changed>" --files <changed files>` so the change is uploaded automatically and recorded in the project directory;
    - target an existing app with `--id <project id>` (or the `.vicrocode/deploy.json` record) instead of creating a duplicate project;
    - for a first-time upload, ask the user whether to create a new project or upgrade an existing one, and ask for the project ID when they choose to upgrade.

## Managed data resources

For knowledge bases, databases, and account-level managers, follow the detailed ingestion, segmentation, crawler, API, quota, moderation, backup, and UI requirements in [references/knowledge-database-management.md](references/knowledge-database-management.md). Treat it as an implementation contract, not optional product copy.

## Multilingual Project Standard

For public-facing VicroCode tools, guide developers to support the platform language context instead of relying on the platform to translate tool internals at runtime.

Recommended source shape:

```text
locales/
  zh-CN.json
  zh-Hant.json
  en.json
```

Frontend tools should read the runtime language from the parent/platform context:

```js
const locale = window.VICRO_LOCALE || new URLSearchParams(location.search).get("vicro_locale") || "en";
```

Python-backed tools should read the same intent from environment or request/query context when available:

```python
locale = os.environ.get("VICRO_LOCALE") or request.args.get("vicro_locale") or "en"
```

When building or repairing a public tool:

1. Ask the user which app languages to support before implementation unless they already specified it: Simplified Chinese (`zh-CN`), Traditional Chinese (`zh-Hant`), English (`en`), or any combination of those three.
2. Create a `locales/` directory with one JSON file per selected language, named exactly `zh-CN.json`, `zh-Hant.json`, and/or `en.json`; do not create files for unsupported languages.
3. Keep user-facing UI copy in those language files or a clear translation map instead of hardcoding it across HTML, JS, or Python.
4. Provide project metadata in every supported language when possible: title, description, SEO title, SEO description, keywords, usage notes, and FAQ.
5. Avoid putting critical instructions only inside images; if images contain text, provide language-specific variants or nearby accessible text.
6. Clearly declare unsupported languages so the platform upload flow does not over-publish the project to a market it cannot serve.
7. Do not perform heavy AI translation during first page load. Translation extraction, AI draft generation, review, and publish should happen during upload/edit/admin workflows.
8. If only one language is supported, keep the tool functional as-is and let the platform shell/SEO page handle the current site language around it.

## UI Defaults

- If the user has not chosen a visual style, palette, or art direction, default to `docs\VicroCode网站配色统一方案.md` for color and style design. Read that file from the current project/workspace before designing UI; if it is missing, search the workspace for `VicroCode网站配色统一方案.md` and use the nearest matching file.
- Use in-page web overlay components for all user-facing prompts, notices, errors, confirmations, and blocking messages. Do not rely on native browser `alert`, `confirm`, or `prompt`.
- For destructive or sensitive actions such as delete, clear, overwrite, reset, revoke, charge, publish, or irreversible changes, show an in-page confirmation overlay before execution and proceed only after the user explicitly confirms.

## Non-Negotiables

- Prefer platform-hosted capabilities before writing custom integrations: Credential Vault for third-party secrets, AI Model Center for models, knowledge bases for document retrieval, managed databases for structured records, API Endpoint Hosting for reusable HTTP functions, and SKILL packages for reusable agent capability. Read `references/platform-capability-map.md`, guide the user to create the resource in the platform UI, and ask only for the public identifier — never for the raw secret.
- When the user wants a reusable capability packaged for other agents, follow `references/skill-development-and-publishing.md` instead of inventing a new package format.
- Prefer same-origin `/api/...` in production unless the task explicitly requires cross-origin deployment.
- Treat hosted API endpoints as a separate product from website Python projects. Use root workspace files, `handler(payload, context)`, JSON schemas, restricted dependencies, and the API Endpoint Hosting review flow described in `references/api-endpoint-development.md`.
- For Credential Vault integrations, use the project-relative `__vicro_proxy__/{identifier}/{upstreamPath}` contract; do not hardcode a project ID, VicroCode domain, provider secret, or `/api/project-proxy/{id}` into browser code.
- In Python project backends, call the proxy with the platform-injected `VICRO_BACKEND_INTERNAL_URL`, `VICRO_PROJECT_PROXY_PATH`, and `VICRO_PROJECT_PROXY_TOKEN`; never return or log the project proxy token.
- Never send a provider `Authorization`, API-key header, API-key query parameter, Basic password, OAuth client secret, or HMAC secret from project code when the API is managed by Credential Vault. The platform injects authentication after receiving the project request.
- Treat the hosted API identifier as a stable code contract. Preserve it across source updates so clones can bind their own credentials without code changes.
- A project prepared for cloning must not ship `.env`, `.env.*`, private-key files, service-account files, or hard-coded credentials. Run `scripts/check_clone_secrets.py <project-dir>` before upload when the WebCraft package is available.
- The agent-deploy record file (`.vicrocode/deploy.json`) holds the user's `vco-wc-` token and must never be uploaded, committed, or delivered. Keep it local only, add `.vicrocode/` to `.gitignore`, and never copy its contents into project source, logs, or any file that ships.
- The project-local dev log (`.vicrocode/dev-log.md` and `.vicrocode/dev-log.jsonl`) is local-only too: it records every develop / modify / upload action and must never be uploaded, committed, or delivered.
- Never wait for the user to ask for the upload. When you develop or modify a project, finish the pass by running `scripts/vicrocode_deploy.py sync` (or `deploy`) yourself.
- For projects that will be installed locally through OrianX, confirm 「支持 OrianX 本地部署」 and 「可下载源码」 are enabled before saying the project is ready, and keep customer data out of the source tree — an upgrade only preserves `runtime/`, `.venv/`, `node_modules/` and user data.
- Never create a duplicate project when the user wants to upgrade an existing app: use `--id <project id>` or the `.vicrocode/deploy.json` record, and ask for the ID while it is still unknown.
- **NEVER call `window.alert()`, `window.confirm()`, or `window.prompt()` in any app you build or modify.** The desktop shell renders them as a separate native dialog window (purple title bar) that looks nothing like the app — the user explicitly rejects this. Build an in-page overlay (HTML/CSS modal or inline banner inside the page) for every prompt, confirmation, warning, loading state, error, and destructive action instead. If you find existing native `alert/confirm/prompt` calls in a project, replace them with webpage overlays as part of the same change.
- Destructive or sensitive operations must not execute until the user confirms through a webpage overlay.
- Treat `/api/python-proxy/{projectId}/` as the real runtime entry for Python-backed projects.
- Keep platform project database management routes such as `/api/python/database/{projectId}/...` on the same project storage root for upload, confirm, backup, restore, and list operations.
- Treat uploaded project files as source content for `pro/`, not as the platform runtime directory.
- Write runtime outputs under the platform-managed `runtime/` and user-generated files under `runtime/storage/`.
- Write SQLite to the platform-managed `runtime/*.db`, not beside source code.
- For SQLite-backed Python apps, configure connection timeouts and `PRAGMA busy_timeout`, keep transactions short, and make concurrent write conflicts wait or retry transparently instead of surfacing `database is locked` to users.
- Do not pre-create a root `runtime/` folder inside the project source package just to simulate the platform.
- Do not build runtime paths as `Path(__file__).parent / "runtime"` or source-adjacent `runtime/...`.
- For Python apps, resolve read/write runtime paths from the runner environment or runtime working directory, while treating `__file__` as source/pro context.
- If no platform runtime directory is available locally, fall back to the project source directory itself rather than creating a project-external database location.
- If a project needs an initial SQLite template, keep the template `.db` in the uploaded source package and let the runner copy it into `runtime/` on first launch.
- If cached/default uploaded assets can exist as files under `runtime/storage/` or as seed files in the uploaded source package, reconcile those files with SQLite rows before requiring the user to re-upload them. UI previews and backend generation checks must agree.
- If seed/default media assets must survive VicroCode upload filtering, keep a copy in a stable source asset path such as `public/reference_assets/` or `assets/reference_assets/`, not only under source `storage/`. Backend reconciliation may copy these seed assets into runtime-visible `storage/reference_assets/` before validation.
- If platform upload filtering still makes seed/default media unreliable, store required small seed assets as BLOBs in the uploaded source/template SQLite database and let the backend restore them into runtime storage before generation validation.
- For multi-slot cached uploads, also support restoring missing SQLite rows from a complete source or runtime `storage/uploads/*_{slot}.ext` set by copying the selected files into runtime-visible `storage/reference_assets/` before generation validation.
- For staged cached-upload generation flows, do not make generation depend only on cached SQLite rows from earlier upload requests. Before starting generation, submit a request-time snapshot of all required asset files/blobs, or verify the generation endpoint can read the required runtime assets.
- Automatic cached-asset reconciliation must respect explicit user clears, but do not let an old runtime clear marker block seed/default assets that are intentionally shipped in the newly uploaded source package. The clear marker should only block opportunistic restoration from historical runtime/source `storage/uploads` sets until the user uploads a new asset.
- Do not reference `runtime/...` files directly from frontend HTML, script, or asset URLs in the uploaded source package.
- Exclude local runtime artifacts such as `runtime/`, `__pycache__/`, logs, and local temp outputs from the upload bundle unless the user explicitly asks for a local-only package.
- If the project stores records in files instead of SQLite (JSON, JSONL, CSV, `db.js`, `store.js`, `data/`), declare every runtime data path in `vicrocode.project.json` at the project root using the `runtime_data` array. Without this declaration the platform cannot tell data files apart from source files, and the author's records will be delivered to buyers and clone recipients.
- Never upload a source package whose data files already contain the author's real records. Keep the uploaded copy an empty template (`[]`, `{}`, or the seed shape) and let runtime data live in the platform runtime directory.
- Never resolve a runtime data file path from `__file__` or any source-adjacent `pro/` path for writes. Use the runner runtime directory, exactly like `runtime/*.db`.
- Do not mix data literals and helper functions in one JS module. Split logic into `db.js` and data into `data.json`, then declare only `data.json`; the platform cannot safely empty a file that also contains code.
- Run `scripts/scan_runtime_data.py <project-dir>` before upload whenever the app uses file storage, and fix every undeclared path it reports.
- Do not rely on `localStorage` alone for core state.
- Do not use `proxy-project-by-id` as the default runtime path for Python projects.
- Do not hardcode localhost or fixed absolute asset paths into deliverables intended for VicroCode.
- Do not require SDK usage for ordinary website or AI app development.
- Long-running Python-backed requests through `/api/python-proxy/{projectId}/...` must not rely on the default proxy timeout. The default read timeout is 60 seconds unless the request opts into the platform long-timeout path.
- Current VicroCode long-timeout triggers for Python proxy requests are:
  - request header `X-Vicro-Long-Timeout: 1` (also accepts `true`, `yes`, `y`, or `on`)
  - query flag `__vicro_long_timeout=1` (also accepts `true`, `yes`, `y`, or `on`)
  - proxied inner path starts with `/api/ai/`, `/api/script/`, `/api/run-script/`, `/api/run_script/`, `/api/video/generate`, `/api/video/extract-frame`, `/api/video/download-stream`, or `/api/video/download-proxy`
- For image generation/editing, video/audio generation, OCR, large file processing, or any upstream model/API call that can exceed 45 seconds, use one of the long-timeout triggers or implement an async job flow with start/status/result endpoints. Do not expose these workloads only as plain synchronous paths such as `/api/rewrite`, `/api/generate`, or `/api/process` without a long-timeout trigger.
- If Python code uses an upstream provider timeout longer than 60 seconds or retry loops that can exceed 60 seconds, the browser-to-platform request must use the long-timeout trigger or the user will see a platform proxy timeout before the provider returns.
- If the app performs initial async data/media loading after HTML load, send a one-time parent-window readiness signal only after the first usable UI state is rendered. Use `window.parent.postMessage({ type: "vicro-project-ready" }, "*")` defensively, and do not include secrets, internal paths, tokens, or platform implementation details in the message.
- For image-heavy or gallery-style apps, do not assign real `src` URLs to every offscreen image during initial render. Use placeholders plus `data-src` and `IntersectionObserver` or an equivalent list virtualization/pagination strategy. Native `loading="lazy"` is only a supplement and is not enough if project code still writes all real image URLs into `src` at once.
- Image placeholders should be visible in the finished page layout and show a per-image loading state or progress indicator. Load visible images through a small controlled queue instead of allowing all gallery/result images to download at the same time.
- For image-heavy first screens, send the project readiness signal after data and the visible usable state are rendered; do not wait for every gallery/history image to download. Selected, above-the-fold, preview, and lightbox images may load eagerly, but offscreen gallery/result images must be deferred.
- Do not assume the user wants CN or EN routing. Detect it or ask.
- Do not treat an existing project the same way as a greenfield build. Audit first, then patch.
- For file uploads on VicroCode, use visible upload progress and serialize uploads so the next file cannot start until the previous upload has completed and returned a valid JSON response.
- For slow clear/delete actions that affect uploaded media, lock the relevant buttons and show an explicit "clearing/deleting" loading state until the server returns JSON.
- File upload endpoints must return JSON for both success and failure. Do not let upload failures fall through to HTML error pages or raw Python exceptions.
- After saving an uploaded file, avoid fragile "save then immediately subscript a possibly empty row" assumptions. Return a deterministic payload or explicitly handle a missing database row with a JSON error.
- For Python projects, choose the interpreter **after** reading the requirement, the dependency manifest and the imports, and pick exactly one of `3.9`, `3.10`, `3.11`, `3.12` with a one-line reason (dependency constraint, removed API, or required new syntax). Never ask a non-technical user to pick a version for you.
- When the user has no environment requirement, install the version you chose instead of downgrading the feature set: desktop `Settings → Runtime` can install `Python.Python.3.x` (equivalent to `winget install -e --id Python.Python.3.x`), and the delivered client installs the same pinned version on first run.
- Record the pin in the project (`README`, comment in `requirements.txt`, or `python_version` in `vicrocode.project.json`) so the client side and any later clone use the same interpreter. Do not let a project silently fall back to the system Python.
- For coin-charged actions, charge only after the feature, generation, unlock, or download has actually succeeded.
- Do not design default VicroCode monetization flows that pre-deduct coins before success unless the user explicitly asks for a special reservation or escrow-like pattern.
- For Python-backed apps that run inside `/api/python-proxy/{projectId}/`, do not assume VicroCode coin charging requests made from the proxy page will be accepted. If the charge API requires project-page origin, make the charge request from the accessible `/p/{projectId}` parent/top window context, or otherwise use an officially supported project-run-page charge bridge.
- Do not discard a successfully generated result only because a post-success charge call was made from the wrong proxy origin. Fix the charge origin first, then decide whether failed charges should lock, hide, or delete the result.
- For async generation jobs, treat an immediate `404`/`task not found` during polling as a temporary pending state for a bounded grace period. Keep the pending UI visible and retry status/gallery lookup before surfacing failure.
- Do not delete, hide, or permanently fail a generated result only because the first result fetch fails. Keep a retry path and recover from durable output files when available.
- Do not make background generation threads depend only on transient SQLite rows that were just inserted by the request handler. Pass a request-time snapshot of required parameters and runtime file paths into the background worker, and use SQLite as persistence/reporting rather than the only source of truth during the first run.
- For long async media generation, reconcile from durable result artifacts before declaring failure: if `runtime/storage/.../{job_id}.png` or an equivalent completed output exists but SQLite still says `processing`, repair the job status and materialize the gallery/result row from the file.

## Upload Shape

When the project will be uploaded to VicroCode:

1. Keep the source package limited to source assets such as `app.py`, `index.html`, `public/`, `templates/`, `static/`, optional template `.db` files, and `vicrocode.project.json`.
2. Assume the platform will place that source under `User_File/{username}/proname/{project_directory}/pro/`.
3. Assume the platform will create and manage `User_File/{username}/proname/{project_directory}/runtime/` separately at run time.
4. Do not present a project-local root `runtime/` folder as part of the recommended upload structure.
5. For local development, prefer a compatibility path that keeps template/state files inside the project directory when platform runtime is absent, so the uploaded directory still contains the needed initial data.
6. Make sure the uploaded copy of every data file is an empty template. The platform delivers `pro/` to buyers, so anything the author wrote there is delivered too.
7. Include `vicrocode.project.json` even when the app has no file storage (`"runtime_data": []`). It documents the storage decision and keeps the upload page from guessing.

## Agent Deploy (One-Click Upload & Deploy)

When the user finishes a website or Python project and wants it on VicroCode, use the
agent-deploy path instead of sending them to the browser upload page. Read
[references/agent-deploy.md](references/agent-deploy.md) for the full protocol; the short flow is:

1. Run `python scripts/vicrocode_deploy.py preflight --dir <project>` to detect project type, entry files, dynamic data declarations, sensitive files, and size problems. Fix every issue it reports.
2. If no token is configured yet, the script tells the user exactly where to create one (a "智能部署" token, prefix `vco-wc-`). Ask for it once, then run `deploy --token vco-wc-...`; the script stores it in `.vicrocode/deploy.json`.
3. Before uploading, generate the metadata yourself — read the page, write the project name / description / TDK / tags (into `vicrocode.project.json` or via `--title` / `--description` / `--tags`). Then run `python scripts/vicrocode_deploy.py sync --dir <project> --summary "<what changed>" --files <changed files> --version-note "<one-line version note>"`; add `--screenshots a.png,b.png` **only** for a first publish (max 3) or a noticeable UI change, and `--no-screenshot` for ordinary fixes. Do not pass `--version`: the platform increments the patch number automatically (1.0.0 → 1.0.1 → …). `deploy` uploads only, `sync` also records the change locally. The script checks the metadata / screenshots and prints the run URL. Later runs are fully automatic (the token, project id and directory name are read from the record file).
   **Also write 3 FAQ pairs** (`faq` in `vicrocode.project.json`, each `{"question": "...", "answer": "..."}`) that a real user would ask before using the tool — typically: is it free, do I need to install or sign up, does it work on a phone. Answer only from what the app actually does; never invent prices, limits, or features. These become the visible FAQ block plus `FAQPage` structured data on the project page, which is how AI answer engines quote the tool. If you leave them out, the platform generates generic answers from the project's own fields.
4. Upgrade instead of re-create: keep updating the app the record file points at, or pass `--id <project id>` when the user names a project / asks to upgrade an app. With `--id` the upload is strictly an update — a new project is never created. When neither a record nor an ID exists, ask the user whether to create a new project or upgrade an existing one before uploading.
5. Leave a project-local record of the work: `sync`, `deploy`, `run`, `stop` and `metadata` append to `.vicrocode/dev-log.md` (+ `dev-log.jsonl`); write a manual entry with `python scripts/vicrocode_deploy.py log --dir <project> --summary "..." --files a,b`. The dev log is local-only — never upload, commit, or deliver it.
6. For Python projects, the deploy result reports `is_python` and the entry file. The platform refuses to write files while the app is running, so `deploy` **stops the app, uploads, and automatically re-deploys it** when the project was already deployed — you do not need to stop it by hand. On a first-time upload, ask the user whether to bring it online, then run `python scripts/vicrocode_deploy.py run --dir <project>` (which auto-restarts when the app is already live, so new code always takes effect). The platform retries transient failures, and on real failures it returns a structured diagnosis (`PYTHON_MISSING_DEP`, `PYTHON_SYNTAX`, …) plus the log tail so you can fix the code; deterministic failures are not retried blindly.
7. Tell the user the final URL (`https://www.vicoco.cn/p/{id}/` on the CN site, `https://www.vicrocode.com/p/{id}/` on the global site).

Publishing to the public area or the 鬼斧神工 marketplace is an **administrator-reviewed submission**, not
an instant release: `--publish-status approved` only enters the review queue (`review_status=pending`),
and the script prints `[发布状态] 已提交公域 / 鬼斧神工上架审核…请等待审核结果`. Report it as
submitted-and-waiting, tell the user to check `/project-manage` for the review result, and never call it
an upload failure — do not re-upload while the review is pending.

Upload must satisfy the platform rules exactly as the browser upload page does — the same
validation runs on the server. The agent-side script additionally:
- never uploads `.vicrocode/`, `.env*`, `.git/`, `node_modules/`, private keys, or cache/log files;
- refuses single files over 20 MB and total payloads over 90 MB unless forced;
- keeps the record file local and reminds the user to add `.vicrocode/` to `.gitignore`.

The `vco-wc-` token only works against `/api/agent-deploy/v1/*` and only for the token
owner's own projects. Never paste the token into the project source, logs, or any file that
will be uploaded.

## OrianX Local Deployment

Some customers do not use the hosted URL — they install the app on their own computer and run it
with the OrianX desktop agent. That path is called **local deployment** and it changes what you must
prepare before uploading.

### 1. Enable the two switches first

On the project's upload / edit page (or ask the user to tick them once):

- 「支持 OrianX 本地部署」 — adds the 「部署到本地」 button to the project page;
- 「可下载源码」 — local deployment downloads the source package, so it must be downloadable.

Without both, the customer only sees the hosted page. Say this plainly instead of letting the user
discover it after publishing. The deploy script cannot toggle these switches, so confirm them with
the user before you report the project as ready for local deployment.

### 2. What the customer does

The project page copies a prompt like:

```
请帮我把 VicroCode 项目 #120「心理学测评网站」部署到本机。
调用 deploy_project_locally 工具（projectId=120），它会下载源码压缩包、解压到工作区、安装依赖并启动。
```

The desktop agent calls `deploy_project_locally`, which downloads, unpacks, registers the app in
「我的应用」, and starts a Python backend when the project needs one. Never ask the customer to
download the zip and unzip it by hand.

### 3. How upgrades work (no extra work for you)

Every later upload is a normal upgrade:

```bash
python scripts/vicrocode_deploy.py sync --dir . --id <project id> --summary "..." --files a,b
```

The platform repacks the source package, so the project's release version changes. The platform also
increments the project version number on every file update (1.0.0 → 1.0.1 → …) and records the note you
passed with `--version-note`; the edit page's 版本管理 shows it within seconds. Installed clients
compare that version automatically and show a green 「有新版本」 button in front of the address bar;
clicking it downloads the new source over the old files, keeps `runtime/`, `.venv/`, `node_modules/`
and user data, re-installs new Python dependencies, and restarts the backend.

Consequences you must respect:

- An upload is a new version for every installed client. Only upload when the change is meant for
  them; do not re-upload an unchanged project "just to be safe".
- Never store customer data inside the source directory. Upgrades overwrite source files and only
  `runtime/` is preserved — file storage must follow `runtime_data` / `runtime/storage/` rules.
- A project delivered as a standalone app (发布独立应用) keeps the same upgrade ability, because the
  delivered client carries the cloud project link and the last published version.
- The check and the download both need network and a VicroCode login on the customer machine. Do not
  promise offline upgrades, and if the download is rejected, tell the customer to buy / unlock the
  source on the project page first.

## File-Storage Data Safety

When records live in JSON / JS / CSV files instead of SQLite:

- The platform's rule is the same as for SQLite: `pro/` holds a template, `runtime/` holds the live data, and only `pro/` is delivered.
- Declare the paths in `vicrocode.project.json` so the upload page auto-fills
  `dynamic_data_paths` and the developer uploads in one click.
- Before delivery the platform replaces each declared file with the author's uploaded
  content (or an empty template when no baseline exists), backs the author's data up to
  `User_File/_dynamic_data_backups/`, and never modifies the author's own folder.
- At runtime the platform copies the templates into `runtime/` and redirects reads/writes of
  those paths from `pro/` to `runtime/`.
- Read [references/runtime-data-and-cloning-isolation.md](references/runtime-data-and-cloning-isolation.md)
  for the full contract, recommended project shapes, and the acceptance checklist.

## AI Integration Guidance

- Do not default to VicroCode's own model API.
- Ask the user which provider or relay they want to use.
- Collect the exact integration inputs before implementation.
- When the user has not provided credentials or provider details, stop and ask for them instead of fabricating defaults.
- Respect provider-specific auth and payload formats.

## Pricing Guidance

- For project monetization, explain which user actions should consume coins and why.
- Default to post-success charging, not pre-execution charging.
- For model API billing, prefer template-style pricing guidance, not ad hoc per-model guessing.
- Use coin language explicitly. The platform convention is `100 coins = 1 RMB`.
- Distinguish:
  - fixed project price or feature charge
  - upstream AI/model usage billing

## Legacy Charge Guidance

If the user explicitly wants in-project VicroCode coin charging:

1. Reuse `public/sdk/vicrocode-sdk-v001.js` or `public/sdk/vicrocode-sdk-v002.js`.
2. Keep the charge logic separate from general business API design.
3. Assume `verify-user` only returns login basics, not balance.
