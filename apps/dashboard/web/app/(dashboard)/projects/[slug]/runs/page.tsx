'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api, type AgentRunSummary } from '@/lib/api';

const STATUS_DOT: Record<string, string> = {
  success: 'bg-green-400',
  failed: 'bg-red-400',
  running: 'bg-yellow-400',
};

export default function RunsPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [runs, setRuns] = useState<AgentRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.listRuns(slug).then(r => setRuns(r.runs)).finally(() => setLoading(false));
  }, [slug, router]);

  function toggleExpand(id: string) {
    setExpanded(prev => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;

  return (
    <div className="p-8">
      <h1 className="text-[18px] font-semibold text-white mb-6">Runs</h1>

      <div className="space-y-2">
        {runs.map(run => {
          const isOpen = expanded.has(run.id);
          const label = run.draft_count > 0
            ? `${run.trigger} · ${run.draft_count} draft${run.draft_count !== 1 ? 's' : ''} created`
            : `${run.trigger} · ${run.status}`;
          const meta = [
            new Date(run.started_at).toLocaleString(),
            (run as AgentRunSummary & { duration_s?: number }).duration_s != null
              ? `${(run as AgentRunSummary & { duration_s?: number }).duration_s}s`
              : null,
            run.cost_usd != null ? `$${parseFloat(run.cost_usd).toFixed(3)}` : null,
          ].filter(Boolean).join(' · ');

          return (
            <div key={run.id} className="bg-[#111] border border-[#1f1f1f] rounded-lg overflow-hidden">
              <div
                className="flex items-center gap-3 px-4 py-3.5 cursor-pointer"
                onClick={() => (run.error || run.status === 'failed') && toggleExpand(run.id)}
              >
                <div className={`w-2 h-2 rounded-full flex-shrink-0 ${STATUS_DOT[run.status] ?? 'bg-[#444]'}`} />
                <div className="flex-1">
                  <div className="text-[12px] text-[#ddd]">{label}</div>
                  <div className="text-[10px] text-[#555] mt-0.5">{meta}</div>
                </div>
                {(run.error || run.status === 'failed') && (
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none"
                    className={`transition-transform ${isOpen ? 'rotate-180' : ''}`}>
                    <path d="M2 4l4 4 4-4" stroke="#444" strokeWidth="1.2" strokeLinecap="round"/>
                  </svg>
                )}
              </div>
              {isOpen && run.error && (
                <div className="px-4 pb-3">
                  <p className="text-[11px] text-red-400 font-mono bg-red-950/30 border border-red-900/40 rounded px-3 py-2">
                    {run.error}
                  </p>
                </div>
              )}
            </div>
          );
        })}

        {runs.length === 0 && (
          <p className="text-[#444] text-sm text-center py-12">No runs yet.</p>
        )}
      </div>
    </div>
  );
}
