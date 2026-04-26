# Dashboard UI — Design v1

**Author:** Nurmukhamed  
**Date:** 2026-04-26  
**Status:** Approved for implementation planning

---

## 1. Goals

Build a complete, visually polished web dashboard for the Solo-Business platform. The current codebase has a basic login page and a plain queue page. This spec covers everything that needs to be added or redesigned.

**In scope:**
1. App shell — shared layout with persistent sidebar
2. `/projects` — projects list with stats
3. `/projects/[slug]/queue` — redesigned draft review screen (currently exists but plain)
4. `/projects/[slug]/memory` — full-file markdown editor
5. `/projects/[slug]/analytics` — UTM clicks and approve/reject metrics
6. `/projects/[slug]/runs` — agent run history
7. `/onboarding/[slug]` — 4-step new project wizard

**Not in scope:** project overview page (`/projects/[slug]`), real-time streaming in interview step (polling is fine for MVP), mobile layout.

---

## 2. Visual Design

**Theme:** Dark minimal. Black/near-black backgrounds (`#0a0a0a` page, `#0d0d0d` sidebar, `#111` cards), `#1f1f1f`–`#2a2a2a` borders, `#3b82f6` blue as the single accent, `#4ade80` green for success states, `#f87171` red for errors.

**Typography:** System font stack (`-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`). Monospace (`'SF Mono', Monaco, monospace`) for markdown editors and slugs.

**Icons:** Thin stroke SVG icons inline (no emoji, no icon library dependency). Each nav item gets its own 13×13 SVG: list lines (Queue), document (Memory), bar chart (Analytics), clock (Runs), back arrow (All projects).

---

## 3. App Shell

A new Next.js route group `app/(dashboard)/` with a shared `layout.tsx`. All project pages live inside this group. The onboarding wizard lives outside at `app/onboarding/[slug]/`.

**Sidebar (200px, fixed):**
- Top: "Solo-Business" wordmark
- Project switcher: avatar (first letter, blue bg) + project slug + chevron. Clicking navigates to `/projects`.
- Nav section with 4 items: Queue (with pending draft count badge), Memory, Analytics, Runs
- Bottom: "← All projects" link back to `/projects`
- Active item: `#1a1a1a` background + white text. Inactive: `#555` text.

**Main content area:** `flex:1`, `padding: 28px 32px`, scrollable.

**Auth:** Same token-based auth as today. Shell checks for token on mount; redirects to `/login` if missing. After login, redirect to `/projects` instead of the hardcoded `/projects/kbtu-bot/queue`.

---

## 4. Pages

### 4.1 `/projects` — Projects list

**Layout:** Page header ("Projects" + active project count) with a "New project" blue button top-right. Body is a 2-column card grid.

**Project card:** Avatar + name + channel tags + status badge (`active` = green, `paused` = yellow, `archived` = grey). Three stat pills: pending drafts, total published, last run relative time. "Open →" link to queue.

**Empty slot:** Dashed border card with a `+` icon and "Add project" label. Clicking navigates to `/onboarding/new` — a static route that renders the wizard at Step 1. After Step 1 creates the project, the page does `router.replace('/onboarding/[slug]')` so subsequent steps are bookmarkable.

### 4.2 `/projects/[slug]/queue` — Draft queue (redesign)

**Header:** "Pending Drafts" title + count subtitle + "▶ Run agent now" outline button (calls `POST /api/projects/{slug}/runs`).

**Draft card:**
- Channel badge (e.g. `X`), topic text, hypothesis_tag chip (right-aligned)
- Editable `<textarea>` with the draft body (dark code-like background)
- Char count below textarea
- Row: `Reject` outline button + `Approve & Publish` blue button

**Collapsed state:** Cards beyond the first show only the channel badge + topic + expand chevron. Clicking expands inline.

**Empty state:** "No pending drafts." centered message.

### 4.3 `/projects/[slug]/memory` — Markdown editor

**Header:** "Memory" title + "marketer.md — last edited X ago" subtitle + `Discard` / `Save` buttons (Save is blue, disabled when no unsaved changes).

**Editor:** A `<textarea>` styled as a code editor: monospace font, `#0d0d0d` background, `#1a1a1a` border, 1.7 line-height. Fills the available height. No syntax highlighting library — plain textarea is sufficient for MVP.

**Footer bar:** "Unsaved changes" indicator (left) + "Ctrl+S to save" hint (right). Ctrl+S triggers save.

**Save action:** `PUT /api/projects/{slug}/memory` with the full file content. On success, update the "last edited" timestamp.

### 4.4 `/projects/[slug]/analytics`

**Stats row:** Three metric cards — Total clicks, Approve rate (approved / total decided), Avg cost/run (last 5 runs).

**Clicks by post table:** List of published drafts with a horizontal bar showing relative click count and absolute number. Sorted by clicks descending.

