# Solo-Business Agent Platform — Design v1

**Author:** Nurmukhamed (CEO / sole engineer)
**Date:** 2026-04-25
**Status:** Approved for implementation planning

---

## 1. Goals & Non-goals

### Goals (MVP / v1)

1. **Multi-tenant платформа** для агентов — добавление нового проекта создаёт изолированный workspace с собственной памятью.
2. **Маркетолог-агент** для одного активного проекта. Делает: web-research, генерация черновиков для X / LinkedIn / Email-рассылок (Resend), запись research notes в долговременную память. Запускается по cron 3 раза в неделю.
3. **Approval-loop через web-дашборд.** CEO видит очередь черновиков, апрувит / реджектит / редактирует. Approved публикуются автоматически. Reject обновляет память агента.
4. **Долговременная память per-agent-per-project** в markdown-файлах с H2-секциями. Git-friendly, человеко-читаемая.
5. **Метрики трафика** через UTM-shortener (свой) + self-reported A/B (агент сам ставит `hypothesis_tag` на драфт, мерит CTR).
6. **Telegram-бот** для уведомлений о готовых драфтах + второй интерфейс для CEO-feed (ссылки/идеи летят в inbox следующего cron-tick).
7. **MCP-first архитектура** — каждый инструмент — отдельный FastMCP-сервер, переиспользуемый будущими агентами.

### Non-goals (явно отложено в v2+)

- Instagram + image/video generation.
- Аналитик / Разработчик / Стратег / Саппорт-агенты (только маркетолог в v1).
- Native engagement metrics через X API platinum, LinkedIn Marketing API.
- Конверсии в продукт через GA4 / Posthog / собственный event tracker.
- Реклама / платный трафик.
- Continuous learning / RL / fine-tuning на апрувах CEO. Решения CEO просто хранятся в `## Decisions Log` и читаются в next-tick (in-context learning, без обучения весов).
- Multi-CEO / команды / роли / права доступа.
- Импорт из Notion / Linear / Google Docs API при онбординге (только URL/файлы).
- Параллельный запуск графа на нескольких проектах одновременно.

### Критерий успеха MVP

За первую неделю работы система:
- Без багов сгенерила черновики на 3 cron-tick'а для одного проекта (kbtu-bot или новый).
- CEO апрувнул 80%+ драфтов с минимальными правками.
- Все approved-драфты опубликовались в X / LinkedIn / Email.
- UTM-клики записались в БД и видны в `/analytics`.

---

## 2. High-level архитектура

### Подход

**MCP-first**: инструменты — отдельные FastMCP-серверы, агенты — клиенты MCP. Это ставит платформу на путь «N агентов используют M переиспользуемых tools», а не «monolithic agent с zoo вызовов».

### Сервисы (deployed на Railway)

```
┌─────────────────────────────────────────────────────────┐
│  Railway deployment                                      │
│                                                           │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │  worker     │  │  dashboard   │  │  telegram-bot  │  │
│  │ (LangGraph  │  │  (FastAPI    │  │  (notify CEO,  │  │
│  │  + cron)    │  │  + Next.js)  │  │   accept E-feed)│ │
│  └──────┬──────┘  └──────┬───────┘  └────────┬───────┘  │
│         │                │                    │          │
│         └────────────────┼────────────────────┘          │
│                          │                               │
│              ┌───────────▼──────────────┐                │
│              │   MCP servers (FastMCP)  │                │
│              ├──────────────────────────┤                │
│              │ • publisher-x            │                │
│              │ • publisher-linkedin     │                │
│              │ • mailer-resend          │                │
│              │ • search-tavily          │                │
│              │ • shortener-utm          │                │
│              │ • memory-markdown        │                │
│              │ • queue-postgres         │                │
│              │ • inbox-reader           │                │
│              └──────────┬───────────────┘                │
│                         │                                │
│         ┌───────────────┴──────────────┐                 │
│         │                              │                 │
│   ┌─────▼──────┐               ┌──────▼──────┐           │
│   │ Postgres   │               │ Volume      │           │
│   │ (Railway)  │               │ /data/      │           │
│   │            │               │   projects/ │           │
│   └────────────┘               └─────────────┘           │
└─────────────────────────────────────────────────────────┘
```

