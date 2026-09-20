import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = { title: 'WealthApp — Quant intelligence for every portfolio', description: 'AI-powered non-custodial investing with explainable risk.' };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
