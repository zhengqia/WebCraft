WebCraft v135（1.3.5）预检、指定文件和实际上传共用最终清单，自动排除静态站开发目录中的辅助 Python 脚本，保留声明的后端入口。已绑定项目只能更新原地址，确认删除云端项目后才能新建。过滤本地数据、密钥与运行文件，上传与部署分开报告。

WebCraft v132（正式版 1.3.2）上传时按文件内容给 CSS/JS 引用自动加版本号：改名后的静态资源一发布就绕过 CDN 七天缓存，不再出现「已上传但云端还是旧界面」。同时忽略隐藏的临时探针及测试截图，避免静态网站被误识别为 Python 应用；上传回执仅表示平台已接收文件，不代表页面已可用。

WebCraft 1.3.2 adds content-hashed version query strings to CSS/JS references at upload time, so re-publishing bypasses the seven-day CDN cache instead of showing a stale page.

WebCraft 1.3.0 excludes hidden diagnostic scripts and test screenshots during upload so static sites are not mistaken for Python apps. Upload acceptance does not confirm runtime availability.

WebCraft v129（正式版 1.2.9）修复上传流程的两个真实事故：部署脚本自动忽略 `.vco-home/`、`pip/cache` 与 `.tmp_*` / `_tmp_*` 等临时探针文件（不再需要人工 `--only` 排除）；上传时会自动补全 `index.html` 相对引用但漏传的本地资源（如 `assets/vco-theme.css`）并提示缺失文件；上传成功后直接结束发布任务，不再反复读文件 / 探测线上页面。

<img width="1152" height="360" alt="logo" src="https://github.com/user-attachments/assets/fc5b63ef-7fff-403f-a980-0a7839ba2fde" />

## SKILL简介
一句话开发并上传到VicroCode环境，不再烦技术选型和各种费用。

您不需要考虑技术选型，不需要考虑服务器、部署方法、备案、申请支付通道等，只需发挥您的创造力，开发出让客户喜欢的应用即可。

几乎没什么成本，也没什么技术负担。

支持安装在Claude Code/Codex/OpenClaw/Hermes/Coze等多种智能体中。

新版 WebCraft 支持 VicroCode 密钥托管与克隆开发：编程助手可以把项目中的 API Key、Bearer Token、OAuth2、HMAC 等认证改为平台代理调用，使用稳定的项目内标识码，克隆后由每位使用者绑定自己的密钥，无需修改源码或项目 ID。技能还包含克隆前敏感文件/硬编码密钥预检。

WebCraft v101 新增 API 端点托管开发规范：明确 `handler(payload, context)`、输入输出 Schema、受限工作区文件、国内镜像依赖安装、密钥托管、安全扫描、测试、版本审核和 `vco_api_` 调用流程，避免把 API 工具误做成 Flask 网站或访问服务器目录。

WebCraft v102 新增知识库、数据库与后台资源管理规范：覆盖 LanceDB 多格式解析、图片描述/原图模式、Excel 转 Markdown、AI 自动分段与计费、网页爬虫库、知识库 API、SQLite 一致性备份、统一账号配额、管理员封锁申诉，以及暗色和移动端验收要求。详见 `references/knowledge-database-management.md`。

WebCraft v103 新增 VicroCode 新手平台手册：Aether 视觉默认值、知识库/数据库/文件/Python 管理器配置、模型中心与托管 API 路由、运行期持久化、上传/发布/克隆流程、SEO 与多语言验收清单。详见 `references/vicrocode-platform-playbook.md`。

WebCraft v104 新增「运行期数据文件」交付隔离规范：用 JSON / JS / CSV 存数据的项目必须在项目根放 `vicrocode.project.json` 声明 `runtime_data`、上传副本必须是空模板、运行期写入必须落在平台 runtime 目录，并新增 `scripts/scan_runtime_data.py` 一键预检。这样开发者用 AI 生成的项目可以一键上传，作者的数据不会随克隆或源码包交付给他人。详见 `references/runtime-data-and-cloning-isolation.md`。

WebCraft v105 新增「智能体一键上传与自动部署」：开发智能体用「我的令牌 - 智能部署」生成的 `vco-wc-` 令牌即可免浏览器登录上传/更新项目（标题、描述、TDK 自动生成），Python 项目可一键自动部署并返回网址，部署失败会返回结构化原因与日志尾部；本地记录文件 `.vicrocode/deploy.json` 永不上传、也不随源码交付。详见 `references/agent-deploy.md`。

