; OmegaClaw MeTTa policy source: metta-risk-v1
; This policy is inside the pre-trade risk boundary. It receives typed facts only.
; It cannot access network, secrets, venue APIs, or restart permissions.
; Missing or malformed facts must be rejected by the host before evaluation.

(= (environment-allowed paper) true)
(= (environment-allowed research) false)
(= (environment-allowed testnet) false)
(= (environment-allowed live) false)

(= (kill-allowed armed) true)
(= (kill-allowed strategy-stop) false)
(= (kill-allowed venue-stop) false)
(= (kill-allowed global-stop) false)

(= (target-within-limit target limit)
   (if (<= (abs target) limit) true false))

(= (notional-within-limit target price limit)
   (if (<= (* (abs target) price) limit) true false))

(= (data-allowed fresh accepted) true)
(= (data-allowed stale accepted) false)
(= (data-allowed fresh quarantined) false)
(= (data-allowed fresh duplicate) false)

(= (risk-decision environment kill-state data-state target price target-limit notional-limit)
   (if (and (environment-allowed environment)
            (kill-allowed kill-state)
            (data-allowed fresh data-state)
            (target-within-limit target target-limit)
            (notional-within-limit target price notional-limit))
       approve
       block))

; The host must persist the input facts, policy hash, result, and reason codes.
; An unavailable runtime is not an approval. The reference Python evaluator in
; phase1/risk.py is used only for paper testing until a pinned runtime passes parity tests.
