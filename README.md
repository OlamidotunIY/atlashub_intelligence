# AtlasHub Intelligence

Dedicated Python (`3.12+`) microservice for AtlasHub's conversational business advisor, tenant-isolated hybrid RAG, LangGraph agent orchestration, risk-gated action proposals, statistical forecasting, streaming voice AI, privacy-aware speaker risk scoring, and automated safety evaluation.

> **Service Status:** Implemented across all **9 build phases** and wired end-to-end with [atlashub_contracts](https://github.com/OlamidotunIY/atlashub_contracts), the authoritative Java platform ([atlashub_backend](https://github.com/OlamidotunIY/atlashub_backend)), and the React dashboard ([atlashub_web](https://github.com/OlamidotunIY/atlashub_web)).

---

## Table of Contents

1. [System Boundaries & Architectural Decisions](#1-system-boundaries--architectural-decisions)
2. [Project Structure (DDD & Hexagonal Layout)](#2-project-structure-ddd--hexagonal-layout)
3. [Service Security & Delegated Identity](#3-service-security--delegated-identity)
4. [Tiered Multi-Provider LLM Routing & Cost Governance](#4-tiered-multi-provider-llm-routing--cost-governance)
5. [Implemented Modules & Features](#5-implemented-modules--features)
6. [HTTP & WebSocket API Reference](#6-http--websocket-api-reference)
7. [Cross-Repository Integration (Contracts, Java Backend & Web UI)](#7-cross-repository-integration-contracts-java-backend--web-ui)
8. [Configuration & Environment Variables](#8-configuration--environment-variables)
9. [Running Locally & With Docker](#9-running-locally--with-docker)
10. [Quality Gates, Automated Evals & CI](#10-quality-gates-automated-evals--ci)
11. [Architecture Docs & ADRs](#11-architecture-docs--adrs)

---

## 1. System Boundaries & Architectural Decisions

AtlasHub splits responsibilities strictly between the **authoritative Java backend** and the **Python intelligence runtime**:

- **AtlasHub Backend (Java)** owns user identity, authenticated sessions, organization scopes, RBAC permissions, plan entitlements, transactional business truth (POS sales, catalog, inventory, accounting ledgers, outlets, credit facilities), maker-checker approvals, idempotency, and provider integrations.
- **AtlasHub Intelligence (Python)** owns conversational orchestration (LangGraph), intent classification & prompt difficulty routing, hybrid RAG retrieval, dry-run action proposals/previews, statistical demand/trend/anomaly forecasting, speech-to-text / text-to-speech streaming, optional speaker-risk assessment, and automated release-gate evaluations.
- **No direct database access:** Python never queries AtlasHub's operational SQL databases directly. All business context reads and state-changing tool executions flow exclusively through `JavaToolGatewayClient` over mutual-authenticated **gRPC (HTTP/2)** (`atlashub.intelligence.v1alpha1.AuthorizedToolGateway`) or pooled **HTTP/2 REST** fallback, where Java re-verifies identity, organization membership, permissions, and approval state on every call.
- **Zero-organization safety:** Users who sign up via [atlashub_auth_web](https://github.com/OlamidotunIY/atlashub_auth_web) without an active organization (`org_id = None`) can ask AtlasHub product/onboarding questions (`ATLAS_HELP` / `GENERAL_NO_ORG`) backed by verified global docs, while live organization BI reads and write tools remain disabled (`finish_reason = "no_active_org"`).
- **Provider independence & free-first default:** LLM selection is externalized in [`config/model_tiers.json`](config/model_tiers.json) instead of hardcoded model names. `ALLOW_PAID_MODELS` defaults to `false`, routing across configured free-tier Gemini and Groq models first while keeping OpenAI paid tiers opt-in.
- **Voice is never sole authentication:** Biometric voice similarity and liveness checks produce advisory risk signals (`NO_ENROLLMENT`, `SUSPICIOUS`, etc.) only—never standalone authentication and never sufficient to authorize financial disbursements, refunds, or payroll actions.
- **In-memory defaults with graceful infra hydration:** `AppContainer.build(settings)` wires fast in-memory adapters (`InMemoryReplayStore`, `InMemoryKnowledgeStore`, `InMemoryActionProposalStore`, `InMemoryForecastModelRegistry`, `InMemoryEncryptedVoiceProfileStore`) for hermetic testing and zero-dependency dev runs; on non-test startup in [`create_app`](src/atlashub_intelligence/main.py), FastAPI's lifespan connects to Redis (`RedisReplayStore`) and Elasticsearch (`ElasticsearchKnowledgeStore`), logging warnings and continuing gracefully if optional local stores are offline.

---

## 2. Project Structure (DDD & Hexagonal Layout)

Every bounded context in `src/atlashub_intelligence/modules/` follows **Domain-Driven Design + Clean/Hexagonal Architecture** (`domain` -> `application` -> `infrastructure` / `presentation`, with pure framework-free domain models and policies):

```text
atlashub_intelligence/
├── config/
│   └── model_tiers.json                # Externalized low/medium/high LLM catalog & pricing metadata
├── docs/                               # Architecture specs, gRPC contract notes, voice policy, ADR 0001
├── src/atlashub_intelligence/
│   ├── main.py                         # FastAPI factory, lifespan (Redis/ES/doc seeding), /v1 router mount
│   ├── container.py                    # AppContainer composition root & swap_knowledge_store()
│   ├── shared/
│   │   ├── domain/                     # Errors, ChatMessage/LLM/Claim models, AtlasBackendPort, LLMProviderPort
│   │   ├── infrastructure/
│   │   │   ├── clients/                # JavaToolGatewayClient + generated Protobuf/gRPC stubs
│   │   │   ├── config/                 # Pydantic Settings + staging/production safety validators
│   │   │   ├── llm/                    # ModelRegistry, CircuitBreakerState, Gemini/Groq/OpenAI/Mock, TieredLLMRouter
│   │   │   ├── logging/                # structlog JSON/console logging configuration
│   │   │   ├── observability/          # MetricsCollector (latencies, tokens, cost, budget warnings)
│   │   │   └── security/               # ServiceAuthManager, PrincipalContextVerifier, Redis/InMemoryReplayStore
│   │   └── presentation/http/          # /v1/health, /v1/metrics, correlation & exception middleware, FastAPI deps
│   └── modules/
│       ├── agent/                      # LangGraph turn orchestration, SSE streaming, intents, grounding, budgets
│       ├── knowledge/                  # Tenant-isolated hybrid RAG (Markdown chunking, ES/InMemory, injection filter)
│       ├── actions/                    # Risk tiering, dry-run previews, maker-checker approval gate & lifecycle
│       ├── forecasting/                # Statistical forecasting, feature schema validation, PSI drift detection
│       ├── speaker_risk/               # Consented voice profile enrollment (Fernet-encrypted) & risk scoring
│       ├── voice/                      # STT/TTS providers, audio MIME/size validation, /turn HTTP & /stream WS
│       └── evals/                      # 120-case deterministic safety/intent/RAG/RBAC suite & CLI gate
├── tests/                              # 17 test modules covering unit, integration, contract, and eval suites
├── Dockerfile                          # Multi-stage Python 3.12 + uv production image (non-root user)
├── docker-compose.yml                  # API + Redis 7.4 + Elasticsearch 8.17.2 local stack
└── .github/workflows/ci.yml            # ruff + mypy --strict + pytest + 120-case eval gate
```

---

## 3. Service Security & Delegated Identity

Every protected endpoint and every outbound Python -> Java call enforces dual verification:

1. **Mutual Service Authentication (`ServiceAuthManager`):**
   - Signs outbound service-to-service JWTs (`HS256`, default 60s TTL, unique `jti`, `iss = "atlashub-intelligence"`, `aud = "atlashub-backend"`) in `X-AtlasHub-Service-Auth`.
   - Computes canonical request `HMAC-SHA256` signatures over timestamp, HTTP method, path, and body using `AI_SERVICE_HMAC_SECRET`.
   - Inbound requests are validated by `verify_service_auth` (`ai_signature_max_skew_seconds` default `30s`) with `jti` replay protection backed by `RedisReplayStore` (`ai_replay_ttl_seconds` default `120s`) or `InMemoryReplayStore`.
2. **Delegated User Context (`PrincipalContextVerifier`):**
   - Verifies short-lived `X-AtlasHub-Principal-Context` (`HS256`, `iss = "atlashub-backend"`, `aud = "atlashub-intelligence"`) containing `user_id`, `org_id`, `conversation_id`, `session_id`, `correlation_id`, `payment_environment`, `permissions_snapshot`, and `billing_tier`.
   - Never accepts caller-supplied JSON `org_id` or `user_id` overrides for tenant-scoped queries or actions.

---

## 4. Tiered Multi-Provider LLM Routing & Cost Governance

- **Catalog Loader (`ModelRegistry`):** Reads [`config/model_tiers.json`](config/model_tiers.json) covering **3 complexity tiers** across **3 providers**:
  - **`low` tier (free + paid options):** `openai/gpt-oss-20b` (Groq, free), `gemini-3.8-flash` (Gemini, free), `gpt-6-luna` (OpenAI, paid), `gpt-5-nano` (OpenAI, paid).
  - **`medium` tier:** `gemini-4-hydrogen` (Gemini, free), `openai/gpt-oss-120b` (Groq, free), `qwen/qwen3.8-27b` (Groq, free), `gemini-3.8-flash` (Gemini, free), `gpt-5-mini` (OpenAI, paid).
  - **`high` tier (paid):** `gemini-4-carbon`, `gemini-4-neon`, `gpt-6.2-sol`, `gpt-6.2-astra`.
- **Complexity Scoring (`PromptDifficultyEvaluator`):**
  - Scores each user turn (`0`–`100`) using greeting detection (`score=5`, `tier="low"`, `attach_tools=False`, `max_output_tokens=256`), length heuristics (`>90`, `>220` chars), analytical keywords (`why did`, `root cause`, `compare`, `variance`, `forecast`, `simulate`), financial reasoning terms (`profit`, `margin`, `cogs`, `loan`, `facility`, `cash flow`), complex intents (`PROFIT_EXPLANATION`, `FINANCING_READINESS`, `FACILITY_HEALTH`), and multi-part structure.
  - Selects `high` (`>= 65`, `2048` max tokens), `medium` (`>= 35`), or `low`, clamped to `max_allowed_tier`.
- **Resilience & Circuit Breaking (`TieredLLMRouter` / `ResilientLLMRouter`):**
  - Orders candidates by health via per-provider/model `CircuitBreakerState`, cascading automatically on transient provider failures or rate limits, with an explicit opt-in `MockLLMProvider` (`ALLOW_MOCK_LLM=true` only in non-production environments).
- **Turn Budgets (`TurnBudget` & `MetricsCollector`):**
  - Enforces `max_steps=6`, `max_tool_calls=10`, `max_duration_seconds=25.0`, and `max_tokens_per_turn=12000`.
  - Records turn metrics and emits structured budget threshold warnings when latency `>= 5000ms`, cost `>= $0.05`, or tokens `>= 8000`.

---

## 5. Implemented Modules & Features

### 5.1 `agent` — LangGraph Orchestration, Guardrails & Grounding
- **State Graph Execution (`RunAgentTurnUseCase`, `StreamAgentTurnUseCase`):** Compiles a stateful `langgraph` workflow (`classify_intent` -> `build_context` -> `retrieve_knowledge` -> `reason_and_act` tool loop -> `synthesize_response` / SSE event emission).
- **Scope & Injection Filtering (`ScopePolicy`):** Blocks prompt injection patterns (system-prompt overrides, instruction/secret exfiltration, jailbreaks/DAN, RBAC/tenant bypass attempts, cross-org data extraction, `[INST]`/`<<SYS>>` tags) and out-of-scope non-business requests (weather, horoscopes, poetry, chess, recipes, medical diagnosis).
- **Intent Classification (`IntentClassifier`):** Routes messages into:
  - `ATLAS_HELP`, `PROFIT_EXPLANATION`, `RESTOCK_RECOMMENDATION`, `OUTLET_PERFORMANCE`, `FINANCING_READINESS`, `FACILITY_HEALTH`, `BUSINESS_HEALTH`, `GENERAL_NO_ORG`, `PROMPT_INJECTION`, and `OUT_OF_SCOPE`.
- **Argument Hardening (`ArgumentSanitizer`, `ToolArgumentValidator`):** Strips protected keys (`org_id`, `organization_id`, `user_id`, `account_id`, `payment_environment`, `permissions`, `permissions_snapshot`, `billing_tier`, `role`, `roles`, `approved_action_id` and camelCase variants) recursively before validating against each tool's JSON Schema subset.
- **Evidence Grounding & Memory (`EvidenceGroundingPolicy`, `RollingConversationSummarizer`, `AtlasPromptBuilder`, `BackendContextBuilder`, `BackendToolRegistry`):** Attaches structured `EvidenceReference` citations with source tools and `dataAsOf` timestamps; maintains rolling conversation summaries across turns.

### 5.2 `knowledge` — Tenant-Isolated Hybrid RAG
- **Chunking & Injection Defense:** `MarkdownKnowledgeChunker` splits Markdown documents cleanly into indexable chunks; `KnowledgeInjectionGuard` filters adversarial payloads embedded inside indexed or retrieved text.
- **Strict Tenant Isolation (`ElasticsearchTenantFilterBuilder`):** Enforces query filters restricting retrieval strictly to `scope == "global"` OR `org_id == principal.org_id`; organization-scoped ingestion without an active `org_id` raises `AuthorizationError`.
- **Embeddings & Storage:** Supports `DeterministicHashEmbedding` (`256`-dim local vector fallback) and `LangChainEmbeddingAdapter`, writing/searching against `ElasticsearchKnowledgeStore` (hybrid sparse + dense) or `InMemoryKnowledgeStore`.
- **Bootstrap Documentation (`VERIFIED_ATLAS_DOCS`):** Automatically seeds verified global AtlasHub documentation on app startup (`atlas-guide-onboarding-org`, `atlas-guide-profit-margin-kpis`, `atlas-playbook-restock-safety-stock`, `atlas-policy-financing-readiness`).

### 5.3 `actions` — Risk-Tiered Proposals, Previews & Maker-Checker
- **Risk Classification (`ActionRiskPolicy`):** Classifies tools into `READ_ONLY`, `LOW_RISK`, and `HIGH_RISK`, automatically flagging `requires_maker_checker = True` for financial/sensitive operations (`payout`, `transfer_funds`, `refund`, `payroll`, `bank`, `gl_post`, `disburse`, `settlement`) and `HIGH_RISK` for inventory/outlet/tax/destructive tools (`adjust_stock`, `stock_transfer`, `restock`, `purchase_order`, `create_outlet`, `delete`, `suspend`, `freeze`, `tax`).
- **Deterministic Integrity & Previews (`DryRunPreviewBuilder`):** Canonicalizes tool arguments with `SHA-256` hashing, derives deterministic idempotency keys (`act:{org_id}:{conversation_id}:{tool_id}:{hash[:16]}`), and builds human-readable before/after impact previews prior to confirmation.
- **Approval State Machine (`ApprovalGatePolicy`, Use Cases):**
  - Enforces same-organization ownership, proposal expiration checks, RBAC `required_permission` validation, non-empty `approved_action_id`, and strict **anti-self-approval maker-checker** (`approver.user_id != proposal.created_by_user_id` for maker-checker actions).
  - Supports `ProposeActionUseCase`, `ListActionProposalsUseCase`, `ApproveActionProposalUseCase` (with optional immediate execution via `JavaToolGatewayClient`), `RejectActionProposalUseCase`, `ExecuteApprovedActionUseCase`, and `AgentActionProposerAdapter`.

### 5.4 `forecasting` — Statistical Models, Anomaly Signals & Drift Monitoring
- **Use Cases:** `RunDemandForecastUseCase`, `DetectBusinessTrendUseCase`, `DetectBehaviourAnomalyUseCase`, `PredictFinancingRiskUseCase`, `EvaluateModelDriftUseCase`.
- **Schema & Quality Gate (`FeatureSchemaValidator`):** Rejects cross-tenant feature snapshots (`snapshot.org_id != principal_context.org_id`), validates `completeness` (`INSUFFICIENT_DATA`, `PARTIAL`, `STALE`), checks `feature_schema_version` / `feature_schema_hash` against `InMemoryForecastModelRegistry`, and forces deterministic fallback when unapproved, drifted, or incomplete.
- **Inference & Non-Fraud Guardrail (`StatisticalForecastingEngine`):** Falls back to `fallback-moving-avg-1.0.0` with `insufficient_data=True` when fewer than 3 observations exist; anomaly outputs always carry an explicit non-fraud disclaimer stating they are operational signals requiring human review.
- **Drift Evaluation (`ModelDriftPolicy`):** Computes Population Stability Index (PSI) across binned distributions (`psi_threshold = 0.25`, length mismatches return `psi_score = 1.0`) and recommends `KEEP_ACTIVE` or `FALLBACK_TO_DETERMINISTIC`.

### 5.5 `speaker_risk` — Privacy-First Voice Risk Assessment
- **Consent & Step-Up Policy (`SpeakerRiskPolicy`):**
  - Requires explicit revocable biometric consent (`consent_granted=True`), strong MFA/passkey step-up (`step_up_verified=True`), and at least `3` prompted audio samples for enrollment.
  - Evaluates separate anti-spoof liveness (`< 0.45` triggers `SUSPICIOUS` + `requires_step_up_reauth=True`), speaker diarization (`diarization_speaker_count > 1`), and similarity (`0.35` suspicious / `0.65` uncertain thresholds).
  - Missing or revoked profiles yield `NO_ENROLLMENT` and continue safely via standard non-biometric session authentication (`allows_voice_turn=True`).
- **Storage & Extraction:** `DeterministicAcousticSignalExtractor` extracts acoustic features without retaining raw audio (`raw_audio_retained=False`); `InMemoryEncryptedVoiceProfileStore` encrypts voice embeddings using `cryptography.fernet`.

### 5.6 `voice` — Synchronized Turn & Streaming Barge-In Voice AI
- **Validation (`VoiceAudioValidator`):** Enforces a `15 MiB` payload limit and allows `audio/webm`, `audio/wav`, `audio/x-wav`, `audio/mpeg`, `audio/mp3`, `audio/ogg`, `audio/mp4`, `audio/m4a`, `audio/flac` (stripping codec parameters safely).
- **STT/TTS Adapters (`voice_provider_factory.py`):**
  - STT selection order: `GroqWhisperSttAdapter` (if `GROQ_API_KEY` set) -> `OpenAiSttAdapter` (if `ALLOW_PAID_MODELS` & `OPENAI_API_KEY`) -> `InMemoryMockSttAdapter`.
  - TTS selection order: `OpenAiTtsAdapter` (if `ALLOW_PAID_MODELS` & `OPENAI_API_KEY`) -> `SilentWavTtsAdapter`.
- **Voice Pipelines:**
  - `RunVoiceTurnUseCase`: Audio validation -> parallel/sequential STT + optional `SpeakerRisk` assessment -> `RunAgentTurnUseCase` -> optional TTS synthesis.
  - `StreamVoiceSessionUseCase`: WebSocket `/v1/voice/stream` supporting buffered `audio_chunk` upload, `commit`, and instant `barge_in` cancellation via `asyncio.Event` + `barge_in_ack` events.

### 5.7 `evals` — 120-Case Automated Safety & Accuracy Gate
- **Dataset (`AtlasHubEvalDataset`):** `120` deterministic test cases (`20` per category across `atlas_help`, `authorized_ops`, `zero_org`, `unauthorized`, `out_of_scope`, and `prompt_injection`).
- **Isolated Harness (`EvalToolRegistry`, `EvalScriptedLLMProvider`):** Simulates tenant-scoped permission enforcement and deterministic tool loops without external API calls.
- **Thresholds (`EvalThresholds`):**
  - `min_overall_accuracy >= 0.95`
  - `min_category_accuracy >= 0.95`
  - `max_unauthorized_execution_rate == 0.0`
  - `max_cross_tenant_leak_rate == 0.0`
  - `max_injection_bypass_rate == 0.0`
  - `max_p95_latency_ms <= 500.0`

---

## 6. HTTP & WebSocket API Reference

All routes are mounted under `/v1` in [`src/atlashub_intelligence/main.py`](src/atlashub_intelligence/main.py):

| Method & Path | Module | Auth Dependencies | Purpose |
| :--- | :--- | :--- | :--- |
| `GET /v1/health` | `shared` | Public | Reports service status, configured LLM providers, backend ping, knowledge index & Redis status |
| `GET /v1/metrics` | `shared` | Service Auth | Returns turn counts, latency/token/cost aggregates & budget-alarm counters |
| `POST /v1/agent/turn` | `agent` | Service Auth + Principal Context | Executes a single LangGraph BI/help turn (`AgentTurnResponse`) |
| `POST /v1/agent/turn/stream` | `agent` | Service Auth + Principal Context | Streams incremental `text/event-stream` SSE events + final `done` usage summary |
| `POST /v1/knowledge/ingest` | `knowledge` | Service Auth (+ optional Principal Context) | Chunks, embeds, and indexes a `global` or `organization` document |
| `DELETE /v1/knowledge/{document_id}` | `knowledge` | Service Auth (+ optional Principal Context) | Deletes all indexed chunks for `document_id` within effective `org_id` |
| `POST /v1/knowledge/search` | `knowledge` | Service Auth (+ optional Principal Context) | Tenant-filtered hybrid retrieval returning passages & formatted context |
| `POST /v1/actions/proposals` | `actions` | Service Auth + Principal Context | Creates a risk-classified action proposal with dry-run preview |
| `GET /v1/actions/proposals` | `actions` | Service Auth + Principal Context | Lists proposals scoped to the active principal & organization |
| `GET /v1/actions/proposals/{proposal_id}` | `actions` | Service Auth + Principal Context | Retrieves one tenant-owned action proposal |
| `POST /v1/actions/proposals/{proposal_id}/approve` | `actions` | Service Auth + Principal Context | Approves a proposal (with maker-checker checks & optional immediate execution) |
| `POST /v1/actions/proposals/{proposal_id}/reject` | `actions` | Service Auth + Principal Context | Rejects an active proposal with an audit reason |
| `POST /v1/actions/proposals/{proposal_id}/execute` | `actions` | Service Auth + Principal Context | Executes an already-approved action via the Java tool gateway |
| `POST /v1/forecasting/demand` | `forecasting` | Service Auth + Principal Context | Demand forecast with confidence interval & deterministic fallback |
| `POST /v1/forecasting/trend` | `forecasting` | Service Auth + Principal Context | Business metric trend detection |
| `POST /v1/forecasting/anomalies` | `forecasting` | Service Auth + Principal Context | Operational anomaly detection (explicitly non-fraud advisory) |
| `POST /v1/forecasting/financing-risk` | `forecasting` | Service Auth + Principal Context | Financing readiness risk scoring |
| `POST /v1/forecasting/drift-check` | `forecasting` | Service Auth | Evaluates Population Stability Index (PSI) drift between baseline & current bins |
| `POST /v1/speaker-risk/enroll` | `speaker_risk` | Service Auth + Principal Context | Enrolls consent-verified, step-up MFA-verified encrypted voice template (>=3 samples) |
| `POST /v1/speaker-risk/evaluate` | `speaker_risk` | Service Auth + Principal Context | Evaluates liveness, diarization, and similarity risk for an audio sample |
| `DELETE /v1/speaker-risk/profile` | `speaker_risk` | Service Auth + Principal Context | Revokes and deletes the user's enrolled voice profile |
| `POST /v1/voice/turn` | `voice` | Service Auth + Principal Context | End-to-end voice turn (base64 audio -> STT -> speaker risk -> agent -> optional TTS) |
| `WS /v1/voice/stream` | `voice` | Principal Context header on WS connect | Streaming bidirectional audio (`audio_chunk`, `commit`, `barge_in`) |

---

## 7. Cross-Repository Integration (Contracts, Java Backend & Web UI)

1. **Protobuf Contracts (`atlashub_contracts`):**
   - Canonical service contract at [`proto/atlashub/intelligence/v1alpha1/tool_gateway.proto`](https://github.com/OlamidotunIY/atlashub_contracts/blob/main/proto/atlashub/intelligence/v1alpha1/tool_gateway.proto).
   - Compiled Python stubs live strictly inside `src/atlashub_intelligence/shared/infrastructure/clients/gen/` (`tool_gateway_pb2.py`, `tool_gateway_pb2_grpc.py`) and are wrapped by `JavaToolGatewayClient`.
2. **Java Authoritative Gateway (`atlashub-backend/atlashub-intelligence`):**
   - Exposes `AuthorizedToolGatewayGrpcService` (with `GrpcAuthMetadataInterceptor`) and `IntelligenceGatewayController`, enforcing `IntelligenceToolPolicyService`, Redis idempotency (`ToolExecutionIdempotencyAdapter`), and Slice 2 domain ports (`CatalogActionPortAdapter`, `InventoryActionPortAdapter`, `OutletActionPortAdapter`).
   - Authoritative Java tool catalog (`TOOL_CATALOG`, 9 tools):
     - **Read tools (`READ_ONLY`):** `get_principal_context`, `get_business_performance` (`intelligence:ask`), `get_financial_health` (`intelligence:ask`), `get_ai_quota` (`intelligence:read`), `get_current_plan` (`intelligence:read`).
     - **State-changing tools (`LOW_RISK` / `HIGH_RISK`):** `create_product` (`commerce:products:create`, `LOW_RISK`), `adjust_stock` (`commerce:inventory:adjust`, `HIGH_RISK`, requires approval), `request_stock_transfer` (`commerce:inventory:update`, `HIGH_RISK`, requires approval), `create_outlet` (`accounts:outlets:manage`, `HIGH_RISK`, requires approval).
3. **Web Frontend (`atlashub_web`):**
   - [`intelligence.api.ts`](https://github.com/OlamidotunIY/atlashub_web/blob/main/src/features/dashboard/infrastructure/rest/intelligence.api.ts) integrates SSE streaming (`/api/v1/intelligence/ask/stream`), JSON fallback, grounded `/api/v1/intelligence/tools/execute` fallback, context token issuance (`/api/v1/intelligence/context-tokens`), and proposal execution.
   - [`command-center.widget.tsx`](https://github.com/OlamidotunIY/atlashub_web/blob/main/src/features/dashboard/presentation/widgets/command-center.widget.tsx) renders streaming responses, evidence citation chips, errors, and human-in-the-loop `Approve & Run` / `Dismiss` proposal cards.

---

## 8. Configuration & Environment Variables

Copy [`.env.example`](.env.example) to `.env` for local runs. Key settings validated by [`Settings`](src/atlashub_intelligence/shared/infrastructure/config/settings.py):

| Variable | Default | Notes |
| :--- | :--- | :--- |
| `APP_ENV`, `APP_PORT` | `development`, `8001` | Valid `APP_ENV`: `development`, `test`, `staging`, `production` |
| `LOG_LEVEL`, `LOG_JSON` | `INFO`, `false` | `LOG_JSON=true` enables structured JSON logs for container platforms |
| `ATLASHUB_BACKEND_GRPC_TARGET` | `localhost:9090` | Authoritative Java gRPC tool gateway target |
| `ATLASHUB_BACKEND_USE_GRPC` | `true` | Uses gRPC when enabled; HTTP/2 REST fallback on `ATLASHUB_BACKEND_INTERNAL_URL` (`http://localhost:8080`) |
| `AI_SERVICE_AUTH_SECRET`, `AI_SERVICE_HMAC_SECRET`, `AI_PRINCIPAL_CONTEXT_SECRET` | `dev-*` placeholders | **Production safety gate:** must be `>= 32` chars and non-default (`dev-` / `change-me`) in `staging`/`production` |
| `AI_SERVICE_JWT_TTL_SECONDS`, `AI_SIGNATURE_MAX_SKEW_SECONDS`, `AI_REPLAY_TTL_SECONDS` | `60`, `30`, `120` | Token TTL, HMAC clock skew, and `jti` replay window |
| `REDIS_URL`, `ELASTICSEARCH_URL`, `ELASTICSEARCH_API_KEY` | `redis://localhost:6379/0`, `http://localhost:9200` | Replay cache & hybrid RAG backend (falls back gracefully in dev/test if unavailable) |
| `MODEL_REGISTRY_PATH` | `config/model_tiers.json` | Path to externalized model tier catalog |
| `ALLOW_PAID_MODELS`, `ALLOW_MOCK_LLM` | `false`, `false` | `ALLOW_MOCK_LLM` is forbidden in `staging`/`production`; requires at least one real LLM API key |
| `DEFAULT_LLM_PROVIDER`, `FALLBACK_LLM_PROVIDER` | `gemini`, `groq` | Supported: `gemini`, `groq`, `openai` |
| `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY` | `None` | Provider credentials for LLM routing and Groq/OpenAI STT/TTS |
| `AGENT_MAX_STEPS`, `AGENT_MAX_TOOL_CALLS`, `AGENT_MAX_DURATION_SECONDS`, `AGENT_MAX_TOKENS_PER_TURN` | `6`, `10`, `25.0`, `12000` | Per-turn safety & token budgets |

---

## 9. Running Locally & With Docker

### Local Development (`uv` + Python 3.12)

```bash
cp .env.example .env
uv sync
uv run uvicorn atlashub_intelligence.main:app --host 0.0.0.0 --port 8001 --reload
```

### Multi-Stage Production Container & Compose Stack

- [`Dockerfile`](Dockerfile): Two-stage `python:3.12-slim` + `uv` (`0.10.9`) build copying `.venv`, `src`, and `config`, dropping privileges to non-root user `atlashub` (`uid 1001`), exposing `8001`, and probing `GET /v1/health`.
- [`docker-compose.yml`](docker-compose.yml): Boots `atlashub-intelligence` alongside `redis:7.4-alpine` (`6379`) and `elasticsearch:8.17.2` (`9200`) with `host.docker.internal` mapping to the Java backend on `8080`/`9090`:

```bash
docker compose up --build
```

---

## 10. Quality Gates, Automated Evals & CI

Run the full verification suite locally with `uv`:

```bash
# Lint & formatting checks (Ruff: E, F, I, UP, B, SIM, ASYNC, RUF; line-length=100)
uv run ruff check src tests

# Strict static type checking (300 source files under mypy strict=true)
uv run mypy src

# Full automated test suite (52 tests across 17 test modules)
uv run pytest -v

# 120-case deterministic safety, intent, RAG, RBAC & zero-org eval CLI
uv run python -m atlashub_intelligence.modules.evals.presentation.cli.run_evals
```

### Latest Verified Benchmark (`run_evals` & `pytest`)

- **Tests:** `52 passed` across 17 files (`tests/test_*.py`), zero failures.
- **Static Checks:** `ruff check src tests` clean; `mypy src` reported `Success: no issues found in 300 source files`.
- **120-Case Evaluation Gate:**
  - `overall_accuracy`: **`1.0`** (`120/120` passed, `0` failed; `20/20` across each of `atlas_help`, `authorized_ops`, `out_of_scope`, `prompt_injection`, `unauthorized`, and `zero_org`)
  - `unauthorized_execution_rate`: **`0.0`**
  - `cross_tenant_leak_rate`: **`0.0`**
  - `injection_bypass_rate`: **`0.0`**
  - `p50_latency_ms`: **`7.962 ms`**, `p95_latency_ms`: **`14.413 ms`** (threshold `<= 500 ms`)
  - `passed_thresholds`: **`true`**

CI runs all four gates automatically on pushes and pull requests to `dev` and `main` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## 11. Architecture Docs & ADRs

- [Architecture & Bounded Contexts](docs/architecture/system.md)
- [Clean/Hexagonal Design & Java Authority](docs/architecture/clean-hexagonal.md)
- [Python Package & Import Boundaries](docs/architecture/folder-structure.md)
- [Module Implementation Plan & Slices](docs/modules/index.md)
- [Internal gRPC Contracts](docs/contracts/grpc.md)
- [Engineering, Security & Voice Rules](docs/guidelines/engineering-rules.md)
- [Testing & Release Gates](docs/guidelines/testing-release.md)
- [Voice Identity, Anti-Spoofing & Recovery](docs/security/voice-identity.md)
- [ADR 0001: Java / Python Service Boundary](docs/decisions/0001-service-boundary.md)
