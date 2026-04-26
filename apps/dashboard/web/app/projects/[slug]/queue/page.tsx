'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';

import { api, type Draft } from '@/lib/api';

export default function QueuePage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);
  const [edited, setEdited] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!api.hasToken()) {
      router.push('/login');
      return;
    }
    refresh();
  }, [slug]);

  async function refresh() {
    setLoading(true);
    try {
      const r = await api.listDrafts(slug);
      setDrafts(r.drafts);
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove(d: Draft) {
    const editedBody = edited[d.id];
    const editedContent =
      editedBody !== undefined && editedBody !== d.content.body
        ? { body: editedBody }
        : undefined;
    await api.approve(slug, d.id, editedContent);
    await refresh();
  }

  async function handleReject(d: Draft) {
    const reason = prompt('Why reject?', '') ?? '';
    if (!reason) return;
    await api.reject(slug, d.id, reason);
    await refresh();
  }

  if (loading) return <main className="p-6">Loading…</main>;

  return (
    <main className="max-w-3xl mx-auto p-6 space-y-4">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{slug} — Pending drafts ({drafts.length})</h1>
        <Button variant="outline" onClick={refresh}>Refresh</Button>
      </header>

      {drafts.map(d => (
        <Card key={d.id} className="p-4 space-y-3">
          <div className="text-sm text-slate-500">
            {d.channel.toUpperCase()} · {d.topic}
            {d.hypothesis_tag && ` · ${d.hypothesis_tag}`}
          </div>
          <Textarea
            defaultValue={d.content.body}
            rows={4}
            onChange={e => setEdited(p => ({ ...p, [d.id]: e.target.value }))}
          />
          <div className="text-xs text-slate-400">
            {(edited[d.id] ?? d.content.body).length} chars
          </div>
          <div className="flex gap-2">
            <Button onClick={() => handleApprove(d)}>Approve & Publish</Button>
            <Button variant="destructive" onClick={() => handleReject(d)}>Reject</Button>
          </div>
        </Card>
      ))}

      {drafts.length === 0 && <p className="text-slate-500">No pending drafts.</p>}
    </main>
  );
}
