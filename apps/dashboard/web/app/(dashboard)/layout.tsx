'use client';
import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Sidebar from './sidebar';
import { api } from '@/lib/api';

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();

  useEffect(() => {
    api.me().catch(() => router.replace('/login'));
  }, [router]);

  return (
    <div className="flex h-screen bg-[#0a0a0a] text-white overflow-hidden">
      <Sidebar />
      <main className="flex-1 overflow-auto">
        {children}
      </main>
    </div>
  );
}
