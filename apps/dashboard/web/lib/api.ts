const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? 'http://localhost:8000';

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(init.headers ?? {}),
    },
  });
  if (res.status === 401 && typeof window !== 'undefined') {
    window.location.href = '/login';
    throw new Error('401');
  }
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
  // Auth
  login(email: string, password: string) {
    return apiFetch<{ ok: boolean }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },
  register(email: string, password: string) {
    return apiFetch<{ ok: boolean }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },
  logout() {
    return apiFetch<{ ok: boolean }>('/api/auth/logout', { method: 'POST' });
  },
  me() {
    return apiFetch<{ id: string; email: string }>('/api/auth/me');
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
