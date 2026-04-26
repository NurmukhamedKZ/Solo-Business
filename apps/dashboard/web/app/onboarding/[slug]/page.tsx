'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api } from '@/lib/api';

const INTERVIEW_QUESTIONS = [
  { key: 'tone', q: 'What tone of voice should the content use? (e.g. casual & friendly, professional, bold)' },
  { key: 'icp_pains', q: 'What are the top 2–3 pain points your ideal customer experiences?' },
  { key: 'forbidden_topics', q: 'Are there any topics or formats that should never appear in the content?' },
  { key: 'cadence', q: 'How often should content be posted? (e.g. 3× / week on Mon/Wed/Fri)' },
  { key: 'email_list', q: 'How large is the email list and what segment should receive campaigns? (or "none" if email is inactive)' },
];

const btnPrimary = 'bg-blue-500 text-white rounded-md px-4 py-1.5 text-[12px] font-medium hover:bg-blue-600 disabled:opacity-50';
const btnGhost = 'bg-[#1a1a1a] border border-[#2a2a2a] text-[#888] rounded-md px-4 py-1.5 text-[12px] hover:border-[#444]';

function ProgressBar({ step }: { step: number }) {
  const steps = ['Basics', 'Import', 'Interview', 'Confirm'];
  return (
    <div className="flex items-center gap-2 mb-8">
      {steps.map((label, i) => (
        <div key={label} className="flex items-center gap-2">
          <div className={`w-[22px] h-[22px] rounded-full flex items-center justify-center text-[10px] font-semibold
            ${i < step ? 'bg-green-600 text-white' : i === step ? 'bg-blue-500 text-white' : 'bg-[#1a1a1a] border border-[#2a2a2a] text-[#444]'}`}>
            {i < step ? '✓' : i + 1}
          </div>
          <span className={`text-[11px] ${i === step ? 'text-white' : 'text-[#444]'}`}>{label}</span>
          {i < steps.length - 1 && <div className="h-px bg-[#1f1f1f] w-8" />}
        </div>
      ))}
    </div>
  );
}

