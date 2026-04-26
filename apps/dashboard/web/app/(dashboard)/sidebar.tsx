'use client';
import Link from 'next/link';
import { useParams, usePathname, useRouter } from 'next/navigation';

const QueueIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <rect x="1" y="1" width="11" height="2.5" rx="1" stroke="currentColor" strokeWidth="1.1"/>
    <rect x="1" y="5.25" width="7" height="2.5" rx="1" stroke="currentColor" strokeWidth="1.1"/>
    <rect x="1" y="9.5" width="9" height="2.5" rx="1" stroke="currentColor" strokeWidth="1.1"/>
  </svg>
);

const MemoryIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <rect x="2" y="1" width="9" height="11" rx="1" stroke="currentColor" strokeWidth="1.1"/>
    <path d="M4 5h5M4 7.5h3" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round"/>
  </svg>
);

const AnalyticsIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <path d="M1.5 11.5V8M4.5 11.5V5.5M7.5 11.5V3M10.5 11.5V1" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round"/>
  </svg>
);

const RunsIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <circle cx="6.5" cy="6.5" r="5" stroke="currentColor" strokeWidth="1.1"/>
    <path d="M6.5 3.5v3l2 1.5" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round"/>
  </svg>
);

const BackIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <path d="M8 2.5L3 6.5L8 10.5" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
);

const ChevronIcon = () => (
  <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
    <path d="M2 3.5L5 6.5L8 3.5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
);

interface NavItemProps {
  href: string;
  icon: React.ReactNode;
  label: string;
  badge?: number;
  active: boolean;
}

function NavItem({ href, icon, label, badge, active }: NavItemProps) {
  return (
    <Link
      href={href}
      className={`flex items-center gap-2 rounded-md px-2.5 py-1.5 text-[11px] transition-colors ${
        active
          ? 'bg-[#1a1a1a] border border-[#252525] text-white font-medium'
          : 'text-[#666] hover:text-[#aaa]'
      }`}
    >
      <span className={active ? 'text-white' : 'text-[#555]'}>{icon}</span>
      <span>{label}</span>
      {badge !== undefined && badge > 0 && (
        <span className="ml-auto bg-blue-500 text-white text-[9px] rounded-full px-1.5 py-0.5">
          {badge}
        </span>
      )}
    </Link>
  );
}

export default function Sidebar() {
  const pathname = usePathname();
  const params = useParams<{ slug?: string }>();
  const router = useRouter();
  const slug = params.slug;

  function isActive(segment: string) {
    return pathname.endsWith(`/${segment}`) || pathname.includes(`/${segment}/`);
  }

  return (
    <aside className="w-[200px] bg-[#0d0d0d] border-r border-[#1a1a1a] flex flex-col flex-shrink-0 h-screen">
      {/* Brand */}
      <div className="px-4 py-[18px] border-b border-[#1a1a1a]">
        <span className="text-[13px] font-semibold text-white tracking-tight">Solo-Business</span>
      </div>

      {/* Project switcher */}
      <div className="p-2.5 pb-2">
        <p className="text-[9px] text-[#444] uppercase tracking-widest mb-1.5 px-1.5">Project</p>
        {slug ? (
          <button
            onClick={() => router.push('/projects')}
            className="flex items-center gap-2 w-full bg-[#1a1a1a] border border-[#222] rounded-md px-2.5 py-1.5 cursor-pointer hover:border-[#333]"
          >
            <span className="w-[18px] h-[18px] bg-blue-500 rounded flex items-center justify-center text-[8px] font-bold text-white flex-shrink-0">
              {slug[0].toUpperCase()}
            </span>
            <span className="text-[11px] text-[#e5e5e5] truncate flex-1 text-left">{slug}</span>
            <ChevronIcon />
          </button>
        ) : (
          <Link href="/projects" className="flex items-center gap-2 bg-[#1a1a1a] border border-[#222] rounded-md px-2.5 py-1.5">
            <span className="text-[11px] text-[#666]">Select project</span>
          </Link>
        )}
      </div>

      {/* Nav */}
      {slug && (
        <nav className="px-2.5 py-1 flex-1">
          <p className="text-[9px] text-[#444] uppercase tracking-widest mb-1.5 px-1.5 mt-2">Navigate</p>
          <div className="space-y-0.5">
            <NavItem href={`/projects/${slug}/queue`} icon={<QueueIcon />} label="Queue" active={isActive('queue')} />
            <NavItem href={`/projects/${slug}/memory`} icon={<MemoryIcon />} label="Memory" active={isActive('memory')} />
            <NavItem href={`/projects/${slug}/analytics`} icon={<AnalyticsIcon />} label="Analytics" active={isActive('analytics')} />
            <NavItem href={`/projects/${slug}/runs`} icon={<RunsIcon />} label="Runs" active={isActive('runs')} />
          </div>
        </nav>
      )}

      {/* Back to projects */}
      <div className="p-2.5 border-t border-[#1a1a1a]">
        <Link href="/projects" className="flex items-center gap-2 px-2.5 py-1.5 rounded-md text-[#555] hover:text-[#888] text-[11px]">
          <BackIcon />
          All projects
        </Link>
      </div>
    </aside>
  );
}