### Поток одного cron-tick

1. Worker: cron срабатывает (3×/нед).
2. LangGraph граф: `load_context → ingest_ceo_feed → research → strategize → draft (×N каналов параллельно) → enqueue → notify_ceo`.
3. Telegram-bot пингует CEO.
4. CEO открывает дашборд, approve / reject / edit драфтов.
5. Approve запускает publish sub-graph: publisher-MCP постит, UTM-клики начинают писаться.

### Tech stack

- **Python** 3.13.
- **LangGraph** — оркестрация графов агента, state checkpointing на Postgres.
- **FastAPI** — backend дашборда + UTM-shortener эндпоинт `/r/<code>`.
- **FastMCP** — MCP-серверы (HTTP transport in production, stdio in local dev).
- **Next.js 15 + shadcn/ui + Tailwind** — frontend дашборда.
- **python-telegram-bot** — Telegram-бот.
- **Postgres 16** — Railway-managed.
- **APScheduler** или **arq** — cron внутри worker.
- **LangSmith** — tracing (free tier).
- **Resend** — email.
- **Tavily** — web search.

### Deployment topology

- GitHub repo → Railway autodeploy на push в `main`.
- 3 Railway services: `worker`, `dashboard`, `bot`. MCP-серверы либо встроены как библиотеки в worker (на старте), либо отдельные процессы внутри worker pod (в плане решим).
- Railway Postgres add-on, креды в env vars.
- Railway Persistent Volume mount на `/data` (общий между worker и dashboard, для markdown-памяти).
- Nightly git push содержимого `/data/projects/` в отдельный приватный repo `solo-business-data` (бэкап).

---

## 3. Marketer-agent LangGraph

### Граф (cron-tick на одном проекте)

```
              ┌──────────────────┐
              │  load_context    │  ← memory-markdown.read_full(project, "marketer")
              └────────┬─────────┘     + recent drafts/decisions из Postgres
                       ▼
           ┌────────────────────────┐
           │   ingest_ceo_feed      │  ← inbox-reader.list_unconsumed
           └────────┬───────────────┘     mark_consumed at end of run
                    ▼
           ┌────────────────────────┐
           │      research          │  ← search-tavily.search × N тем
           │   (web search +        │     дедуп через research_seen
           │    summarize)          │     append to ## Research Notes
           └────────┬───────────────┘
                    ▼
           ┌────────────────────────┐
           │     strategize         │  ← LLM выбирает 1-3 «темы tick'а»
           │   (pick topics)        │     учитывая: память, recent rejects,
           │                        │     hypothesis leaderboard
           └────────┬───────────────┘
                    ▼
        ┌───────────┴───────────┬────────────┐  ← LangGraph Send (parallel)
        ▼                       ▼            ▼
   ┌─────────┐            ┌──────────┐  ┌─────────┐
   │ draft_x │            │draft_li  │  │draft_em │
   │ (≤280   │            │(1500ch,  │  │(deep,   │
   │  chars) │            │ thought  │  │ CTA,    │
   │         │            │ leader.) │  │ UTM)    │
   └────┬────┘            └─────┬────┘  └────┬────┘
        └────────────┬──────────┴────────────┘
                     ▼
           ┌─────────────────────┐
           │  enqueue_drafts     │  ← queue-postgres.enqueue_draft × N
           └────────┬────────────┘     + shortener-utm.create_short
                    ▼
           ┌─────────────────────┐
           │  notify_ceo         │  ← telegram-bot HTTP webhook
           └─────────────────────┘
```

### Publish sub-graph (запускается при approve)

