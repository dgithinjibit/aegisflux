# Production Quantitative Trading Architectures
## Research audit for an autonomous crypto-markets agent

**Audit target.** The requested target is a production quantitative-trading architecture for an autonomous crypto-markets agent. No implementation repository or single design document was supplied. This report therefore audits architecture choices against primary academic papers, official regulatory guidance, and authoritative research pages. It separates evidence from engineering recommendations and does not treat an equity result as proof that a crypto strategy will work.

## Executive conclusion

The best sandbox-first design is a **small, deterministic, cost-aware, paper-trading system with hard separation between signal generation, portfolio/risk approval, execution, and the independent kill plane**. Start with one venue and one or two highly liquid instruments, a small set of transparent factor signals, a simple ensemble, and a lagged volatility/liquidity state used primarily for risk scaling. The system should produce orders only after a point-in-time data check, a walk-forward-trained signal, an explicit transaction-cost test, and a pre-trade risk decision. It should be able to cancel all working orders and disable new orders without depending on the strategy process.

The evidence supports several architectural principles.

1. **Factor signals should be modular and low-dimensional at first.** In cryptocurrency cross-sections, Liu, Tsyvinski, and Wu identify market, size, and momentum as the three factors that capture cross-sectional expected returns in their sample, while their broader test groups characteristics into size, momentum, volume, and volatility families.[1] In a broader asset-pricing setting, Gu, Kelly, and Xiu find that machine-learning methods agree on dominant signals including momentum, liquidity, and volatility; their strongest methods exploit nonlinear interactions.[2] These findings justify a modular factor library, not a claim that any factor is currently profitable in a new venue.
2. **Validation must follow the deployment clock.** Time-series dependence and non-stationarity make ordinary cross-validation non-trivial.[3] Use rolling or expanding walk-forward evaluation with all transformations fit only on the training slice. Preserve an untouched chronological test period and report results after realistic execution costs. The probability of backtest overfitting and selection bias is a first-class risk, not a reporting footnote.[4] [5]
3. **Costs and execution belong in the architecture, not in an end-of-project haircut.** Almgren and Chriss formulate execution as a trade-off between volatility risk and permanent and temporary market impact.[6] Crypto microstructure is venue- and time-dependent: one high-frequency study of three US exchanges found quoted spreads of 0.54–7.80 basis points, effective spreads of 5.60–22.51 basis points, and substantial intraday variation.[7] Those historical estimates are not a live cost schedule. The agent must measure its own venue-specific spread, fees, slippage, fill behavior, and impact.
4. **Risk and execution must be independent of the alpha process.** Official market-access guidance requires pre-set credit/capital and erroneous-order controls, authorized access, post-trade reporting, and regular review.[8] FINRA guidance recommends independent testing, version archiving, pilot deployment, heightened real-time monitoring, controls on message volume, and mechanisms to disable an algorithm quickly.[9] These are directly transferable as engineering controls even when the agent trades crypto rather than securities covered by those rules.
5. **Kill functionality is a production requirement.** ESMA says an effective kill function should be able to immediately withdraw all or a subset of outstanding orders and that one firm decision should cause the immediate withdrawal, while not requiring every connection to be implemented in one unified software component.[10] CFTC material describes a kill switch that cancels working orders and prevents further orders until authorized people permit resumption.[11] The sandbox build should implement both an automatic emergency stop and a human-authorized restart path.

## 1. Reference architecture

A safe first architecture is a pipeline of narrow services with explicit contracts:

```text
Point-in-time data -> Data-quality gate -> Feature library -> Signal models
       |                    |                 |                |
       |                    |                 |        walk-forward version
       v                    v                 v                v
  raw/event log       reject/quarantine   factor forecasts -> ensemble forecast
                                                               |
                                                               v
                                                   target positions / desired trades
                                                               |
                                                               v
                                             independent portfolio and risk gate
                                                               |
                                           approved target delta + limits + reasons
                                                               |
                                                               v
                                                execution and cost-aware router
                                                               |
                                                               v
                                                venue adapter / order manager
                                                               |
                                                               v
                                                fills, positions, balances, ledger

Independent monitoring and kill plane: can cancel orders and block new orders
across every strategy and venue, even if the signal or execution process fails.
```