WebCraft v106 统一令牌前缀：智能部署令牌由 `sk-wc-` 调整为 `vco-wc-`，数据库令牌由 `vco_YYYYMMDD_` 调整为 `vco-data-`（旧前缀令牌继续可用）。

WebCraft v107 修正智能体部署流程，解决三个会导致「改了代码但网址没变」的隐蔽问题：平台在项目运行中不允许写入文件，`deploy` 现在会先停止项目、上传后自动重新上线；上传幂等键改为每次请求唯一（此前按内容推导，重复上传会被平台当成重复请求，返回成功却不写文件）；Python 启动失败时改为从进程日志诊断真实原因，缺依赖、语法错误等确定性故障不再盲目重试，并返回修复建议与日志尾部。

WebCraft v108 新增「改完自动上传、按 ID 升级与开发记录」：每次用技能开发或修改项目后，智能体会自动执行 `sync` 把新版本上传，不再等用户说「上传」；上传时可传 `--id 项目编号` 只更新指定应用、绝不新建项目（也可沿用 `.vicrocode/deploy.json` 里记住的项目 ID）；每次改动与上传都会追加写入项目目录的 `.vicrocode/dev-log.md`（另附 `dev-log.jsonl`），方便回顾「什么时候改了什么、有没有传上去」。该记录只存本地，不会上传、也不会随源码交付。详见 `references/agent-deploy.md`。

WebCraft v109 把技能扩展成「平台能力总入口」：新增 `references/platform-capability-map.md`（平台能力对照表——密钥托管、知识库、数据库、模型中心、API 端点、文件管理、技能发布分别对应哪个创建入口、需要向用户索要什么、代码怎么接、用哪一类令牌，并给出引导用户的标准话术），以及 `references/skill-development-and-publishing.md`（按平台规则开发与发布 SKILL 包——导入方式、包规范、审核校验项、收费披露与自动检测、购买下载、远程 zip + json 自更新发布）。同时把「改完自动上传、按 ID 升级、项目目录开发记录」写进主流程与对话模板，使技能既能开发网站与 Python 项目，也能按平台规则开发 API 与 SKILL，并主动引导用户托管密钥、创建知识库与数据库。

WebCraft v110 让上传「全自动填表」：上传项目时**项目名、描述、TDK、标签**都会自动生成（先看你在 manifest 里写了什么，其次读页面 `<title>`、meta、正文与可见文本，最后本地兜底推导，字段长度与平台限制一致），并且**自动生成 3 张截图**（桌面 1440x900 / 平板 1024x768 / 手机 390x844，用本机 Chrome 或 Edge 无头截图，先经临时本地 HTTP 服务再截，缓存到 `.vicrocode/screenshots/`，源码没变就复用）。想自己接手也可以：`--screenshots a.png,b.png` 提供图片、`--no-screenshot` 跳过、`--browser` 指定浏览器，`screenshot` 子命令还能给已上线网址补图。另外新增 `scripts/selftest.py` 发版自检（包结构、版本一致性、脚本语法、令牌扫描、元数据与截图链路，一条命令跑完）。

WebCraft v111 校正分工与发布策略：明确「项目名 / 描述 / TDK / 标签 / 截图」由**智能体自己生成**（读页面、写文案、自己截图），脚本只负责检查缺项并上传，`--auto-metadata` / `--auto-screenshot` 仅作应急兜底；上传前用 `preflight --dry-run` 自查，缺什么会明确列出 `[待生成]` 项。发布策略也写清楚了：**新项目默认保存为草稿**（不公开），**更新已有项目保持原有状态**（草稿在更新文件时被平台自动升为私域，脚本会把这条提示转达给用户），只有用户明确要求提交到公域 / 鬼斧神工市场时，才设置 `--publish-status approved`。

WebCraft v112 支持「按项目名更新」：除了 `--id 1234`，现在也可以 `--project-name my-tool` 用项目目录名定位老项目更新。脚本会先向平台确认这个名字是否属于当前账号：匹配到就明确提示「匹配到老项目 my-tool → #777，本次为更新」并把项目 ID 记进本地记录；**匹配不到就直接报错停下（不会悄悄新建重复项目）**，并提示你去 `/project-manage` 核对目录名、改用 `--id`，或确实要新建时加 `--create`。`--project-name` 对 `run` / `status` / `stop` / `metadata` 同样有效。