```
approve event → fetch_draft → publisher-* (по channel)
              → shortener.utm уже создан
              → mark_published(draft_id, external_id)
              → write to ## Performance Log (после первого окна сбора кликов)
```

### Ключевые детали реализации

- **State** хранится через LangGraph Postgres-checkpointer. Падение worker'а → resume с последней успешной ноды по `langgraph_thread_id`.
- **Параллельные draft-ноды** через LangGraph `Send` API — три LLM-вызова идут одновременно.
- **Research-кэш**: дедуп через `research_seen` таблицу (`url_hash` UNIQUE per project).
- **Strategize читает** `## Performance Log` + `## Decisions Log` для in-context learning.
- **Cost-cap**: жёсткий лимит токенов на ноду; `agent_runs.cost_usd` пишется в конце.

---

## 4. Модель памяти проекта

### Файловая структура

```
/data/projects/                  ← Railway persistent volume
  kbtu-bot/
    metadata.yaml                ← project_name, channels_active, status
    marketer.md                  ← основная память маркетолога
    inbox/                       ← raw inputs от CEO (E-feed)
      2026-04-23.md
      2026-04-25.md
  new-project-2/
    ...
```

### `marketer.md` — H2-секции

```markdown
# Marketer Memory: <project_name>

## Brand & Voice
- Тон: [casual / formal / playful / ...]
- Запретные темы:
- Примеры удачных формулировок:
- Глоссарий продукта:

## ICP (Ideal Customer Profile)
- Кто: [студенты КБТУ 18-22]
- Боли:
- Где обитают:
- На что реагируют:

## Content Strategy
- Pillars (3-5 тем):
- Cadence: X — пн/ср/пт, LinkedIn — вт/чт, Email — пт
- Forbidden formats:

## Email Strategy
- Список рассылки: <segment_name> (<size>)
- Subject line patterns:
- CTA-паттерны:

## Research Notes
- 2026-04-23: <topic>: ключевые тезисы из 5 источников

## Competitors
- @competitor_1 (X): постит что, как часто

## Calendar
- 2026-W17: тема недели = <X>, гипотеза = <Y>

## Decisions Log
- 2026-04-23 REJECT: пост про Z, причина CEO: «слишком корпоративно»
- 2026-04-25 APPROVE: пост про W, правки: «убрал emoji»

## Performance Log
- 2026-04-23 X-пост #142: 47 кликов / 3 дня, тема=onboarding, формат=thread
```

### Кто пишет в какие секции

| Секция | Источник записи |
|---|---|
| Brand & Voice, ICP, Content Strategy, Email Strategy | Онбординг (CEO + интервью-агент) + ручные правки в дашборде |
| Research Notes, Competitors, Calendar | Агент в research / strategize нодах |
| Decisions Log | Dashboard при approve / reject |
| Performance Log | Отдельный daily-cron (агрегирует UTM-клики) |

### Запись и конфликты

- Атомарные операции через `memory-markdown` MCP.
- Конфликт-detection по `mtime` файла (если кто-то редактировал в дашборде во время agent run — последняя запись побеждает с предупреждением).
- Append-only для логов (`Decisions Log`, `Performance Log`, `Research Notes`).
- Версионирование через nightly git push в `solo-business-data` repo.

---

## 5. Deployment topology — где что живёт

| Что | Где |
|---|---|
| Код | GitHub `Solo-Business` repo, deploy на Railway |
| Runtime state (drafts, runs, clicks) | Railway Postgres |
| Markdown-память (`marketer.md`, `inbox/`) | Railway Persistent Volume `/data` (общий между worker и dashboard) |
| Креды (API keys) | Railway env vars (никогда в git, никогда в `/data`) |
| Backup памяти | Nightly git push в приватный repo `solo-business-data` |
| Большие медиа (v2 Instagram) | S3-compatible / Railway object storage (НЕ volume) |

### Day-in-the-life CEO