The **data layer** stores raw messages, normalized trades and quotes, exchange metadata, timestamps, and revisions. Every feature record should carry the source timestamp, availability timestamp, symbol, venue, and code/data version. A feature may be used only when its availability timestamp is at or before the simulated decision timestamp.

The **research layer** creates labels, factors, models, and walk-forward artifacts. It must be able to reproduce the exact feature snapshot and model version that generated a signal. Research code should not have credentials or order-submission permissions.

The **signal layer** emits forecasts or desired exposures, not exchange orders. It can be restarted or replaced without changing the risk rules. An ensemble should report each component forecast, weight, missing-data status, and disagreement measure.

The **portfolio/risk layer** converts desired exposure into an approved target. It enforces hard limits such as maximum notional, leverage, gross and net exposure, per-instrument and per-venue concentration, turnover, loss, and stale-data age. It should return a structured decision such as `approved`, `reduced`, or `blocked`, with a reason code.

The **execution layer** turns an approved target delta into orders. It owns order types, slicing, price collars, rate limits, retries, cancel/replace, fill reconciliation, and cost measurement. It must not be able to enlarge exposure beyond the approved target. The broker or venue adapter should be dumb relative to the risk gate: it transmits only approved orders and reports acknowledgements and fills.

The **monitoring and kill plane** is separate from the alpha process and preferably has independent credentials or a separate process boundary. It consumes order, fill, position, venue, and market-data telemetry. It can block new orders and cancel working orders even if the strategy process is unhealthy. Separation is an engineering interpretation of the control principles in SEC, FINRA, ESMA, and CFTC materials; those sources are not a crypto-specific system specification.[8] [9] [10] [11]

## 2. Factor families and candidate signal architectures

### 2.1 Evidence-supported families

The most defensible initial factor library is organized by economic or observable mechanism rather than by a large collection of arbitrary features.

| Family | What the literature establishes | Sandbox treatment |
|---|---|---|
| Market exposure and beta | The cryptocurrency factor study constructs a market return and finds a three-factor model consisting of market, size, and momentum in its 2014–2018 cross-section.[1] | Use as a benchmark and exposure control. Do not confuse market exposure with alpha. |
| Size / cross-sectional scale | Liu, Tsyvinski, and Wu test cryptocurrency counterparts of equity characteristics and include size among the broad families.[1] | Optional cross-sectional long/short sleeve only when the universe, listings, and tradability are point-in-time correct. |
| Momentum / trend | Momentum is one of the three factors in the cited crypto study and one of the dominant signal groups in Gu, Kelly, and Xiu.[1] [2] | First production candidate. Use a small number of horizons and include turnover and cost filters. |
| Volume / liquidity | The crypto study explicitly tests volume-related characteristics; Gu, Kelly, and Xiu identify liquidity-related predictors in equities.[1] [2] | Include volume, dollar volume, spread, depth, and turnover as both signal inputs and tradability gates. |
| Volatility / risk | Volatility is one of the crypto study's broad factor groups and a dominant predictor family in Gu, Kelly, and Xiu.[1] [2] | Use primarily for risk scaling and trade eligibility initially. A volatility-return signal needs stronger out-of-sample evidence. |

The crypto paper is useful but bounded. Its working-paper version analyzes coins above a $1 million market-cap threshold from the beginning of 2014 through the end of 2018, and it states that the working paper had not been peer-reviewed at that time.[1] It also notes that some momentum results differ by size and that long-short implementation is constrained because shorting is not readily available for many coins.[1] A sandbox agent should therefore test the actual venue universe and shortability rather than copy factor portfolio definitions.

### 2.2 Candidate signal designs

**Transparent factor score.** Standardize a small number of lagged signals using training-window statistics, combine them with fixed or pre-registered weights, and map the score to a target exposure. This is easiest to audit and hardest to accidentally overfit. It is the recommended baseline.

**Regularized linear model.** Predict a return, direction, or risk-adjusted return with ridge or elastic-net regularization. This provides a controlled way to estimate weights and can include correlated factors. It still requires walk-forward retraining and a strict feature/label timestamp boundary.

**Tree ensemble.** Gu, Kelly, and Xiu describe boosting and random forests as ensemble regularizers. Boosting combines many shallow trees with shrinkage; random forests average trees fitted on bootstrap samples to stabilize predictions.[2] Tree ensembles can represent nonlinear interactions, but their flexibility increases tuning and monitoring burden. They are a reasonable second-stage comparison, not the first autonomous production model.