WebCraft v113 说清「提交公域 / 鬼斧神工 = 等管理员审核」：上传到公域或鬼斧神工市场**只是提交上架审核**，平台会把项目记为「审核中」（`review_status=pending`），审核通过后其他用户才能看到。脚本（`deploy` / `metadata`）现在会明确打印「已提交公域 / 鬼斧神工上架审核：管理员审核通过后其他用户才能看到，这是正常流程，不是上传失败，请等待审核结果（`/project-manage` 可查看审核状态），审核期间不要重复上传」，避免智能体把「还没出现在市场里」误判成上传失败而反复重传；主流程、`references/agent-deploy.md`、`references/pricing-and-publish.md`、`references/vicrocode-platform-playbook.md` 与对话模板也都写明了这条规则。

WebCraft v114 要求上传时**必须写 3 条常见问题（FAQ）**：在 `vicrocode.project.json` 里加 `faq` 数组，每条形如 `{"question": "...", "answer": "..."}`，问的必须是真实用户在用这个工具之前会问的问题（要不要钱、要不要安装/注册、手机上能不能用），答案只能来自应用的真实行为，**不许编造价格、额度或功能**。这 3 条问答会渲染成项目页上可见的「常见问题」区块，同时输出 `FAQPage` 结构化数据——这是 AI 搜索（ChatGPT / Perplexity / 谷歌 AI 摘要）引用一个工具的主要依据。没写的话平台会用项目自身字段生成通用问答，效果明显更差。规范见 `SKILL.md` 上传流程第 3 步与 `references/agent-deploy.md`。

WebCraft v116（正式版 1.1.6）补齐技能包发布所需的元数据：`SKILL.md` 中写明版本号（SemVer 格式，如 `1.1.6`）以及中英文展示名与中英文描述，把技能包上传到会对这些字段做校验的平台时可以直接通过；字段清单见 `references/skill-development-and-publishing.md`。

WebCraft v117（正式版 1.1.7）精简技能包内容：压缩包里只保留技能本体——`SKILL.md`、`agents/openai.yaml`，以及 `scripts/`、`references/`、`assets/` 目录；插件市场清单、README、版本文件这类与运行无关的文件不再打包。包更小、结构更干净，也更容易通过平台的导入校验。

WebCraft v118（正式版 1.1.8）让技能包里的自检脚本在缺少仓库文件时也能正常跑：安装后的包只有技能本体，`scripts/selftest.py` 会自动跳过版本一致性检查（改为读取 `SKILL.md` 里的版本号），不再因为找不到 `VERSION`、`marketplace.json`、`README.md` 而报错。

WebCraft v124（正式版 1.2.4）补上「客户身份」的既有能力：项目页可直接 `POST /api/charge/verify-user`（同源、带 Cookie）拿到 `is_logged_in / username / nickname`，做管理后台时不用再让用户选「怎么识别客户」；只有本地部署没有平台登录态时才退回后台自己的账号。规则见 `references/management-backend.md` 与 `references/platform-capability-map.md`。

WebCraft v123（正式版 1.2.3）补上**关联项目与统一管理后台**的做法：用户一次关联多个已有项目、要一个统一后台时，先读项目、再**一次只问一个问题**确认管什么 / 谁登录 / 怎么登录 / 限不限时长 / 收不收费 / 哪些逻辑要脱敏，给出方案并等用户确认后再开发；需要保护的核心逻辑用 `vicrocode_publish_asset.py tool` 做成平台 API 工具。规则见 `references/management-backend.md`。

WebCraft v122（正式版 1.2.2）把上传截图和版本号规则收紧：首次发布最多 3 张（桌面 + 手机），后续只有界面明显变化才换图，常规修复用 `--no-screenshot` 复用旧图；版本号不再手传 `--version`，由平台自动递增，每次上传带一行 `--version-note` 说明改了什么。

WebCraft v121（正式版 1.2.1）补上**支持 OrianX 本地部署**的完整引导：上传前确认「支持 OrianX 本地部署」与「可下载源码」两个开关都打开；客户在项目页拿到提示词后由桌面端 `deploy_project_locally` 下载源码、解压、装依赖并启动；作者以后用 `sync --id <项目号>` 升级上传，客户的应用地址栏前会自动出现绿色「有新版本」按钮，点一下就能把最新源码覆盖到本地（保留 `runtime/`、`.venv/`、`node_modules/` 和用户数据，补装新增依赖并重启后端）。发布过独立应用的客户同样能升级。规则见 `SKILL.md` 的「OrianX Local Deployment」与 `references/agent-deploy.md` 第 13 节。