```
Mon 10:00  Cron tick → 3 драфта в очереди
Mon 10:01  Telegram: «3 драфта готовы»
Mon 10:15  CEO открыл дашборд (с телефона / ноута)
           Approve X, edit+approve LinkedIn, reject Email
Mon 10:16  Approved публикуются, UTM-клики начинают капать
Tue        CEO словил тренд → кинул в Telegram-бота → попадёт в Wed-tick
Wed 10:00  Cron tick → агент видит Tue-input в inbox/
Sun 23:00  Nightly git push памяти в backup-repo
```

---

## 6. Data model (Postgres)

```sql
-- Проекты (workspace'ы)
projects (
  id              uuid PRIMARY KEY,
  slug            text UNIQUE NOT NULL,
  display_name    text NOT NULL,
  status          text NOT NULL,                -- 'active' | 'paused' | 'archived'
  channels_active text[] NOT NULL,              -- ['x', 'linkedin', 'email']
  created_at      timestamptz DEFAULT now()
)

-- Запуски графа
agent_runs (
  id                  uuid PRIMARY KEY,
  project_id          uuid REFERENCES projects(id),
  agent_type          text NOT NULL,            -- 'marketer'
  trigger             text NOT NULL,            -- 'cron' | 'manual'
  status              text NOT NULL,            -- 'running' | 'success' | 'failed'
  started_at          timestamptz NOT NULL,
  finished_at         timestamptz,
  error               text,
  cost_usd            numeric(10, 4),
  langgraph_thread_id text
)

-- Драфты
drafts (
  id              uuid PRIMARY KEY,
  project_id      uuid REFERENCES projects(id),
  run_id          uuid REFERENCES agent_runs(id),
  channel         text NOT NULL,                -- 'x' | 'linkedin' | 'email'
  status          text NOT NULL,                -- 'pending' | 'approved' | 'rejected' | 'published' | 'failed'
  topic           text NOT NULL,
  content         jsonb NOT NULL,               -- shape per channel
  hypothesis_tag  text,                         -- 'tone:casual' | 'format:thread' для self A/B
  utm_link_id     uuid REFERENCES utm_links(id),
  ceo_notes       text,
  edited_content  jsonb,                        -- финальная версия после CEO edit
  created_at      timestamptz DEFAULT now(),
  decided_at      timestamptz,
  published_at    timestamptz,
  external_id     text                          -- ID в X/LI/Resend
)

-- UTM
utm_links (
  id              uuid PRIMARY KEY,
  project_id      uuid REFERENCES projects(id),
  draft_id        uuid REFERENCES drafts(id),
  short_code      text UNIQUE NOT NULL,
  target_url      text NOT NULL,
  utm_source      text, utm_medium text, utm_campaign text,
  created_at      timestamptz DEFAULT now()
)

clicks (
  id              uuid PRIMARY KEY,
  utm_link_id     uuid REFERENCES utm_links(id),
  ts              timestamptz DEFAULT now(),
  ip_hash         text,
  user_agent      text,
  referrer        text
)

-- E-feed
ceo_inputs (
  id              uuid PRIMARY KEY,
  project_id      uuid REFERENCES projects(id),  -- nullable = «общая идея»
  source          text NOT NULL,                  -- 'telegram'
  raw_text        text,
  attached_url    text,
  consumed_in_run uuid REFERENCES agent_runs(id),
  created_at      timestamptz DEFAULT now()
)

-- Research дедуп
research_seen (
  id              uuid PRIMARY KEY,
  project_id      uuid REFERENCES projects(id),
  url_hash        text NOT NULL,
  url             text NOT NULL,
  seen_at         timestamptz DEFAULT now(),
  UNIQUE (project_id, url_hash)
)

-- LangGraph встроенные таблицы (langgraph_checkpoints, langgraph_writes) — auto-managed
```

### Заметки