**Regime-gated ensemble.** Maintain several deliberately different models, such as trend, mean-reversion, and market-neutral cross-sectional sleeves, and let a state estimator change their weights or only change the risk budget. This can be useful when market behavior changes, but it adds a second model-selection problem. In a sandbox, use the regime state to reduce exposure or pause rather than to switch aggressively among many alphas.

**Large deep model or reinforcement-learning policy.** The sources reviewed do not establish that a large or adaptive policy is appropriate for a small crypto sandbox. The backtesting literature emphasizes limited data, selection bias, and the danger of misapplying powerful methods.[4] [5] Exclude this class from the first build unless a separate study demonstrates a robust, reproducible, cost-aware advantage.

### 2.3 Ensemble policy

Ensembling should reduce dependence on one fragile specification, not hide model selection. The first build should use **two or three pre-registered components** with distinct inputs or horizons. Start with equal weights or weights determined only inside each training window. Cap the maximum contribution of any component. If forecasts disagree materially, reduce exposure rather than allow the meta-layer to extrapolate.

A more complex stacking layer is acceptable only after the component forecasts are generated strictly out of sample and the stacker is trained in a nested walk-forward process. The architecture must log component forecasts and final weights so that a profitable aggregate cannot conceal a failed component.

## 3. Walk-forward validation and leakage controls

### 3.1 Validation design

Use a **rolling-origin or expanding-window protocol** that matches the live process. At each decision time, train only on observations available before that time, tune on a later validation segment, and evaluate on the next untouched segment. Then advance the origin and repeat. Bergmeir, Hyndman, and Koo show why time-series cross-validation is not a routine application of ordinary independent-data K-fold: serial correlation and possible non-stationarity make the choice non-trivial, although they also show conditions under which K-fold can work for purely autoregressive models with uncorrelated errors.[3] The correct conclusion is not “K-fold is always invalid”; it is “the validation design must match the dependence structure and the deployment objective.”

A practical protocol for the sandbox is:

1. Define the decision clock, forecast horizon, label horizon, and allowable feature availability before looking at performance.
2. Keep one chronological final test period that is not used for feature selection, model choice, or threshold selection.
3. Within each training origin, fit scalers, ranks, winsorization bounds, imputation values, feature selection, and hyperparameters on training data only. Apply them forward without refitting on validation or test data.
4. Use a rolling or expanding training window as a declared model parameter. Compare the choices across origins rather than selecting a window after inspecting the final test.
5. Simulate order generation and fills at the first executable timestamp after the signal. Do not use a close, quote, or book state that was not available at that point.
6. Report performance per fold and in aggregate. Include returns net of costs, turnover, exposure, drawdown, tail loss, trade count, fill rate, and cost decomposition. Do not report only a Sharpe ratio.
7. Freeze a model and run it in shadow or paper trading before any capital is enabled. Treat shadow results as a new chronological observation, not as another opportunity to tune repeatedly without an audit trail.

### 3.2 Leakage controls

The most important leakage controls are structural.

**Point-in-time data.** Store both event time and ingestion/availability time. For exchange data, late packets, corrections, and reconnects must not silently rewrite historical inputs. For market-cap or universe membership, use the membership known at the historical decision time. Avoid survivorship by retaining delisted, halted, or unavailable instruments in the research record, then apply tradability constraints as they were known.

**Feature and label boundaries.** A feature at time `t` may use only data available by `t`. A label that uses returns through `t+h` must not share those future observations with training examples adjacent to a validation block. A safe implementation removes training observations whose label intervals overlap the test interval and adds an embargo after the test interval. The purge and embargo lengths should be explicit functions of the maximum label horizon and any data publication latency, not hand-picked after seeing results. This is an engineering control recommended for the dependency structure; it should be verified with synthetic leakage tests.

**No global preprocessing.** A global mean, volatility estimate, rank, PCA fit, or normalization bound is future information when it includes the test period. Version preprocessing artifacts with the model and fit them inside each walk-forward training slice.

**No outcome-dependent universe.** Do not select symbols because they survived, remained liquid, or had sufficient history over the whole sample. Build the universe at each historical date from information available then. If the first sandbox trades one or two fixed pairs, record that fixed scope and do not imply cross-sectional generality.