WebCraft v120（正式版 1.2.0）把 Python 版本从「固定默认」改成「先分析再选」：接活后先读需求、依赖清单（`requirements.txt` / `pyproject.toml`）与代码 import，再从 `3.9` / `3.10` / `3.11` / `3.12` 里选一个并说明理由；用户已经指定版本就照用户的，用户没有任何环境要求时不再为了兼容而降功能，而是直接把选定版本装上（桌面端「设置 → 运行环境」或 `winget install -e --id Python.Python.3.x`）。版本会写进项目并在客户侧沿用同一版本，不再静默回退到系统 Python。规则见 `SKILL.md` 第 7 步与 `references/version-and-site-selection.md`。

WebCraft v119（正式版 1.1.9）新增**上传 SKILL 包**与**上传 API 工具**两项能力：`scripts/vicrocode_publish_asset.py` 用同一个智能部署令牌（`vco-wc-`）把做好的 SKILL 目录 / ZIP 传成草稿，或把项目里值得保护的核心逻辑发布成平台托管的 API 工具（`handler(payload, context)`）；配合密钥托管，交付出去的源码里只留调用代码，算法和上游密钥都留在平台侧。规范与命令见 `references/upload-skill-and-api-tool.md`。





## About SKILL
Develop and upload to VicroCode in one sentence — no more stressing over tech stack decisions and endless costs.

You don't need to worry about technology choices, servers, deployment methods, ICP filing, or payment gateway applications. Just unleash your creativity and build applications your customers will love.

Virtually no cost, and virtually no technical burden.

Supports installation in Claude Code, Codex, OpenClaw, Hermes, Coze, and other agents.

WebCraft also supports VicroCode Credential Vault and clone-ready development. Coding assistants can replace API keys, bearer tokens, OAuth2, HMAC, and other direct authentication with the platform proxy, use stable in-project identifiers, and let each clone owner bind a separate credential without source or project-ID changes. A local clone-secret preflight is included.

WebCraft v101 adds a dedicated API Endpoint Hosting contract covering `handler(payload, context)`, input/output schemas, root-only workspace files, domestic-mirror dependency setup, credential protection, security checks, testing, version review, and consumer `vco_api_` invocation. This prevents hosted tools from being incorrectly built as Flask websites or from touching server directories.

WebCraft v102 adds knowledge-base, database, and admin resource management rules: LanceDB multi-format parsing, image description/original modes, Excel-to-Markdown, AI segmentation and billing, web crawling libraries, knowledge-base APIs, consistent SQLite backups, unified account quotas, admin block appeals, plus dark-mode and mobile acceptance checks. See `references/knowledge-database-management.md`.

WebCraft v103 adds the VicroCode beginner platform playbook: Aether visual defaults, knowledge-base/database/file/Python manager setup, model-center and hosted-API routing, runtime persistence, upload/publish/clone flow, SEO and multilingual acceptance checks. See `references/vicrocode-platform-playbook.md` and `references/knowledge-database-management.md`.

WebCraft v104 adds the runtime data delivery isolation contract: projects storing records in JSON / JS / CSV files must declare every runtime data path in `vicrocode.project.json`, upload empty templates instead of real records, and resolve runtime writes to the platform runtime directory. A new `scripts/scan_runtime_data.py` preflight catches undeclared data files, so an AI-built project can be uploaded in one click without leaking the author's data to clone recipients or source buyers. See `references/runtime-data-and-cloning-isolation.md`.

WebCraft v105 adds one-click agent upload and auto-deploy: a `vco-wc-` 智能部署 token lets the coding agent upload or update a project without a browser login (title, description and TDK are generated automatically), deploy Python projects online with automatic retries and structured failure diagnosis, and report the run URL. The local `.vicrocode/deploy.json` record is never uploaded or delivered. See `references/agent-deploy.md`.

WebCraft v106 unifies token prefixes: the agent-deploy token moves from `sk-wc-` to `vco-wc-`, and the standalone-database token from `vco_YYYYMMDD_` to `vco-data-` (legacy prefixes keep working).

WebCraft v107 hardens the agent deploy flow against three silent "code changed but the site did not" failures: the platform refuses file writes while an app is running, so `deploy` now stops the project, uploads, and automatically brings it back online; the upload idempotency key is now unique per request (content-derived keys made repeat uploads return a cached success without writing files); and Python startup failures are diagnosed from the process log, so deterministic problems such as a missing dependency or a syntax error are no longer retried blindly and come back with a fix suggestion plus the log tail.

