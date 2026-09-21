import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = { title: 'AegisFlux — Verified market data and paper controls', description: 'Read-only public market data and auditable paper-trading controls.' };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
