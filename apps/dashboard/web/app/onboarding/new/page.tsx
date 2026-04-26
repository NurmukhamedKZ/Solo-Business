'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';

const CHANNELS = ['x', 'linkedin', 'email'] as const;

const inputCls = 'w-full bg-[#111] border border-[#2a2a2a] rounded-md px-2.5 py-2 text-[12px] text-[#ccc] outline-none focus:border-blue-500/50 placeholder:text-[#444]';

function ProgressBar({ step }: { step: number }) {
  const steps = ['Basics', 'Import', 'Interview', 'Confirm'];
  return (
    <div className="flex items-center gap-2 mb-8">
      {steps.map((label, i) => (
        <div key={label} className="flex items-center gap-2">
          <div className={`w-[22px] h-[22px] rounded-full flex items-center justify-center text-[10px] font-semibold
            ${i === step ? 'bg-blue-500 text-white' : i < step ? 'bg-green-600 text-white' : 'bg-[#1a1a1a] border border-[#2a2a2a] text-[#444]'}`}>
            {i < step ? '✓' : i + 1}
          </div>
          <span className={`text-[11px] ${i === step ? 'text-white' : 'text-[#444]'}`}>{label}</span>
          {i < steps.length - 1 && <div className="h-px bg-[#1f1f1f] w-8" />}
        </div>
      ))}
    </div>
  );
}

function Field({ label, required, optional, children, cls = '' }: {
  label: string; required?: boolean; optional?: boolean; children: React.ReactNode; cls?: string;
}) {
  return (
    <div className={cls}>
      <div className="flex items-center gap-1.5 mb-1.5">
        <span className="text-[10px] text-[#666]">{label}</span>
        {required && <span className="text-red-400 text-[10px]">*</span>}
        {optional && <span className="text-[9px] text-[#444] bg-[#1a1a1a] border border-[#2a2a2a] rounded px-1.5 py-0.5">optional</span>}
      </div>
      {children}
    </div>
  );
}

export default function OnboardingNewPage() {
  const router = useRouter();
  const [slug, setSlug] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [oneLiner, setOneLiner] = useState('');
  const [targetUrl, setTargetUrl] = useState('');
  const [channels, setChannels] = useState<string[]>(['x']);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  function toggleChannel(ch: string) {
    setChannels(prev =>
      prev.includes(ch) ? prev.filter(c => c !== ch) : [...prev, ch]
    );
  }

  async function handleNext() {
    if (!slug || !displayName || !oneLiner || channels.length === 0) {
      setError('Please fill in all required fields.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      await api.createProject({ slug, display_name: displayName, one_liner: oneLiner, target_url: targetUrl || undefined, channels_active: channels });
      router.push(`/onboarding/${slug}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to create project.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-white flex items-start justify-center pt-16 px-4">
      <div className="w-full max-w-xl">
        <ProgressBar step={0} />
        <h2 className="text-[16px] font-semibold mb-1">New project</h2>
        <p className="text-[12px] text-[#555] mb-6">Basic info about the project</p>

        <div className="grid grid-cols-2 gap-3 mb-3">
          <Field label="Slug" required>
            <input
              value={slug}
              onChange={e => setSlug(e.target.value.toLowerCase().replace(/\s+/g, '-'))}
              placeholder="my-startup"
              className={`${inputCls} font-mono`}
            />
          </Field>
          <Field label="Display name" required>
            <input
              value={displayName}
              onChange={e => setDisplayName(e.target.value)}
              placeholder="My Startup"
              className={inputCls}
            />
          </Field>
        </div>

        <Field label="One-liner" required cls="mb-3">
          <input
            value={oneLiner}
            onChange={e => setOneLiner(e.target.value)}
            placeholder="AI-powered scheduling for small teams"
            className={inputCls}
          />
        </Field>

        <Field label="Target URL" optional cls="mb-3">
          <input
            value={targetUrl}
            onChange={e => setTargetUrl(e.target.value)}
            placeholder="https://myproject.com"
            className={`${inputCls} font-mono`}
          />
          <p className="text-[10px] text-[#333] mt-1">Used for UTM link generation. Can be added later.</p>
        </Field>

        <div className="mb-6">
          <p className="text-[10px] text-[#666] mb-2">Active channels <span className="text-red-400">*</span></p>
          <div className="flex gap-2">
            {CHANNELS.map(ch => (
              <button
                key={ch}
                type="button"
                onClick={() => toggleChannel(ch)}
                className={`rounded-md px-3 py-1.5 text-[11px] border transition-colors
                  ${channels.includes(ch)
                    ? 'bg-blue-950 border-blue-700 text-blue-300'
                    : 'bg-[#1a1a1a] border-[#2a2a2a] text-[#555] hover:text-[#888]'}`}
              >
                {ch === 'x' ? 'X (Twitter)' : ch === 'linkedin' ? 'LinkedIn' : 'Email'}
              </button>
            ))}
          </div>
        </div>

        {error && <p className="text-red-400 text-[11px] mb-4">{error}</p>}

        <div className="flex justify-end">
          <button
            onClick={handleNext}
            disabled={loading}
            className="bg-blue-500 text-white rounded-md px-5 py-2 text-[12px] font-medium hover:bg-blue-600 disabled:opacity-50"
          >
            {loading ? 'Creating…' : 'Next →'}
          </button>
        </div>
      </div>
    </div>
  );
}