WebCraft v108 adds automatic post-change upload, upgrade-by-ID, and a project-local dev log: after every develop or modify pass the agent runs `sync`, so the new version is uploaded without the user asking again; passing `--id <project id>` upgrades that app only and never creates a duplicate (the ID remembered in `.vicrocode/deploy.json` keeps working too); and each change plus its upload result is appended to `<project>/.vicrocode/dev-log.md` (plus `dev-log.jsonl`) so the local history stays complete. The dev log is local-only and is never uploaded, committed, or delivered. See `references/agent-deploy.md`.

WebCraft v109 turns the skill into a platform capability front door: it adds `references/platform-capability-map.md` (which platform capability to use for third-party secrets, models, document retrieval, structured records, reusable HTTP functions, file storage and skill publishing — with the creation entry point, the identifier to ask the user for, the runtime contract and the token prefix, plus the standard guidance wording) and `references/skill-development-and-publishing.md` (developing and publishing a VicroCode SKILL by the platform rules: import paths, package shape, review checks, fee disclosure and auto-detection, purchase/download, and the remote zip + json self-update release). The automatic post-change upload, upgrade-by-ID and project-local dev log are now part of the main workflow and the dialogue template, so the skill covers website and Python projects as well as platform-style APIs and SKILLs, and always guides the user to hosted credentials, knowledge bases and databases instead of workarounds.

WebCraft v110 makes upload self-filling: the project name, description, TDK and tags are generated automatically (manifest value first, then the page `<title>` / meta tags / visible text, then a local fallback, with the platform field limits), and three screenshots (desktop 1440x900, tablet 1024x768, mobile 390x844) are captured with the local Chrome or Edge through a temporary local HTTP server, cached in `.vicrocode/screenshots/` and reused while the source is unchanged. You can still take over with `--screenshots a.png,b.png`, `--no-screenshot` or `--browser <path>`, and the `screenshot` subcommand captures a live URL on demand. A new `scripts/selftest.py` runs the release self-check (package shape, version consistency, script syntax, token scan, metadata and screenshot pipeline) in one command.

WebCraft v111 clarifies the division of labour and the publishing rules: the project name, description, TDK, tags and screenshots are explicitly **the agent's own deliverable** (read the page, write the copy, capture the images), while the script only reports what is missing and uploads — `--auto-metadata` / `--auto-screenshot` are emergency fallbacks, and `preflight --dry-run` prints a `[待生成]` checklist. Publishing follows the platform default: a new project is saved as a draft, updating an existing project keeps its current status (a draft that receives file updates is auto-promoted to private, and that warning is passed on to the user), and `--publish-status approved` is only used when the user explicitly asks to publish to the public area or the marketplace.

WebCraft v112 adds upgrade-by-project-name: besides `--id 1234`, you can now run `--project-name my-tool` to target an existing app by its project directory name. The script first asks the platform whether that name belongs to the account — a match prints `[匹配到老项目] my-tool → #777` and stores the ID in the local record, while a miss **stops with an error instead of quietly creating a duplicate** and points the user to `/project-manage`, `--id`, or `--create` when a new project really is wanted. `--project-name` also works with `run` / `status` / `stop` / `metadata`.

WebCraft v113 states clearly that publishing to the public area or the 鬼斧神工 marketplace is an **administrator-reviewed submission, not an instant release**: the platform records the project as `review_status=pending` and other users only see it after approval. `deploy` and `metadata` now print "已提交公域 / 鬼斧神工上架审核：管理员审核通过后其他用户才能看到，这是正常流程，不是上传失败，请等待审核结果（/project-manage 可查看审核状态），审核期间不要重复上传", so the agent no longer mistakes a project that has not appeared in the marketplace yet for a failed upload and re-uploads it. The main workflow, `references/agent-deploy.md`, `references/pricing-and-publish.md`, `references/vicrocode-platform-playbook.md` and the dialogue template carry the same rule.

WebCraft v114 requires three FAQ pairs on every upload: add a `faq` array to `vicrocode.project.json`, each entry shaped like `{"question": "...", "answer": "..."}`. The questions must be the ones a real visitor asks before using the tool (is it free, do I need to install or sign up, does it work on a phone), and the answers may only restate what the app actually does — never invent prices, quotas or features. They render as a visible FAQ block on the project page and as `FAQPage` structured data, which is how AI answer engines (ChatGPT, Perplexity, Google AI Overviews) quote a tool. Without them the platform generates generic answers from the project's own fields, which perform noticeably worse. See step 3 of the upload workflow in `SKILL.md` and `references/agent-deploy.md`.

