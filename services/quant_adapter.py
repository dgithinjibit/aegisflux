"""WorldQuant-style factor adapter with deterministic demo data and a live HTTP hook."""
from __future__ import annotations
import json, os, random, sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Iterable

@dataclass(frozen=True)
class QuantSignal:
    symbol: str
    factor: str
    score: float
    direction: str
    rationale: str
    generated_at: str

def demo_signals(symbols: Iterable[str]) -> list[QuantSignal]:
    now = datetime.now(timezone.utc).isoformat()
    fixtures = {"BTC-USD": ("momentum", .87, "bullish", "Momentum is accelerating above the 20-day average."), "ETH-USD": ("mean_reversion", .76, "bullish", "Price compression suggests a mean-reversion setup."), "SOL-USD": ("volatility", .69, "bearish", "Volatility is elevated relative to the selected risk tolerance.")}
    return [QuantSignal(symbol=s, factor=fixtures.get(s, ("composite", .55, "neutral", "Insufficient history for a high-conviction factor reading."))[0], score=fixtures.get(s, ("composite", .55, "neutral", "Insufficient history for a high-conviction factor reading."))[1], direction=fixtures.get(s, ("composite", .55, "neutral", "Insufficient history for a high-conviction factor reading."))[2], rationale=fixtures.get(s, ("composite", .55, "neutral", "Insufficient history for a high-conviction factor reading."))[3], generated_at=now) for s in symbols]

def fetch_signals(symbols: list[str]) -> list[QuantSignal]:
    # Live WorldQuant credentials can be wired here without changing the gateway contract.
    if os.getenv("WORLDQUANT_MODE", "mock").lower() == "mock": return demo_signals(symbols)
    raise RuntimeError("WORLDQUANT_MODE=live requires a configured licensed factor-feed client")

def main() -> None:
    symbols = sys.argv[1:] or ["BTC-USD", "ETH-USD", "SOL-USD"]
    print(json.dumps([asdict(signal) for signal in fetch_signals(symbols)], indent=2))

if __name__ == "__main__": main()
