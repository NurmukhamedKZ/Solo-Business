const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? 'http://localhost:8000';

function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('dashboard_token');
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers ?? {}),
    },
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export interface Draft {
  id: string;
  channel: string;
  topic: string;
  content: { body: string };
  hypothesis_tag: string | null;
  created_at: string | null;
}

export interface ProjectSummary {
  slug: string;
  display_name: string;
  status: 'active' | 'paused' | 'archived';
  channels_active: string[];
  target_url: string;
  pending_count: number;
  published_count: number;
  last_run_at: string | null;
}

export interface AnalyticsData {
  total_clicks: number;
  approve_rate: number;
  avg_cost_usd: number | null;
  drafts_by_clicks: { draft_id: string; topic: string; channel: string; clicks: number }[];
}

export interface AgentRunSummary {
  id: string;
  trigger: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  error: string | null;
  cost_usd: string | null;
  draft_count: number;
}

export const api = {
  setToken(token: string) {
    localStorage.setItem('dashboard_token', token);
  },
  hasToken(): boolean {
    return getToken() !== null;
  },

  // Drafts
  listDrafts(slug: string) {
    return apiFetch<{ drafts: Draft[] }>(`/api/projects/${slug}/drafts`);
  },
  approve(slug: string, draftId: string, editedContent?: { body: string }) {
    return apiFetch<{ ok: boolean }>(
      `/api/projects/${slug}/drafts/${draftId}/approve`,
      { method: 'POST', body: JSON.stringify({ edited_content: editedContent }) }
    );
  },
  reject(slug: string, draftId: string, reason: string) {
    return apiFetch<{ ok: boolean }>(
      `/api/projects/${slug}/drafts/${draftId}/reject`,
      { method: 'POST', body: JSON.stringify({ reason }) }
    );
  },

  // Projects
  listProjects() {
    return apiFetch<{ projects: ProjectSummary[] }>('/api/projects');
  },
  createProject(data: { slug: string; display_name: string; one_liner: string; target_url?: string; channels_active: string[] }) {
    return apiFetch<{ ok: boolean; slug: string }>('/api/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // Memory
  getMemory(slug: string) {
    return apiFetch<{ content: string; updated_at: string | null }>(`/api/projects/${slug}/memory`);
  },
  saveMemory(slug: string, content: string) {
    return apiFetch<{ ok: boolean }>(`/api/projects/${slug}/memory`, {
      method: 'PUT',
      body: JSON.stringify({ content }),
    });
  },

  // Analytics
  getAnalytics(slug: string) {
    return apiFetch<AnalyticsData>(`/api/projects/${slug}/analytics`);
  },

  // Runs
  listRuns(slug: string) {
    return apiFetch<{ runs: AgentRunSummary[] }>(`/api/projects/${slug}/runs`);
  },
  triggerRun(slug: string) {
    return apiFetch<{ ok: boolean; run_id: string }>(`/api/projects/${slug}/runs`, { method: 'POST' });
  },

  // Onboarding
  confirmOnboarding(slug: string, content: string, answers: Record<string, string>) {
    return apiFetch<{ ok: boolean }>(`/api/projects/${slug}/onboarding/confirm`, {
      method: 'POST',
      body: JSON.stringify({ content, answers }),
    });
  },
};
