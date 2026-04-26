'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

import { api } from '@/lib/api';

export default function LoginPage() {
  const [token, setToken] = useState('');
  const router = useRouter();

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    api.setToken(token);
    router.push('/projects/kbtu-bot/queue');
  }

  return (
    <main className="max-w-md mx-auto mt-20 p-6 space-y-4">
      <h1 className="text-2xl font-semibold">Solo-Business CEO Login</h1>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <Label htmlFor="token">Dashboard token</Label>
          <Input id="token" type="password" value={token}
                 onChange={e => setToken(e.target.value)} />
        </div>
        <Button type="submit">Continue</Button>
      </form>
    </main>
  );
}
