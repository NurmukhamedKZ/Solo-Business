'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api, type AnalyticsData } from '@/lib/api';

export default function AnalyticsPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.getAnalytics(slug).then(setData).finally(() => setLoading(false));
  }, [slug, router]);

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;
  if (!data) return <div className="p-8 text-[#555] text-sm">No analytics data.</div>;

  const maxClicks = Math.max(...data.drafts_by_clicks.map(d => d.clicks), 1);

  return (
    <div className="p-8">
      <h1 className="text-[18px] font-semibold text-white mb-6">Analytics</h1>

      <div className="grid grid-cols-3 gap-3 mb-6">
        {[
          { label: 'Total clicks', value: data.total_clicks },
          { label: 'Approve rate', value: `${Math.round(data.approve_rate * 100)}%` },
          { label: 'Avg cost / run', value: data.avg_cost_usd != null ? `$${data.avg_cost_usd.toFixed(3)}` : '—' },
        ].map(stat => (
          <div key={stat.label} className="bg-[#111] border border-[#1f1f1f] rounded-xl p-4">
            <p className="text-[11px] text-[#555] mb-2">{stat.label}</p>
            <p className="text-[24px] font-bold text-white">{stat.value}</p>
          </div>
        ))}
      </div>

      {data.drafts_by_clicks.length > 0 && (
        <div className="bg-[#111] border border-[#1f1f1f] rounded-xl p-4">
          <p className="text-[11px] text-[#666] mb-4">Clicks by post</p>
          <div className="space-y-3">
            {data.drafts_by_clicks.map(d => (
              <div key={d.draft_id} className="flex items-center gap-3">
                <span className="text-[10px] text-[#888] w-32 overflow-hidden text-ellipsis whitespace-nowrap flex-shrink-0">
                  {d.topic}
                </span>
                <div className="flex-1 bg-[#1a1a1a] rounded h-1.5 overflow-hidden">
                  <div
                    className="h-full bg-blue-500 rounded"
                    style={{ width: `${(d.clicks / maxClicks) * 100}%` }}
                  />
                </div>
                <span className="text-[10px] text-[#aaa] w-6 text-right flex-shrink-0">{d.clicks}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {data.drafts_by_clicks.length === 0 && (
        <p className="text-[#444] text-sm">No published drafts with UTM links yet.</p>
      )}
    </div>
  );
}