### 4.5 `/projects/[slug]/runs`

**List:** One row per `agent_run`, newest first. Each row: status dot (green = success, red = failed, yellow = running), description ("cron tick · N drafts created" or "manual trigger"), timestamp, duration, cost. Chevron on right — clicking expands to show `error` text if failed.

### 4.6 `/onboarding/[slug]` — 4-step wizard

Lives outside the dashboard shell (no sidebar). Progress bar with 4 numbered steps at top.

**Step 1 — Basics**
Fields: `slug`* (monospace input), `display_name`*, `one_liner`*, `target_url` (optional — labelled with an "optional" badge and helper text "Used for UTM link generation. Can be added later."), `channels_active`* (toggle chips: X, LinkedIn, Email).

**Step 2 — Import artifacts (optional)**
URL textarea (one per line) + drag-and-drop file zone (`.md`, `.pdf`, `.txt`). Buttons: `← Back`, `Skip`, `Import & Next →`. On import, calls `POST /api/projects/{slug}/onboarding/import` which enqueues artifact processing.

**Step 3 — Interview**
Chat interface. Agent messages on the left (bot avatar), CEO answers on the right (blue bubbles). Input + Send button at bottom. "Question X of Y" counter below input. Polls `GET /api/projects/{slug}/onboarding/status` every 2s for next agent question. MVP: max 5 questions, no streaming.

**Step 4 — Review & Confirm**
Full `marketer.md` content in an editable textarea (same style as Memory page). `← Back` + `Confirm & Activate` (green button). Confirm calls `POST /api/projects/{slug}/onboarding/confirm` → sets `status='active'`, enables cron.

---

## 5. New API Endpoints

All under `apps/dashboard/api/`. Auth via existing `require_bearer` dependency.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/projects` | List all projects with stats (pending count, published count, last run) |
| `POST` | `/api/projects` | Create project row + scaffold `data/projects/{slug}/marketer.md` |
| `GET` | `/api/projects/{slug}/memory` | Read `marketer.md` → `{content: str, updated_at: str}` |
| `PUT` | `/api/projects/{slug}/memory` | Write full `marketer.md` content |
| `GET` | `/api/projects/{slug}/analytics` | Click totals, approve/reject counts, per-draft click breakdown |
| `GET` | `/api/projects/{slug}/runs` | List `agent_runs` newest-first, with error field |
| `POST` | `/api/projects/{slug}/runs` | Manual trigger: enqueue one cron tick |
| `POST` | `/api/projects/{slug}/onboarding/import` | Accept URLs + files, kick off artifact processing |
| `GET` | `/api/projects/{slug}/onboarding/status` | Return next interview question or `{done: true}` |
| `POST` | `/api/projects/{slug}/onboarding/answer` | Submit answer to current interview question |
| `POST` | `/api/projects/{slug}/onboarding/confirm` | Activate project (`status='active'`) |

---

## 6. Frontend File Structure

```
apps/dashboard/web/app/
├── (dashboard)/
│   ├── layout.tsx               ← NEW: sidebar shell
│   └── projects/
│       ├── page.tsx             ← NEW: projects list
│       └── [slug]/
│           ├── queue/
│           │   └── page.tsx     ← MOVE + REDESIGN (currently at app/projects/[slug]/queue/)
│           ├── memory/
│           │   └── page.tsx     ← NEW
│           ├── analytics/
│           │   └── page.tsx     ← NEW
│           └── runs/
│               └── page.tsx     ← NEW
├── onboarding/
│   ├── new/
│   │   └── page.tsx             ← NEW: entry point, renders wizard at step 1
│   └── [slug]/
│       └── page.tsx             ← NEW: steps 2–4 after project is created
├── login/
│   └── page.tsx                 ← UPDATE: redirect to /projects after login
└── page.tsx                     ← UPDATE: redirect to /projects
```

New shared types go in `lib/api.ts` (extend existing).

---

## 7. What Is Not Changing

- FastAPI app entry point (`apps/dashboard/api/main.py`) — only new routers added
- Auth mechanism — same `DASHBOARD_AUTH_TOKEN` bearer token
- Existing `/api/projects/{slug}/drafts` endpoints — only UI changes on top
- `mcp_servers/` — no changes
- `apps/worker/` — no changes (manual run trigger just calls existing scheduler entry point)

---

## 8. Open Questions

- **Interview step implementation:** The onboarding LangGraph (`onboarding_graph`) is not yet built. For MVP, Step 3 can be a static form with the 5 known gap questions (tone, ICP pains, forbidden topics, cadence, email list size) rather than a live agent. This avoids blocking UI work on graph implementation.
- **File upload in Step 2:** Browser File API → `multipart/form-data` to FastAPI. Simple enough; artifact processing can be async (fire-and-forget for MVP).
