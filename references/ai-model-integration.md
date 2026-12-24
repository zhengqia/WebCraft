# AI Model Integration

Load this file whenever the app needs AI or model capability.

## 1. Default Strategy

Inside VicroCode / OrianX, default to the **platform model center** through the built-in `modelhub` skill, not to a self-hosted or third-party key:

1. Read `modelhub/SKILL.md` and its desktop section.
2. **Development-time calls** (testing a prompt / model while building): if the desktop user is already logged in, use `python scripts/vico_desktop_model.py whoami` / `chat`. It identifies the user via `POST /api/charge/verify-user` and never prints the key. Do not ask the user to register a third-party provider or paste a key.
3. **Runtime calls inside the delivered app**: use the platform model gateway (`/api/gateway/v1/...`) with a Credential Vault slot or a project-scoped key injected by the platform. Never ship a raw `sk-...` key in front-end code.
4. Only fall back to the user's own provider when they explicitly ask for it, or when the platform model center cannot serve the required capability. In that case collect the minimum configuration safely (section 2) and still route the secret through Credential Vault when the project must be clone-ready.

Do not hardcode model names into endpoint source; let the platform's primary/fallback development models handle AI-assisted development.

## 2. Required Information To Collect

When the user wants AI features, collect these items before wiring code:

1. Provider name
   - examples: OpenAI, Anthropic, Gemini, OpenRouter, SiliconFlow, Azure OpenAI, custom relay
2. Base URL or API root
   - if applicable
3. Exact endpoint path
   - if not standard
4. API Key or credential injection method
   - VicroCode Credential Vault identifier for clone-ready projects
   - env var or backend secret config only when Credential Vault is explicitly not being used
5. Model name
6. Protocol family
   - OpenAI-compatible
   - Anthropic native
   - Gemini native
   - custom JSON schema
7. Capability type
   - text/chat
   - image generation
   - embeddings
   - audio
   - video
   - multimodal
8. Where the call should happen
   - frontend only
   - backend only
   - both
9. Whether streaming is required
10. Whether the result must be stored or just displayed
11. Whether the feature should cost coins inside the project
12. If pricing matters, what the upstream billing basis is
   - per request
   - per token
   - per image
   - monthly quota

## 3. Minimum Questions The Skill Should Ask

If the user simply says “I need AI” and gives no provider details, ask for:

```text
1. 你要接哪个模型供应商或 API？
2. 你的 Base URL / 接口根地址是什么？
3. 你准备使用哪个模型名？
4. 认证方式是什么？是 API Key 吗？准备从哪里读取？
5. 这是文本、图片、视频、音频，还是 embedding？
6. 你要前端直连，还是后端代调？
7. 需要流式输出吗？
8. 这个功能是否要做金币收费？
```

Do not move into implementation until these are either answered or safely inferred.

## 4. Security Rules

1. Do not hardcode secrets into source code.
2. Prefer backend-only secret storage whenever the provider key is sensitive.
3. If the user insists on frontend direct calls, make the risk explicit.
4. Read secrets from env vars, deployment config, or user-managed settings.
5. If the user says they do not yet have credentials, stop and ask them to obtain them from their chosen provider.
6. For Credential Vault or cloning, ask the user to create the hosted API in `/credential-vault`; collect only its safe identifier and API/protocol details, never the raw credential.

## 5. Route Selection Rules

Choose by the user's actual provider protocol:

1. OpenAI-compatible
   - typically `POST /chat/completions`
2. Anthropic native
   - typically `POST /messages`
3. Gemini native
   - typically `POST /models/{modelAction}`
4. Image generation
   - provider-specific image route
5. Custom relay
   - follow the user-supplied docs or endpoint

Do not force every provider through one schema.

## 6. Long-Running VicroCode Python Proxy Calls

When the AI feature runs inside a Python-backed VicroCode project and the browser calls it through `/api/python-proxy/{projectId}/...`, account for the platform proxy timeout before choosing endpoint names.

The default Python proxy read timeout is 60 seconds. Current long-timeout triggers are:

1. Add request header `X-Vicro-Long-Timeout: 1`.
2. Add query flag `__vicro_long_timeout=1`.
3. Use a proxied inner path that starts with one of these prefixes:
   - `/api/ai/`
   - `/api/script/`
   - `/api/run-script/`
   - `/api/run_script/`
   - `/api/video/generate`
   - `/api/video/extract-frame`
   - `/api/video/download-stream`
   - `/api/video/download-proxy`

For image generation/editing, video generation, audio generation, OCR, large file conversion, or provider calls with retries, avoid plain synchronous endpoint names like `/api/rewrite`, `/api/generate`, or `/api/process` unless the frontend request also sends the long-timeout header/query flag.

Prefer async job endpoints for slow media generation:

```text
POST /api/ai/jobs
GET  /api/ai/jobs/{job_id}
GET  /api/ai/jobs/{job_id}/result
```

If the upstream provider request timeout is longer than 60 seconds, either lower it below the proxy timeout only when failure is acceptable, or use the VicroCode long-timeout trigger. Otherwise the platform proxy can fail first even though the provider eventually succeeds.

## 7. Example Integration Patterns

### OpenAI-compatible

```js
const response = await fetch(`${baseUrl}/chat/completions`, {
  method: 'POST',
  headers: {
    Authorization: `Bearer ${apiKey}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    model,
    messages,
  }),
});
```

### Anthropic native

```js
const response = await fetch(`${baseUrl}/messages`, {
  method: 'POST',
  headers: {
    'x-api-key': apiKey,
    'anthropic-version': '2023-06-01',
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    model,
    max_tokens: 1024,
    messages,
  }),
});
```

### Gemini native

```js
const response = await fetch(`${baseUrl}/models/${modelAction}`, {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify(payload),
});
```

## 8. Pricing Guidance

If the user wants AI features to cost coins in the VicroCode project:

1. ask what the upstream cost basis is
2. ask whether they want fixed project-side pricing or usage-based pricing
3. make the coin rule explicit in the UI before charging

Do not invent exact cost-based pricing if the provider's billing data is missing.

## 9. Common Mistakes

Avoid:

1. choosing a provider for the user without asking
2. hardcoding secrets into frontend code
3. assuming every provider uses `Bearer` auth
4. assuming every provider uses OpenAI-compatible JSON
5. implementing model calls before collecting endpoint, auth, and model info
6. routing slow image/video/audio/OCR work through `/api/python-proxy/{projectId}/api/rewrite` or another plain synchronous Python endpoint without a VicroCode long-timeout trigger or async job flow