**No execution hindsight.** A backtest must not assume that an order filled because the bar traded through its price. It needs a declared queue, latency, partial-fill, fee, and cancel/replace approximation. If the approximation cannot be supported by data, use conservative assumptions and label the result as a sensitivity range.

**Research multiplicity.** Each extra feature, horizon, model, universe, cost assumption, and threshold is another selection opportunity. Bailey et al. propose estimating the probability of backtest overfitting with combinatorially symmetric cross-validation because ordinary holdout procedures can be unreliable for investment simulations.[4] Arnott, Harvey, and Markowitz likewise frame their work as a protocol for machine-learning and quantitative-finance backtests and warn that limited data and selection bias require caution.[5] Keep a research ledger containing every tested specification, its date, its data version, and whether it influenced the chosen model.

## 4. Regime detection

Hamilton's Markov-switching framework models autoregression parameters as the outcome of a discrete-state Markov process. The state is unobserved, and a nonlinear filter makes probabilistic inferences about the current state from observed behavior.[12] This is a principled foundation for regime detection, but it does not prove that a particular crypto market has stable, identifiable regimes.

Compare three candidates:

| Candidate | Strength | Failure mode | Sandbox decision |
|---|---|---|---|
| Lagged volatility/liquidity state machine | Transparent, low parameter count, easy to test and operate | Thresholds can be arbitrary; state transitions can be noisy | **Use first.** Use rolling realized volatility, spread/depth, volume, and data-health states. Add hysteresis and a minimum dwell time. |
| Markov-switching / HMM-style model | Probabilistic states and a formal transition model grounded in Hamilton's framework[12] | State labels can be unstable; fitting and selecting the number of states adds overfitting risk; smoothed probabilities leak future data in live use | Research second. Use filtered, not smoothed, probabilities for live decisions. |
| Change-point or stress detector | Can react to abrupt changes without assuming recurrent regimes | Sensitive to window and threshold choices; false positives can cause turnover or missed opportunities | Use as a risk overlay only after synthetic and walk-forward tests. |

For the first build, regime detection should **gate risk rather than select alpha**. For example, a high-volatility or wide-spread state can reduce the maximum position, widen the minimum expected-return-to-cost hurdle, slow execution, or block new trades. This is safer than allowing a fitted regime model to switch among many signals. If a Markov model is later adopted, use the real-time filtered state probability; do not use a full-sample smoothed state sequence in a backtest as though it were known at the time.

## 5. Transaction costs and execution

### 5.1 Cost model

A valid backtest must model the costs that the venue and instrument actually charge or impose. At minimum, separate:

- explicit maker/taker fees and rebates;
- half-spread paid at execution, using the contemporaneous book where available;
- latency and adverse-selection slippage;
- market impact as a function of order size relative to displayed and recent traded liquidity;
- partial fills, cancellation risk, and unfilled opportunity cost;
- funding, borrow, or financing costs for instruments that have them; and
- transfer, settlement, or network costs where the strategy actually incurs them.

Almgren and Chriss model execution by minimizing a combination of volatility risk and transaction costs from permanent and temporary market impact. Their efficient frontier makes explicit that faster liquidation can reduce exposure to price risk while increasing impact cost, whereas slower execution can do the reverse.[6] The sandbox should therefore expose an execution-risk parameter rather than hard-code a single “slippage percentage.”

AQR's study of equity anomalies illustrates why costs must be measured with realistic trading data and portfolio construction. It reports that value and momentum benefited most from cost optimization, while short-term reversal did not survive trading costs at reasonable size in that study.[13] This is not evidence that the same rankings hold in crypto. It is evidence for testing each candidate strategy net of its own costs and capacity.

Bitcoin microstructure studies also show why one universal crypto cost assumption is unsafe. Kim's 2017 study of Bitcoin quotes in 16 currencies reports lower transaction costs than retail foreign exchange and average bid-ask spreads 2% narrower than retail foreign exchange.[14] Dyhrberg, Foley, and Svec use high-frequency trade and quote data from three US exchanges and report materially different quoted and effective spreads, depth, and strong intraday patterns.[7] Both results are historical and market-specific. A production agent should estimate costs from the exact venue, pair, order type, time of day, and size it will trade.

### 5.2 Execution candidates

**Passive limit execution.** It can reduce explicit taker fees and capture spread, but it introduces queue position, non-fill, adverse selection, and inventory risk. Use only where the simulator can model or conservatively bound fill probability.

