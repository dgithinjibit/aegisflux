; WealthApp risk reasoner — a small, explainable rule set for Hyperon MeTTa.
; Inputs are normalized by the Rust gateway before evaluation.

(= (risk-band conservative) (0.0 0.39))
(= (risk-band balanced) (0.40 0.69))
(= (risk-band growth) (0.70 1.0))

(= (volatility-ok volatility tolerance)
   (if (<= volatility tolerance) true false))
(= (liquidity-ok depth minimum)
   (if (>= depth minimum) true false))

(= (trade-decision volatility tolerance depth minimum)
   (if (and (volatility-ok volatility tolerance) (liquidity-ok depth minimum)) approve reject))

(= (explanation approve symbol volatility tolerance depth)
   (collapse (cat "Approve " symbol ": volatility " (to-number volatility) " is within tolerance " (to-number tolerance) ", and stablecoin liquidity depth " (to-number depth) " clears the minimum.")))
(= (explanation reject symbol volatility tolerance depth)
   (collapse (cat "Do not execute " symbol ": the risk graph found volatility or liquidity outside the configured guardrails.")))

; Example query:
; !(let (($decision (trade-decision 0.31 0.55 125000 50000)))
;   (explanation $decision "BTC-USD" 0.31 0.55 125000))