- `drafts.content` `jsonb` — shape per channel: X = `{body}`, LinkedIn = `{body, hashtags}`, Email = `{subject, body, cta_text, cta_url}`.
- `edited_content` хранится отдельно — диф между предложением агента и финалом CEO == ценный сигнал.
- `hypothesis_tag` — единица self A/B анализа.
- `ceo_inputs.consumed_in_run` — гарантия что input не используется дважды.

---

## 7. Онбординг нового проекта

### Wizard (4 шага в дашборде)

1. **Basics (form)**: slug, display_name, one-liner, target_url, channels_active.
2. **Import artifacts (optional)**: URLs (лендинг, README, twitter), drag&drop файлов (`.md`, `.pdf`, `.txt`). Запускается отдельный LangGraph `onboarding_graph`: `fetch_artifacts → extract_brand_signals → write_draft_memory`.
3. **Interview**: агент читает черновую `marketer.md`, делает gap analysis, задаёт ТОЛЬКО недостающие вопросы (max 10) через чат-интерфейс с streaming. Минимальные обязательные пробелы для заполнения: tone of voice, ICP боли, запретные темы, cadence, размер email-списка.
4. **Review & confirm**: финальный `marketer.md` показывается целиком, CEO правит руками если хочет. `[Confirm & Activate]` → `status='active'`, cron включается.

### Реализация — `onboarding_graph` (отдельный LangGraph)

- `fetch_artifacts` → парсит через MarkItDown (HTML/PDF) или readability.
- `extract_brand_signals` → LLM-структурирует в JSON по schema (brand, ICP, pillars, ...).
- `gap_analysis` → LLM решает каких полей не хватает, формирует вопросы.
- `interview_loop` → стримит вопросы в дашборд через WebSocket / SSE, ждёт ответы.
- `compose_memory` → собирает финальный `marketer.md`.

### Off-MVP

- Импорт из Notion / Linear / Google Docs API.
- Auto-detect конкурентов.

---

## 8. MCP-серверы (инвентарь)

| Сервер | Tools | Назначение |
|---|---|---|
| `publisher-x` | `post_tweet`, `post_thread`, `delete_tweet`, `get_tweet_metrics` | X publishing (text only в v1) |
| `publisher-linkedin` | `post_update`, `delete_post` | LinkedIn personal profile posting |
| `mailer-resend` | `send_campaign`, `get_campaign_stats` | Email через Resend |
| `search-tavily` | `search`, `extract` | Web research |
| `shortener-utm` | `create_short`, `get_clicks` | UTM-shortener (свой эндпоинт `/r/<code>` на dashboard) |
| `memory-markdown` | `read_section`, `write_section`, `append_section`, `read_full` | Чтение/запись markdown-памяти, mtime-conflict-detection |
| `queue-postgres` | `enqueue_draft`, `list_pending`, `approve`, `reject`, `mark_published` | CRUD драфтов |
| `inbox-reader` | `list_unconsumed`, `mark_consumed` | Читает `ceo_inputs` + `inbox/` файлы |

### Принципы дизайна

1. **Один сервер — один внешний контракт.** publisher-x не знает про LinkedIn.
2. **Идемпотентность.** `enqueue_draft` принимает `idempotency_key` — повторный вызов не создаёт дубль.
3. **Структурированные ошибки.** `{ok: false, error_code: 'rate_limited' | 'unauthorized' | 'invalid_input', retry_after?: int}`.
4. **Переиспользуемость.** Будущий аналитик-агент использует те же `search-tavily`, `memory-markdown`.

### Использование в LangGraph

publisher-* и mailer-resend дёргаются ТОЛЬКО в publish-sub-graph (после approve). Основной cron-граф их не видит. Это изоляция «генерация» от «отправка».

---

## 9. Dashboard UX и approval workflow

### Стек

Next.js 15 (App Router) + shadcn/ui + Tailwind. Backend = FastAPI. Magic-link auth через Resend (single CEO, env-bound).

### Страницы

