'use client';

import { useEffect, useMemo, useState } from 'react';
import { Activity, AlertTriangle, ChevronDown, CircleHelp, Layers3, Menu, Search, ShieldCheck, WalletCards, X } from 'lucide-react';
import { getMarketPrices, MarketPrice } from '../lib/api';

const nav = ['Overview', 'Markets', 'Signals', 'Portfolio'];

function formatPrice(value: number) {
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 4 }).format(value);
}

function ageLabel(value: string) {
  const age = Math.max(0, Math.round((Date.now() - new Date(value).getTime()) / 1000));
  return Number.isFinite(age) ? `${age}s ago` : 'unknown age';
}

export default function Home() {
  const [active, setActive] = useState('Overview');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [prices, setPrices] = useState<MarketPrice[]>([]);
  const [source, setSource] = useState('');
  const [network, setNetwork] = useState('');
  const [error, setError] = useState('');
  const [selectedSymbol, setSelectedSymbol] = useState('BTC-USD');
  const selected = useMemo(() => prices.find((item) => item.symbol === selectedSymbol) ?? prices[0], [prices, selectedSymbol]);

  useEffect(() => {
    const controller = new AbortController();
    getMarketPrices(controller.signal)
      .then((data) => { setPrices(data.prices); setSource(data.source); setNetwork(data.network); setError(''); })
      .catch((reason: Error) => { if (reason.name !== 'AbortError') setError(reason.message); });
    return () => controller.abort();
  }, []);

  return <main className="shell">
    <aside className={mobileOpen ? 'sidebar open' : 'sidebar'}>
      <div className="brand"><div className="brand-mark"><Activity size={18}/></div><span>Aegis<span className="accent">Flux</span></span><button className="mobile-close" onClick={() => setMobileOpen(false)}><X size={18}/></button></div>
      <div className="workspace"><span className="eyebrow">PAPER WORKSPACE</span><div className="workspace-row"><div className="avatar">P</div><div><strong>Unconnected account</strong><span>Read-only mode</span></div><ChevronDown size={15}/></div></div>
      <nav>{nav.map((item) => <button key={item} className={active === item ? 'nav-item active' : 'nav-item'} onClick={() => { setActive(item); setMobileOpen(false); }}><span>{item === 'Overview' ? <Layers3 size={17}/> : <Activity size={17}/>}</span><span>{item}</span></button>)}</nav>
      <div className="sidebar-bottom"><div className="secure-card"><ShieldCheck size={19}/><div><strong>Paper-first controls</strong><span>Execution is disabled</span></div></div><button className="help"><CircleHelp size={17}/> Documentation</button></div>
    </aside>
    <section className="content">
      <header className="topbar"><button className="menu-button" onClick={() => setMobileOpen(true)}><Menu size={20}/></button><div className="crumb"><span>Workspace</span><span>/</span><strong>{active}</strong></div><div className="top-actions"><div className="network"><i className={error ? 'offline' : ''}></i><span>True Markets</span><strong>{error ? 'Unavailable' : 'Public data'}</strong></div><button className="icon-button" aria-label="Search unavailable"><Search size={18}/></button><div className="top-avatar">P</div></div></header>
      <div className="page-head"><div><p className="eyebrow">READ-ONLY MARKET WORKSPACE</p><h1>Know what is real<span className="accent">.</span></h1><p className="subhead">AegisFlux shows verified market data and clearly labels everything it cannot yet prove.</p></div><button className="fund-button" disabled><WalletCards size={17}/> Account unavailable</button></div>
      <div className="stats-grid"><div className="stat-card featured"><span className="stat-label">ACCOUNT BALANCE</span><div className="metric">Unavailable</div><div className="stat-change"><AlertTriangle size={15}/> No authenticated account connection</div></div><div className="stat-card"><span className="stat-label">PAPER POSITION</span><div className="metric">No position</div><div className="metric-foot">No paper execution loaded</div></div><div className="stat-card"><span className="stat-label">DATA STATUS</span><div className="metric">{error ? 'Unavailable' : 'Connected'}</div><div className="stat-change"><span className={error ? 'dot red' : 'dot green'}></span>{error || source || 'Waiting for gateway'}</div></div></div>
      {error && <div className="panel state-panel"><AlertTriangle size={20}/><div><strong>Market data is unavailable</strong><p>{error}. No balances, signals, chart, or order state is fabricated.</p></div></div>}
      <div className="dashboard-grid"><section className="panel chart-panel"><div className="panel-head"><div><p className="eyebrow">VERIFIED MARKET SNAPSHOT</p><div className="instrument"><span className="coin btc">₿</span><h2>{selected?.symbol ?? 'No market selected'}</h2><span className="instrument-name">{selected ? 'Public price' : 'Waiting for data'}</span><span className="live-pill">{selected ? 'LIVE' : 'OFFLINE'}</span></div></div><div className="chart-price"><strong>{selected ? `$${formatPrice(selected.price)}` : '—'}</strong><span className={selected && selected.change_24h >= 0 ? 'positive-text' : 'negative-text'}>{selected ? `${selected.change_24h >= 0 ? '+' : ''}${selected.change_24h.toFixed(2)}%` : '—'}</span></div></div><div className="chart-controls"><div className="market-selector">{prices.map((asset) => <button key={asset.symbol} onClick={() => setSelectedSymbol(asset.symbol)} className={selected?.symbol === asset.symbol ? 'active' : ''}>{asset.symbol.split('-')[0]}</button>)}</div></div><div className="empty-chart"><Activity size={26}/><strong>Historical chart not connected</strong><span>Only the current public snapshot is shown until timestamped chart data is wired.</span></div>{selected && <div className="chart-source">Source: {source} · {network} · received {ageLabel(selected.as_of)}</div>}</section><section className="panel order-panel"><div className="panel-head compact"><div><p className="eyebrow">EXECUTION</p><h2>Not available</h2></div><span className="order-status"><i></i> Disabled</span></div><div className="blocked-card"><ShieldCheck size={24}/><strong>Authenticated trading is disabled</strong><p>The gateway rejects venue execution until the paper lifecycle, reconciliation, audit, and kill-plane gates are complete.</p><button disabled>Execution disabled</button></div></section></div>
      <section className="lower-grid"><div className="panel signals-panel"><div className="panel-head compact"><div><p className="eyebrow">QUANT RESEARCH</p><h2>No validated signals</h2></div></div><div className="blocked-card compact"><AlertTriangle size={20}/><p>The current quant baseline is a paper research module. It has not produced a validated live signal feed, confidence score, or forecast calibration artifact.</p></div></div><div className="panel chat-panel"><div className="panel-head compact"><div><p className="eyebrow">AGENT STATUS</p><h2>AegisFlux is bounded</h2></div><span className="ai-status"><i></i> Paper only</span></div><div className="blocked-card compact"><ShieldCheck size={20}/><p>The coordinator can evaluate typed paper decisions and record evidence. It cannot access secrets, submit venue orders, override risk, or claim account state.</p></div></div></section>
      <footer><span>AEGISFLUX <b>•</b> VERIFIED MARKET DATA / PAPER CONTROLS</span><span><i className="live-dot"></i> No unsupported claims</span></footer>
    </section>
  </main>;
}