**Aggressive marketable execution.** It is simpler and gives high fill certainty, but it pays spread, fees, and impact. It is appropriate for small, urgent risk-reduction trades and emergency flattening, subject to price collars and size limits.

**Time-sliced execution.** Split a target order over a horizon using a cost/risk objective. This is the natural first implementation of the Almgren–Chriss trade-off, but it needs live measurement of fill rate and realized impact.

**Adaptive smart routing.** Route across venues or use venue-specific microstructure signals. This creates additional balances, operational, counterparty, fee, and reconciliation risk. Exclude from the first build unless there is a demonstrated sandbox need.

The first build should use **one venue, one execution policy, small notional, and a conservative cost model**. It should compare expected alpha to estimated round-trip cost before submitting: if forecast edge does not exceed a cost buffer plus a risk buffer, do not trade.

## 6. Risk and execution separation

Risk approval should be a distinct stage between target generation and order placement. The signal process proposes `target_position`; the risk service computes `approved_position` subject to hard constraints; the execution service can only trade the difference to the approved position. This prevents an alpha bug from directly creating an unlimited order stream.

The risk service should own:

- maximum gross and net exposure;
- per-symbol, per-venue, and per-side notional limits;
- leverage, margin, and liquidation-distance limits where relevant;
- maximum order size and maximum participation rate;
- maximum turnover and order/message rates;
- stale-data and exchange-health gates;
- loss, drawdown, and intraday stop thresholds;
- position, balance, and fill reconciliation; and
- whether a strategy is in paper, canary, or enabled mode.

The execution service should own:

- order construction and allowed order types;
- price collars and tick/lot-size rounding;
- pacing and rate limits;
- cancel/replace logic;
- fill and reject handling;
- idempotent client order IDs; and
- execution-quality measurement against arrival price, mid, and approved target.

SEC Rule 15c3-5 is a securities-market rule, not a crypto rule, but its control design is a useful reference: pre-set credit/capital thresholds, erroneous-order checks, authorized access, immediate post-trade reporting to surveillance, direct control over the controls, and regular documented review.[8] The architecture should implement these principles as internal controls without implying that the SEC rule governs an arbitrary crypto deployment.

## 7. Monitoring, governance, and kill switches

FINRA's algorithmic-trading guidance is unusually concrete for production practice. It recommends change management with review and approval, redundant validation, code-version archiving, strategy descriptions, quick disable mechanisms, pilot deployment, heightened real-time monitoring, independent quality assurance, data-integrity testing, segregated development environments, reconciliation, parameter review, message-volume controls, and controls against bypassing risk limits.[9] These recommendations map directly to an autonomous agent's operations runbook.

### 7.1 Minimum telemetry

**Data health:** feed freshness, packet gaps, duplicate timestamps, clock drift, stale books, crossed or invalid books, symbol metadata changes, and parser errors.

**Model health:** model and feature versions, feature missingness, distribution drift, signal magnitude, forecast disagreement, prediction calibration, and the fraction of decisions blocked by data gates.

**Portfolio and risk:** positions from the internal ledger versus venue, balances, gross and net exposure, leverage, concentration, unrealized and realized P&L, drawdown, funding or borrow accrual, and stress loss.

**Execution:** order acknowledgements, reject rates, cancel latency, fill ratio, partial fills, realized spread, slippage versus arrival price, impact by participation bucket, message rate, and unclosed orders.

**Operations:** process heartbeats, queue depth, CPU/memory pressure, credential or API errors, deployment version, configuration checksum, and all kill/restart events.

Every alert should include the data snapshot, model/version IDs, current positions, active orders, venue, and reason code. Logs should be append-only or otherwise tamper-evident enough for post-incident reconstruction.

### 7.2 Kill-switch design

Implement at least four levels:

1. **Strategy stop:** block new orders from one model or strategy while permitting risk reduction.
2. **Venue stop:** block and cancel orders for one venue or symbol when its feed, API, or reconciliation is unhealthy.
3. **Global new-order stop:** block all new orders across strategies and venues.
4. **Global cancel/flatten mode:** cancel all working orders and, only under a separately approved policy, submit bounded risk-reduction orders.

Automatic triggers should include stale or inconsistent market data, lost venue connectivity, position mismatch, duplicate-order detection, reject or cancel bursts, order/message-rate breach, abnormal slippage, price-collar breach, unexpected leverage, loss or drawdown threshold, and any process or clock-health failure. These are recommended engineering triggers, not claims that a source prescribes this exact list.

