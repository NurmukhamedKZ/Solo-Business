'use client';
import { useEffect, useRef, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api } from '@/lib/api';

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const h = Math.floor(diff / 3600000);
  if (h < 1) return 'just now';
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

export default function MemoryPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [content, setContent] = useState('');
  const [savedContent, setSavedContent] = useState('');
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const isDirty = content !== savedContent;

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.getMemory(slug).then(r => {
      setContent(r.content);
      setSavedContent(r.content);
      setUpdatedAt(r.updated_at);
    }).finally(() => setLoading(false));
  }, [slug, router]);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === 's') {
        e.preventDefault();
        if (isDirty) save();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isDirty, content]);

  async function save() {
    setSaving(true);
    try {
      await api.saveMemory(slug, content);
      setSavedContent(content);
      setUpdatedAt(new Date().toISOString());
    } finally {
      setSaving(false);
    }
  }

  function discard() {
    setContent(savedContent);
  }

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;

  return (
    <div className="p-8 flex flex-col h-full">
      <div className="flex items-center justify-between mb-5">
        <div>
          <h1 className="text-[18px] font-semibold text-white">Memory</h1>
          <p className="text-[12px] text-[#555] mt-1">
            marketer.md{updatedAt ? ` — last edited ${timeAgo(updatedAt)}` : ''}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={discard}
            disabled={!isDirty}
            className="bg-[#1a1a1a] border border-[#2a2a2a] text-[#888] rounded-md px-3.5 py-1.5 text-[12px] disabled:opacity-30"
          >
            Discard
          </button>
          <button
            onClick={save}
            disabled={!isDirty || saving}
            className="bg-blue-500 text-white rounded-md px-3.5 py-1.5 text-[12px] font-medium hover:bg-blue-600 disabled:opacity-40"
          >
            {saving ? 'Saving…' : 'Save'}
          </button>
        </div>
      </div>

      <div className="bg-[#0d0d0d] border border-[#1a1a1a] rounded-lg overflow-hidden flex-1 flex flex-col">
        <div className="px-3 py-1.5 border-b border-[#1a1a1a]">
          <span className="text-[9px] text-[#444] font-mono">marketer.md</span>
        </div>
        <textarea
          ref={textareaRef}
          className="flex-1 bg-transparent border-none outline-none p-4 text-[11px] text-[#ccc] leading-[1.7] resize-none font-mono w-full"
          value={content}
          onChange={e => setContent(e.target.value)}
          spellCheck={false}
        />
      </div>

      <div className="flex justify-between mt-2">
        <span className="text-[10px] text-[#444]">{isDirty ? 'Unsaved changes' : 'Saved'}</span>
        <span className="text-[10px] text-[#333]">⌘S to save</span>
      </div>
    </div>
  );
}
