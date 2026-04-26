'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api, type ProjectSummary } from '@/lib/api';

function timeAgo(iso: string | null): string {
  if (!iso) return 'never';
  const diff = Date.now() - new Date(iso).getTime();
  const h = Math.floor(diff / 3600000);
  if (h < 1) return 'just now';
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

const STATUS_STYLE: Record<string, string> = {
  active: 'bg-green-950 border border-green-900 text-green-400',
  paused: 'bg-yellow-950 border border-yellow-900 text-yellow-400',
  archived: 'bg-[#1a1a1a] border border-[#2a2a2a] text-[#666]',
};

export default function ProjectsPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.listProjects().then(r => setProjects(r.projects)).finally(() => setLoading(false));
  }, [router]);

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-[18px] font-semibold text-white">Projects</h1>
          <p className="text-[12px] text-[#555] mt-1">
            {projects.filter(p => p.status === 'active').length} active
          </p>
        </div>
        <Link
          href="/onboarding/new"
          className="flex items-center gap-1.5 bg-blue-500 text-white text-[12px] font-medium px-3.5 py-1.5 rounded-md hover:bg-blue-600 transition-colors"
        >
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
            <path d="M5.5 1v9M1 5.5h9" stroke="white" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
          New project
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-3">
        {projects.map(p => (
          <div key={p.slug} className="bg-[#111] border border-[#1f1f1f] rounded-xl p-[18px]">
            <div className="flex items-start justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center text-[12px] font-bold text-white flex-shrink-0">
                  {p.slug[0].toUpperCase()}
                </div>
                <div>
                  <div className="text-[13px] font-semibold text-white">{p.display_name}</div>
                  <div className="text-[10px] text-[#555] mt-0.5">
                    {p.channels_active.map(c => c.toUpperCase()).join(' · ')}
                  </div>
                </div>
              </div>
              <span className={`text-[9px] rounded px-2 py-0.5 ${STATUS_STYLE[p.status] ?? STATUS_STYLE.archived}`}>
                {p.status}
              </span>
            </div>

            <div className="flex gap-2 mb-4">
              {[
                { label: 'pending', value: p.pending_count },
                { label: 'published', value: p.published_count },
                { label: 'last run', value: timeAgo(p.last_run_at) },
              ].map(stat => (
                <div key={stat.label} className="bg-[#0d0d0d] border border-[#1a1a1a] rounded-md px-2.5 py-1.5 text-center flex-1">
                  <div className="text-[14px] font-semibold text-white">{stat.value}</div>
                  <div className="text-[9px] text-[#555] mt-0.5">{stat.label}</div>
                </div>
              ))}
            </div>

            <Link href={`/projects/${p.slug}/queue`} className="text-[11px] text-blue-400 hover:text-blue-300">
              Open →
            </Link>
          </div>
        ))}

        <Link
          href="/onboarding/new"
          className="bg-[#0d0d0d] border border-dashed border-[#1f1f1f] rounded-xl p-[18px] flex flex-col items-center justify-center gap-2 hover:border-[#333] transition-colors cursor-pointer"
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
            <path d="M12 4v16M4 12h16" stroke="#2a2a2a" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
          <span className="text-[12px] text-[#333]">Add project</span>
        </Link>
      </div>

      {projects.length === 0 && (
        <p className="text-[#555] text-sm text-center mt-12">No projects yet.</p>
      )}
    </div>
  );
}
