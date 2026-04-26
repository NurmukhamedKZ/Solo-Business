'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api, type Draft } from '@/lib/api';

export default function QueuePage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [edited, setEdited] = useState<Record<string, string>>({});
  const [rejecting, setRejecting] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState('');

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    refresh();
  }, [slug]);

  async function refresh() {
    setLoading(true);
    try {
      const r = await api.listDrafts(slug);
      setDrafts(r.drafts);
      setExpanded(new Set(r.drafts.length > 0 ? [r.drafts[0].id] : []));
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove(d: Draft) {
    const editedBody = edited[d.id];
    const editedContent = editedBody !== undefined && editedBody !== d.content.body
      ? { body: editedBody } : undefined;
    await api.approve(slug, d.id, editedContent);
    await refresh();
  }

  async function handleReject(d: Draft) {
    if (!rejectReason.trim()) return;
    await api.reject(slug, d.id, rejectReason.trim());
    setRejecting(null);
    setRejectReason('');
    await refresh();
  }

  async function handleTriggerRun() {
    await api.triggerRun(slug);
    await refresh();
  }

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
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-[18px] font-semibold text-white">Pending Drafts</h1>
          <p className="text-[12px] text-[#555] mt-1">
            {drafts.length} draft{drafts.length !== 1 ? 's' : ''} waiting for review
          </p>
        </div>
        <button
          onClick={handleTriggerRun}
          className="flex items-center gap-1.5 bg-[#1a1a1a] border border-[#2a2a2a] text-[#ccc] text-[12px] px-3.5 py-1.5 rounded-md hover:border-[#444] transition-colors"
        >
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
            <polygon points="2,1 10,5.5 2,10" fill="#ccc"/>
          </svg>
          Run agent now
        </button>
      </div>

      <div className="space-y-3">
        {drafts.map(d => {
          const isOpen = expanded.has(d.id);
          const body = edited[d.id] ?? d.content.body;

          return (
            <div key={d.id} className="bg-[#111] border border-[#1f1f1f] rounded-xl overflow-hidden">
              <div
                className="flex items-center gap-2 px-[18px] py-3.5 cursor-pointer"
                onClick={() => toggleExpand(d.id)}
              >
                <span className="bg-[#1a1a1a] border border-[#252525] rounded px-2 py-0.5 text-[10px] text-[#888] tracking-wide">
                  {d.channel.toUpperCase()}
                </span>
                <span className="text-[12px] text-[#666]">{d.topic}</span>
                {d.hypothesis_tag && (
                  <span className="ml-auto bg-[#1a1a1a] rounded px-2 py-0.5 text-[9px] text-[#555]">
                    {d.hypothesis_tag}
                  </span>
                )}
                <svg
                  width="12" height="12" viewBox="0 0 12 12" fill="none"
                  className={`${d.hypothesis_tag ? '' : 'ml-auto'} transition-transform ${isOpen ? 'rotate-180' : ''}`}
                >
                  <path d="M2 4l4 4 4-4" stroke="#444" strokeWidth="1.2" strokeLinecap="round"/>
                </svg>
              </div>

              {isOpen && (
                <div className="px-[18px] pb-[18px]">
                  <textarea
                    className="w-full bg-[#0d0d0d] border border-[#1a1a1a] rounded-md p-3 text-[12px] text-[#ccc] leading-relaxed resize-none outline-none font-mono focus:border-[#333]"
                    rows={4}
                    value={body}
                    onChange={e => setEdited(p => ({ ...p, [d.id]: e.target.value }))}
                  />
                  <div className="flex items-center justify-between mt-2">
                    <span className="text-[10px] text-[#444]">{body.length} chars</span>
                    <div className="flex gap-2">
                      {rejecting === d.id ? (
                        <>
                          <input
                            autoFocus
                            placeholder="Reason for rejection…"
                            value={rejectReason}
                            onChange={e => setRejectReason(e.target.value)}
                            onKeyDown={e => e.key === 'Enter' && handleReject(d)}
                            className="bg-[#1a1a1a] border border-[#2a2a2a] rounded-md px-3 py-1.5 text-[11px] text-[#ccc] outline-none w-52"
                          />
                          <button
                            onClick={() => handleReject(d)}
                            className="bg-red-900 border border-red-800 text-red-300 rounded-md px-3 py-1.5 text-[11px]"
                          >
                            Confirm reject
                          </button>
                          <button
                            onClick={() => { setRejecting(null); setRejectReason(''); }}
                            className="text-[#555] text-[11px] px-2"
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            onClick={() => setRejecting(d.id)}
                            className="bg-[#1a1a1a] border border-[#2a2a2a] text-[#888] rounded-md px-3.5 py-1.5 text-[11px] hover:border-[#444]"
                          >
                            Reject
                          </button>
                          <button
                            onClick={() => handleApprove(d)}
                            className="bg-blue-500 text-white rounded-md px-4 py-1.5 text-[11px] font-medium hover:bg-blue-600"
                          >
                            Approve & Publish
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}

        {drafts.length === 0 && (
          <div className="text-center py-16 text-[#444] text-sm">No pending drafts.</div>
        )}
      </div>
    </div>
  );
}