```
/                           → Login (magic link)
/projects                   → список проектов + [+Add new project]
/projects/<slug>            → обзор проекта
/projects/<slug>/queue      → ОЧЕРЕДЬ драфтов (главный экран)
/projects/<slug>/memory     → MD-редактор marketer.md (live edit)
/projects/<slug>/analytics  → UTM-клики, approve/reject ratio
/projects/<slug>/runs       → история agent_runs (debug)
/onboarding/<slug>          → wizard для нового проекта
```

### Главный экран `/queue`

- Карточка на каждый pending draft.
- Inline-edit content (textarea).
- Видны: `hypothesis_tag`, использованные research-источники (collapsible), для email — subject + список получателей + кол-во.
- Кнопки `[Approve & Publish]`, `[Reject (with reason)]`, `[Edit]`.
- Вверху `[Run agent now ▶]` — manual trigger в обход cron.

### Approval actions

1. **Approve** → `POST /api/drafts/<id>/approve` → `queue-postgres.approve` → publish sub-graph асинхронно (FastAPI BackgroundTasks или arq) → publisher-MCP постит → пишет `external_id`.
2. **Reject** → форма с причиной (свободный текст) → `queue-postgres.reject` → `memory-markdown.append_section("Decisions Log", ...)`. Эта запись попадёт в strategize-ноду следующего tick'а.
3. **Edit** → inline textarea, `edited_content` сохраняется отдельно от `content`. Diff = сигнал для будущего обучения.

### Telegram-bot

**Команды:**
- `/start` — auth (chat_id == env CEO_CHAT_ID).
- `/queue` — quick view pending drafts.
- `/projects` — список с статусами.
- `/pause <slug>` / `/resume <slug>` — выключить cron.

**Inputs (E-feed):**
- Сообщение без `/` = идея/ссылка → запись в `ceo_inputs`.
- Forward поста из канала → text + url.
- Голосовое → Whisper → text.

**Notifications:**
- Создан 1+ драфт: «3 черновика готовы для kbtu-bot [link]».
- Publish failed: «Не получилось запостить в X (rate limit). Retry [link]».
- Daily digest 9:00: «Вчера: 3 апрува, 1 реджект, 47 кликов».

---

## 10. Error handling, observability, costs

### Failure modes

| Что падает | Стратегия |
|---|---|
| LLM 5xx / timeout | Retry exp.backoff (3 попытки) → fail run → Telegram alert |
| Tavily rate limit | Cache fallback → partial run (skip research) |
| X / LinkedIn 401 | Status `failed`, alert «refresh token», CEO re-auth в дашборде |
| Resend bounce / hard fail | Status `failed`, причина видна |
| Postgres недоступен | Worker падает → Railway restart → LangGraph checkpointer resume |
| Volume corruption | Auto-fallback на git-commit из `solo-business-data` |
| Очередь pending > 10 / 3+ дня | Auto-pause cron, Telegram alert «CEO в отпуске?» |
| Дубль публикации | Idempotency через `drafts.external_id` |

### Observability

- **Логи:** structured JSON в stdout → Railway logs. Поля: `run_id`, `project_id`, `node_name`, `level`, `event`, `cost_tokens`, `cost_usd`.
- **Tracing:** LangSmith free tier, каждый run = trace.
- **Метрики (`/analytics`):** approve/reject ratio per channel, средняя цена 1 драфта, средний CTR per channel × hypothesis_tag, lead time от cron-tick до первого approve.
- **Health:** `/health` + Railway healthcheck.
- **Alerts (Telegram):** `agent_run.failed`, `publish.failed`, `pending > 10`.

### Costs (ожидаемые $/мес для MVP)

| Компонент | Цена |
|---|---|
| Claude / OpenAI API | $20-60 |
| Tavily | $0 (free tier 1k/мес) |
| Railway (subscription есть) | $20 |
| Resend | $0 (3k emails/мес free) |
| X API basic | $0 |
| LinkedIn personal posting | $0 |
| LangSmith | $0 (free до 5k traces) |
| **Итого** | **~$40-100/мес** |

