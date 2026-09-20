import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = { title: 'OmegaClaw — Autonomous quant decision intelligence', description: 'Bounded autonomous trading decisions with explainable risk controls.' };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