The kill plane must be able to cancel **all or a selected subset** of working orders and block additional submissions. ESMA explicitly describes immediate withdrawal of any or all outstanding orders and says one investment-firm decision should result in immediate withdrawal, while the function may consist of multiple procedures or switches rather than one monolithic application.[10] CFTC material similarly describes cancellation plus prevention of new orders until natural persons authorize resumption.[11]

Restart should require: a human acknowledgement; data-feed and venue-health confirmation; ledger-to-venue reconciliation; cancellation confirmation; a cooldown; and a small canary order or paper-mode observation. Never restart solely because a process has come back up.

## 8. Candidate architecture comparison

| Candidate | Evidence and advantages | Main production risks | Fit for sandbox first build |
|---|---|---|---|
| Transparent factor score + hard risk overlay | Directly maps to crypto factor evidence and is easy to reproduce and audit.[1] | May miss nonlinear interactions; signal decay and turnover can be severe | **Best fit.** One to three factors, small universe, explicit costs. |
| Regularized linear predictor | Controls correlated factors and is simple to retrain walk-forward | Weight instability, label leakage, and threshold tuning | Good second baseline after transparent score. |
| Tree ensemble | Gu et al. find tree and neural-network methods strong in their equity asset-pricing comparison and describe boosting/random-forest regularization.[2] | More tuning, more drift modes, less transparent attribution | Paper/shadow comparison first; do not make it the initial live authority. |
| Regime-gated multi-model ensemble | Can limit exposure when market state or model disagreement is adverse | Regime misclassification and a second layer of selection overfit | Use only as a risk scaler initially; defer alpha switching. |
| Multi-venue adaptive router | Potentially improves execution and diversifies venue dependence | Reconciliation, balances, APIs, outages, counterparty, and cost-model complexity | Defer. One venue first. |
| Deep or reinforcement-learning policy | Flexible but not supported as a necessary first step by the reviewed evidence | Data hunger, reproducibility, opaque failure, and backtest overfitting | **Do not use first.** |

## 9. Recommended sandbox build

The minimum credible build is:

- **Scope:** paper trading only, one venue, one or two liquid spot or perpetual pairs selected by an explicit rule, and no cross-venue routing.
- **Clock:** one deliberately chosen bar or event horizon. Every feature, label, and order decision uses a documented availability boundary.
- **Signals:** market/trend momentum plus a liquidity/volume feature, with volatility used initially for sizing and eligibility. Keep a market-exposure benchmark separate from the alpha sleeve.
- **Ensemble:** equal-weight two or three pre-registered components, with a disagreement cap and no learned meta-model in the first version.
- **Regime:** lagged rolling volatility and spread/depth state with hysteresis. It can reduce risk or block trades, but it should not switch freely among many alphas.
- **Validation:** rolling/expanding walk-forward, train-only preprocessing, chronological final test, explicit purge/embargo for overlapping labels, and a research ledger of every experiment.[3] [4] [5]
- **Costs:** venue-specific fees, observed spread, conservative slippage, partial fills, impact sensitivity, and funding/borrow or transfer costs where applicable. Reject trades whose forecast edge does not clear a cost and risk buffer.[6] [7] [13] [14]
- **Risk:** independent pre-trade gate with hard notional, leverage, concentration, turnover, rate, stale-data, loss, and drawdown limits. The execution layer cannot override it.[8] [9]
- **Operations:** append-only event and decision logs, code/config/data version IDs, reconciliation, dashboards, alert routing, and a paper-mode deployment before any capital.
- **Kill plane:** independent global new-order block plus cancel-all capability, with automatic triggers and human-authorized restart.[10] [11]

Promotion from paper to a limited canary should require passing operational tests, not a target return. The gate should include: no unresolved reconciliation breaks; deterministic replay of decisions; successful simulated exchange disconnect and recovery; successful cancel-all test; measured slippage within the modeled range; no leakage-test failures; and stable risk-limit enforcement under bursty messages and stale data. Real-capital deployment, if ever considered, should begin with a separately approved tiny limit and preserve the same independent controls.

## 10. Open questions and evidence limits

