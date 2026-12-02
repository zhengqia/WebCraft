# 上传 SKILL 与 API 工具（2026-11-29）

什么时候读这份文件：

- 用户要把一个已经做好的能力打包成 **SKILL** 交给平台（自己的账号，不上架也行）；
- 用户要把项目里**值得保护的核心逻辑**做成平台托管的 **API 工具**（HostedEndpoint），
  前端只调接口，密钥放平台的「密钥托管」里；
- 用户说「把这个核心算法做成接口」「别把密钥写在前端」「卖源码但不想把算法给出去」。

这两件事以前只能在网页工作区里手工做，现在智能体可以一条命令完成，用的是**同一个
`vco-wc-` 智能部署令牌**（见 [agent-deploy.md](agent-deploy.md)），不需要浏览器登录。

---

## 1. 两条命令

```bash
# SKILL（目录里必须有 SKILL.md）
python scripts/vicrocode_publish_asset.py skill --dir ./my-skill

# API 工具（目录里必须有 main.py，且定义 handler(payload, context)）
python scripts/vicrocode_publish_asset.py tool --dir ./my-api-tool --visibility private

# 令牌自检（会打印能力清单：skill_upload / api_tool_upload）
python scripts/vicrocode_publish_asset.py whoami --dir .
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--dir` | 要上传的目录 |
| `--token` / `--record` | 令牌；不传就读环境变量 `VICROCODE_DEPLOY_TOKEN`，再退到 `--record` 指向的 `.vicrocode/deploy.json` |
| `--id 42` | 更新已有的 SKILL / API 工具（不会建副本） |
| `--slug` | 按 slug 更新；新建时用它作为唯一标识 |
| `--name` / `--description` | 覆盖自动读到的名称 / 描述 |
| `--zip a.zip` | SKILL 直接传现成 ZIP（默认是把目录里的文本文件逐个传） |
| `--visibility private\|unlisted\|public` | API 工具的可见性，默认 `private` |
| `--dry-run` | 只检查文件与参数，不联网 |

令牌解析顺序、站点解析顺序与 `vicrocode_deploy.py` 完全一致。**令牌只在本机流动**：
不要打印、不要写进 SKILL / 代码 / 日志 / 回答里。

---

## 2. 平台对 SKILL 包的硬规则

上传接口（`/api/agent-deploy/v1/skills/`）和网页 `/skills/upload/` 用同一套校验，以下不满足会直接报错：

- 必须有 `SKILL.md`，frontmatter **只能有 `name` 和 `description`**；
  `name` 只能是小写字母、数字、连字符（`^[a-z0-9]+(-[a-z0-9]+)*$`，≤64 字符）。
- 只允许这些路径：`SKILL.md`、`agents/openai.yaml`、`scripts/`、`references/`、`assets/`。
- 只允许这些扩展名：`py/md/txt/json/yaml/yml/toml/ini/cfg`，必须是 UTF-8。
- 最多 300 个文件，解压后 ≤30MB；不许 `README.md` / 安装指南 / CHANGELOG 这类冗余文档。
- 代码里不能出现明文的 `vco_api_` 令牌、支付集成、`api_key` 授权字段（扫描不通过会拦）。

上传成功 = **草稿**。要上架市场，还要在在线工作区里跑测试、提交审核（管理员审核通过才公开）。
报告时这么说：「已上传为草稿；要上架需要在工作区测试通过后提交审核，审核通过后其他用户才能看到」。

---

## 3. 平台对 API 工具的硬规则

上传接口（`/api/agent-deploy/v1/api-tools/`）创建的是 `HostedEndpoint` 草稿：

- `main.py` 必须定义 `def handler(payload: dict, context: dict) -> dict`；
- 可带 `input.schema.json` / `output.schema.json`（没有就按 `{"type": "object"}`）；
- 依赖只能用平台受限依赖清单里的库，运行时有超时（默认 15 秒，可配到 30 秒）；
- **上游密钥不要写进代码**：到「密钥托管」建凭证、绑定到这个 API 工具，
  运行时由平台注入（`build_endpoint_proxy_handler`），代码里只引用托管标识；
- 调用方用 `vco_api_` 令牌调 `POST /api/v1/tools/<slug>/invoke/`，
  **不要**把 `vco-wc-`（智能部署令牌）当调用令牌；
- 创建后是草稿：要发布版本、提交审核，才在市场上可被其他账号调用。

---

## 4. 推荐做法：项目 + API 工具 + 托管密钥

用户卖自己开发的应用时，最怕核心算法随前端源码一起交付。标准拆法：

1. **核心逻辑抽成 API 工具**：把算法 / 提示词拼装 / 数据源组合写进 `api-tool/main.py`
   的 `handler`，用 `tool` 命令上传（`--visibility private`）。
2. **密钥托管**：在「我的 API 工具 → 密钥托管」建凭证并绑定到这个工具；
   项目代码里调用平台接口时只带调用令牌，不接触上游密钥。
3. **项目改成调接口**：前端 / Python 后端改成 `POST /api/v1/tools/<slug>/invoke/`，
   令牌用「我的令牌」里普通的 `vco_api_` 令牌（绑定到该工具）。
4. **上传项目**：`vicrocode_deploy.py sync/deploy` 把项目本身传到平台。
5. **说明交付边界**：告诉用户「源码里只有调用代码，核心逻辑和密钥都在平台侧；
   克隆 / 交付不会带出算法」。

在给用户报告时写清楚三件事：工具 slug、调用地址、还需要他在网页上点哪一步（发布版本 / 绑定密钥）。

---

## 5. 常见错误码

| code | 含义 | 处理 |
|---|---|---|
| `VIP_REQUIRED` | 账号等级不够（上传 SKILL / API 工具需要超级个体及以上） | 告诉用户升级，或先只上传项目 |
| `SKILL_SCAN_FAILED` | 包内容不符合规范 | 看返回的 `scan.findings` 逐条改 |
| `SKILL_VERSION_REVIEW_PENDING` | 这个 SKILL 有版本正在审核 | 等审核结果，别重复上传 |
| `ENDPOINT_HANDLER_MISSING` | 代码里没有 `handler(payload, context)` | 补上函数再传 |
| `ENDPOINT_UNEDITABLE` | 工具在审核中或已停用 | 到网站处理状态后再更新 |
| `TOKEN_QUOTA_EXCEEDED` | 今日上传次数用完 | 等次日或提高令牌限额 |

---

## 6. 本地记录

- 上传成功会在 `<目录>/.vicrocode/asset.json` 记下 `kind / id / slug / status`，
  以后同名目录直接跑命令就是**更新**，不会建副本。
- `.vicrocode/` 只在本机，永远不要上传、提交或打包进交付物。