export default function OnboardingSlugPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [step, setStep] = useState(1); // 1=import, 2=interview, 3=confirm
  const [importUrls, setImportUrls] = useState('');
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [currentQ, setCurrentQ] = useState(0);
  const [inputVal, setInputVal] = useState('');
  const [chat, setChat] = useState<{ role: 'agent' | 'user'; text: string }[]>([
    { role: 'agent', text: INTERVIEW_QUESTIONS[0].q },
  ]);
  const [memoryContent, setMemoryContent] = useState('');
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    if (step === 3) {
      api.getMemory(slug).then(r => setMemoryContent(r.content)).catch(() => {});
    }
  }, [step, slug]);

  function handleSendAnswer() {
    if (!inputVal.trim()) return;
    const key = INTERVIEW_QUESTIONS[currentQ].key;
    const newAnswers = { ...answers, [key]: inputVal.trim() };
    setAnswers(newAnswers);
    setChat(prev => [...prev, { role: 'user', text: inputVal.trim() }]);
    setInputVal('');

    const nextQ = currentQ + 1;
    if (nextQ < INTERVIEW_QUESTIONS.length) {
      setCurrentQ(nextQ);
      setTimeout(() => {
        setChat(prev => [...prev, { role: 'agent', text: INTERVIEW_QUESTIONS[nextQ].q }]);
      }, 400);
    } else {
      setTimeout(() => {
        setChat(prev => [...prev, { role: 'agent', text: "All done! Click 'Next' to review and confirm." }]);
      }, 400);
    }
  }

  async function handleConfirm() {
    setConfirming(true);
    try {
      await api.confirmOnboarding(slug, memoryContent, answers);
      router.push(`/projects/${slug}/queue`);
    } finally {
      setConfirming(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-white flex items-start justify-center pt-16 px-4">
      <div className="w-full max-w-xl">
        <ProgressBar step={step} />

        {/* Step 2: Import */}
        {step === 1 && (
          <>
            <h2 className="text-[16px] font-semibold mb-1">Import context</h2>
            <p className="text-[12px] text-[#555] mb-6">URLs and files to bootstrap the marketer memory — optional</p>
            <div className="mb-3">
              <p className="text-[10px] text-[#666] mb-1.5">URLs (one per line)</p>
              <textarea
                value={importUrls}
                onChange={e => setImportUrls(e.target.value)}
                rows={3}
                placeholder={"https://myproject.com\nhttps://twitter.com/myproject"}
                className="w-full bg-[#111] border border-[#2a2a2a] rounded-md p-2.5 text-[11px] text-[#ccc] font-mono outline-none resize-none focus:border-blue-500/50 placeholder:text-[#444]"
              />
            </div>
            <div className="bg-[#0d0d0d] border border-dashed border-[#2a2a2a] rounded-lg p-6 text-center mb-6">
              <p className="text-[12px] text-[#555]">Drop .md, .pdf, .txt files here</p>
              <p className="text-[10px] text-[#333] mt-1">or click to browse</p>
            </div>
            <div className="flex justify-between">
              <button onClick={() => router.push('/onboarding/new')} className={btnGhost}>← Back</button>
              <div className="flex gap-2">
                <button onClick={() => setStep(2)} className={btnGhost}>Skip</button>
                <button onClick={() => setStep(2)} className={btnPrimary}>Import & Next →</button>
              </div>
            </div>
          </>
        )}

        {/* Step 3: Interview */}
        {step === 2 && (
          <>
            <h2 className="text-[16px] font-semibold mb-1">Quick interview</h2>
            <p className="text-[12px] text-[#555] mb-4">Answer a few questions to fill in the marketer memory.</p>
            <div className="flex flex-col gap-3 mb-4 max-h-72 overflow-y-auto">
              {chat.map((msg, i) => (
                <div key={i} className={`flex gap-2.5 ${msg.role === 'user' ? 'justify-end' : ''}`}>
                  {msg.role === 'agent' && (
                    <div className="w-6 h-6 bg-[#1a1a1a] border border-[#2a2a2a] rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                      <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
                        <circle cx="5" cy="5" r="4" stroke="#555" strokeWidth="0.8"/>
                        <path d="M3.5 4C3.5 3.17 4.17 2.5 5 2.5S6.5 3.17 6.5 4c0 .8-.8 1.2-1.5 1.2M5 7v.5" stroke="#555" strokeWidth="0.8" strokeLinecap="round"/>
                      </svg>
                    </div>
                  )}
                  <div className={`max-w-[80%] rounded-lg px-3 py-2 text-[12px] leading-relaxed
                    ${msg.role === 'agent'
                      ? 'bg-[#111] border border-[#1f1f1f] text-[#ccc] rounded-tl-sm'
                      : 'bg-blue-950 border border-blue-800 text-blue-200 rounded-tr-sm'}`}>
                    {msg.text}
                  </div>
                </div>
              ))}
            </div>
            {currentQ < INTERVIEW_QUESTIONS.length && (
              <div className="flex gap-2 mb-2">
                <input
                  autoFocus
                  value={inputVal}
                  onChange={e => setInputVal(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && handleSendAnswer()}
                  placeholder="Type your answer…"
                  className="flex-1 bg-[#111] border border-[#2a2a2a] rounded-md px-3 py-2 text-[12px] text-[#ccc] outline-none focus:border-blue-500/50 placeholder:text-[#444]"
                />
                <button onClick={handleSendAnswer} className={btnPrimary}>Send</button>
              </div>
            )}
            <p className="text-[10px] text-[#444] mb-4">
              Question {Math.min(currentQ + 1, INTERVIEW_QUESTIONS.length)} of {INTERVIEW_QUESTIONS.length}
            </p>
            <div className="flex justify-between">
              <button onClick={() => setStep(1)} className={btnGhost}>← Back</button>
              <button onClick={() => setStep(3)} className={btnPrimary}>Next →</button>
            </div>
          </>
        )}

        {/* Step 4: Confirm */}
        {step === 3 && (
          <>
            <h2 className="text-[16px] font-semibold mb-1">Review memory</h2>
            <p className="text-[12px] text-[#555] mb-4">Edit anything before activating the project.</p>
            <div className="bg-[#0d0d0d] border border-[#1a1a1a] rounded-lg overflow-hidden mb-4">
              <div className="px-3 py-1.5 border-b border-[#1a1a1a]">
                <span className="text-[9px] text-[#444] font-mono">marketer.md</span>
              </div>
              <textarea
                value={memoryContent}
                onChange={e => setMemoryContent(e.target.value)}
                rows={10}
                className="w-full bg-transparent border-none outline-none p-4 text-[11px] text-[#ccc] leading-[1.7] resize-none font-mono"
              />
            </div>
            <div className="flex justify-between">
              <button onClick={() => setStep(2)} className={btnGhost}>← Back</button>
              <button
                onClick={handleConfirm}
                disabled={confirming}
                className="bg-green-500 text-black rounded-md px-5 py-2 text-[12px] font-semibold hover:bg-green-400 disabled:opacity-50"
              >
                {confirming ? 'Activating…' : 'Confirm & Activate'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