Жёсткий cost-budget per run пишется в `agent_runs.cost_usd`. Алерт если суммарно за день переваливает за порог.

### Privacy / safety

- Markdown-память не утекает в логи (filter at log layer).
- Telegram-бот игнорирует не-CEO `chat_id`.
- Dashboard за magic-link auth.
- API-creds только в Railway env vars.
- Pre-publish content filter: regex/LLM-проверка на (a) запретные темы из `## Brand & Voice`, (b) утечка ключей в текст поста.

---

## 11. Testing strategy

### Принцип

Тестируем то что **легко сломать незаметно**. Не покрываем 100%.

### Unit (pytest)

- Каждая LangGraph-нода — pure function от state → state. Мокаем MCP-клиент.
- `memory-markdown`: read/write/append, mtime-conflict-detection.
- `shortener-utm`: создание короткого кода, redirect, лог клика, дедуп.
- `queue-postgres`: state transitions (pending → approved → published), идемпотентность.
- Content adapters: X ≤ 280, LinkedIn в рамках, email subject валиден.

### Integration

- Полный onboarding flow с mock-артефактами и fake interview answers → проверка финальной `marketer.md`.
- Полный cron-tick на test-проекте: Tavily mocked, LLM на cheapest model (haiku) с фикcированным seed → драфты появились в БД с правильными полями.
- Approve + publish: mock publisher-MCP → status и external_id обновились.
- Reject + decision log: запись попала в `## Decisions Log`, читается в next-tick strategize-ноде.

### E2E (Playwright)

- `/queue` → approve → POST + UI-update.
- Onboarding wizard: пройти 4 шага → активный проект.

### Что НЕ тестируем

- LLM-output по содержанию (нестабильный, дорого, бесполезно).
- Реальные X / LinkedIn API в CI (мок). Реальные API проверяем staging-проектом.

### Тестовая инфра

- Postgres в CI: GitHub Actions `services: postgres`.
- LLM в CI: cheapest Haiku или мок с pre-recorded responses.
- Files: pytest fixtures с tmp directory.

### Pre-deploy checklist (manual)

- LangSmith trace одного полного cron-tick без ошибок.
- Approve один draft в каждом из 3 каналов на test-проекте → проверка реальной публикации.
- Volume backup существует и читается.

---

## 12. Open questions / future work

- **Параллельный run** по нескольким проектам (когда станет 3+).
- **Учёт** approve/reject паттернов для prompt-tuning (не fine-tuning) — autoupdate strategize-промпта на базе последних 50 решений.
- **A/B reporter** — еженедельный авто-отчёт «гипотеза X дала 2× CTR vs Y».
- **Roster expansion**: после маркетолога — аналитик (читает Postgres + UTM, шлёт инсайты), затем продакт-стратег.
- **Telegram-публикация** для проектов где это основной канал (например, kbtu-bot имеет свой канал).
- **Image gen для IG** — Flux / Imagen + Canva-like композиция.

---

## 13. Repo layout (предварительный)

```
Solo-Business/
├── apps/
│   ├── worker/              # LangGraph + cron
│   │   ├── graphs/
│   │   │   ├── marketer.py
│   │   │   ├── publish.py
│   │   │   └── onboarding.py
│   │   ├── nodes/
│   │   ├── scheduler.py
│   │   └── main.py
│   ├── dashboard/
│   │   ├── api/             # FastAPI
│   │   └── web/             # Next.js
│   └── bot/                 # python-telegram-bot
├── mcp_servers/
│   ├── publisher_x/
│   ├── publisher_linkedin/
│   ├── mailer_resend/
│   ├── search_tavily/
│   ├── shortener_utm/
│   ├── memory_markdown/
│   ├── queue_postgres/
│   └── inbox_reader/
├── shared/
│   ├── db/                  # SQLAlchemy models, migrations
│   └── schemas/             # Pydantic
├── docs/
│   └── superpowers/specs/
├── tests/
├── pyproject.toml
└── README.md
```