The reviewed sources do not provide a current, venue-specific crypto execution model, a universal crypto factor set, or evidence that one regime detector will generalize across exchanges and instruments. Liu, Tsyvinski, and Wu's sample ends in 2018 in the working-paper version.[1] The Bitcoin microstructure studies also use historical samples and different venues.[7] [14] Their numerical spreads and transaction costs must not be reused as current assumptions.

The official SEC, FINRA, ESMA, and CFTC materials address regulated securities or derivatives environments rather than an arbitrary autonomous crypto agent.[8] [9] [10] [11] They are used here for control principles, not as a legal determination. The report is an architecture audit and not investment, legal, or compliance advice.

The next empirical work should therefore be local and reproducible: collect the exact venue's trades, quotes, fees, fills, rejects, and outages; estimate cost and fill distributions; replay the complete order lifecycle; and test each signal under the same chronological, leakage-resistant, cost-aware protocol.

## References

[1]: https://www.nber.org/system/files/working_papers/w25882/w25882.pdf "Common Risk Factors in Cryptocurrency — Yukun Liu, Aleh Tsyvinski, and Xi Wu, NBER Working Paper 25882"

[2]: https://academic.oup.com/rfs/article/33/5/2223/5758276 "Empirical Asset Pricing via Machine Learning — Shihao Gu, Bryan Kelly, and Dacheng Xiu, The Review of Financial Studies"

[3]: https://econpapers.repec.org/RePEc:eee:csdana:v:120:y:2018:i:c:p:70-83 "A Note on the Validity of Cross-Validation for Evaluating Autoregressive Time Series Prediction — Christoph Bergmeir, Rob Hyndman, and Bonsoo Koo"

[4]: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253 "The Probability of Backtest Overfitting — David H. Bailey, Jonathan Borwein, Marcos López de Prado, and Qiji Jim Zhu"

[5]: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3275654 "A Backtesting Protocol in the Era of Machine Learning — Robert D. Arnott, Campbell R. Harvey, and Harry Markowitz"

[6]: https://www.smallake.kr/wp-content/uploads/2016/03/optliq.pdf "Optimal Execution of Portfolio Transactions — Robert Almgren and Neil Chriss"

[7]: https://www.sciencedirect.com/science/article/abs/pii/S0165176518302921 "How Investible is Bitcoin? Analyzing the Liquidity and Transaction Costs of Bitcoin Markets — Anne H. Dyhrberg, Sean Foley, and Jiri Svec"

[8]: https://www.sec.gov/files/rules/final/2010/34-63241fr.pdf "Risk Management Controls for Brokers or Dealers With Market Access — U.S. Securities and Exchange Commission, Release No. 34-63241"

[9]: https://www.finra.org/rules-guidance/notices/15-09 "Guidance on Effective Supervision and Control Practices for Firms Engaging in Algorithmic Trading Strategies — FINRA Regulatory Notice 15-09"

[10]: https://www.esma.europa.eu/sites/default/files/library/esma70-872942901-38_qas_markets_structures_issues.pdf "Questions and Answers on MiFID II and MiFIR Market Structures Topics — ESMA, including Question 16 on kill functionality"

[11]: https://www.cftc.gov/LawRegulation/FederalRegister/finalrules/2013-22185.html "Concept Release on Risk Controls and System Safeguards for Automated Trading Environments — U.S. Commodity Futures Trading Commission"

[12]: https://www.ssc.wisc.edu/~bhansen/718/Hamilton1989.pdf "A New Approach to the Economic Analysis of Nonstationary Time Series and the Business Cycle — James D. Hamilton, Econometrica"

[13]: https://www.aqr.com/Insights/Research/Working-Paper/Trading-Costs-of-Asset-Pricing-Anomalies "Trading Costs of Asset Pricing Anomalies — Andrea Frazzini, Ronen Israel, and Tobias J. Moskowitz, AQR Working Paper"

[14]: https://ideas.repec.org/a/eee/finlet/v23y2017icp300-305.html "On the Transaction Cost of Bitcoin — Thomas Kim, Finance Research Letters"

[15]: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3104816 "The 10 Reasons Most Machine Learning Funds Fail — Marcos López de Prado"

---

**Author:** Manus AI  
**Document status:** Research audit and sandbox architecture recommendation; sources and limitations are stated above.

> This report does not claim that any factor, model, or execution policy will be profitable. Its recommendation is to build a system in which those claims can be tested without allowing an unvalidated signal to bypass data, cost, risk, execution, monitoring, or emergency controls.