WebCraft v116 (version 1.1.6) completes the metadata a published skill package needs: `SKILL.md` now declares the version in SemVer form (`1.1.6`) together with Chinese and English display names and descriptions, so the package passes platforms that validate those fields. See `references/skill-development-and-publishing.md`.

WebCraft v117 (version 1.1.7) trims the archive down to the skill itself: `SKILL.md`, `agents/openai.yaml`, and the `scripts/`, `references/` and `assets/` folders. Plugin-marketplace manifests, the README and version files are no longer shipped, so the package is smaller, cleaner and easier for platforms to import.

WebCraft v118 (version 1.1.8) makes the shipped self-check work in an installed package that has no repository files: `scripts/selftest.py` now skips the version-consistency checks and reads the version from `SKILL.md` instead of failing on a missing `VERSION`, `marketplace.json` or `README.md`.

WebCraft v120 (version 1.2.0) turns the Python version from a fixed default into a decision: the skill first reads the requirement, the dependency manifest (`requirements.txt` / `pyproject.toml`) and the imports, then picks exactly one of `3.9`, `3.10`, `3.11`, `3.12` and states why. A version the user asked for wins; when the user has no environment preference the skill installs the chosen interpreter (desktop `Settings → Runtime`, or `winget install -e --id Python.Python.3.x`) instead of dropping features for compatibility. The pin is written into the project and reused on the client side, so nothing quietly falls back to the system Python. See step 7 in `SKILL.md` and `references/version-and-site-selection.md`.

WebCraft v119 (version 1.1.9) adds **SKILL package upload** and **API tool upload**: `scripts/vicrocode_publish_asset.py` uses the same 智能部署 token (`vco-wc-`) to push a finished SKILL folder / ZIP as a draft, or to publish the core logic of a project as a platform-hosted API tool (`handler(payload, context)`). Combined with Credential Vault, the delivered source keeps only the call code while the algorithm and upstream keys stay on the platform. See `references/upload-skill-and-api-tool.md`.




## 安装方法
复制这个给Agent：
```
请帮我安装这个技能：https://github.com/zhengqia/WebCraft
```

### Installation
Copy this to your Agent:
```
Please install this skill: https://github.com/zhengqia/WebCraft
```


## VicroCode介绍
VicroCode是一个轻量级应用部署代码托管平台，告别昂贵服务器和复杂的部署！

您可免费部署您的应用，迅速验证项目可行性。

支持HTML+JS+CSS+Python+SQLite，提供网页应用管理器、Python管理器、SQLite数据库在线管理器等实用工具，零门槛轻松操作。免复杂配置实现代码快速部署发布，搭建优质代码流通生态，助力开发者实现技术变现，让每段代码都能迸发商业与实用价值。

开箱即用，免部署、免服务器、免备案、免申请支付通道，支持接入AI智能体、通用管理系统、游戏等多种项目。

并提供多种变现通道，你免费上传，我帮你卖！

国内站：https://www.vicoco.cn

海外站：https://www.vicrocode.com

<img width="300" height="300" alt="企微2" src="https://github.com/user-attachments/assets/1d67afca-d8a9-4e9e-8758-969182a5f785" />

联系我

<img width="300" height="300" alt="qrcode_for_gh_be0e834eba94_344" src="https://github.com/user-attachments/assets/f42a4517-0066-42b0-ba9b-93a5ec202e1c" />

关注公众号


## About VicroCode
VicroCode is a lightweight application deployment and code hosting platform — say goodbye to expensive servers and complicated deployments!

Deploy your applications for free and quickly validate project viability. It supports HTML + JS + CSS + Python + SQLite, and comes with practical tools like a web app manager, Python manager, and SQLite database online manager — zero barrier to entry.

Achieve rapid code deployment and publishing without complex configuration, build a quality code distribution ecosystem, and help developers monetize their skills — letting every piece of code unleash its commercial and practical value.

Ready to use out of the box — no deployment, no servers, no ICP filing, no payment gateway applications required. Supports integrating AI agents, general-purpose management systems, games, and more.

It also offers multiple monetization channels — you upload for free, we help you sell!

website:https://www.vicrocode.com

