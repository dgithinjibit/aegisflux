# AegisFlux Skills Requirements Audit

**Scope.** This audit compares the checked-out `/tmp/aegisflux-skills` engineering workflow with `/home/ubuntu/aegisflux`. It treats the skills repository as a process and design standard, not as a substitute for trading-control implementation. Source code in the target repository was not modified.

## Executive finding

The target has a credible paper-first architecture, typed risk evidence, useful ADRs, and passing Python/Rust tests. It does **not** yet satisfy the AegisFlux workflow contract. The largest gaps are missing repository setup files, no canonical domain glossary, no explicit test-seam agreement, no traceable vertical-slice issue workflow, an incomplete test command, and no independent two-axis review gate. The target’s runtime is also materially ahead of its execution lifecycle documentation in some areas but materially behind its own architecture in execution, reconciliation, independent kill-plane, and MeTTa-runtime enforcement.

The target’s current verification baseline is mixed: `make test` and `npm test` pass, but the root `test` script runs only Rust tests and `services/` tests. The separate `phase1/` and `packages/` suites pass when invoked directly. Frontend tests, schema validation, lint/type checks, and a clean-context review are not wired into the declared gate.

## Exact requirements and current state

### 1. Engineering workflow and traceability

**Requirement.** Before implementation, explore the repository using its domain vocabulary and ADRs; turn the request into a spec with problem, solution, user stories, implementation decisions, testing decisions, and out-of-scope items; agree the highest useful public seams; decompose the work into independently verifiable **vertical slices** with blocking edges; then implement through TDD, run regular type checks and focused tests, run the full suite, perform `/code-review`, and commit only after review. The tracker and triage vocabulary must be configured in `docs/agents/issue-tracker.md`, `docs/agents/domain.md`, and, when triage is installed, `docs/agents/triage-labels.md`.

**Observed evidence.** The target has `README.md`, `ARCHITECTURE.md`, `CONTRIBUTING.md`, `docs/AEGISFLUX_ROADMAP.md`, testing notes, and ADRs `docs/adr/0002-time-and-replay.md` and `docs/adr/0003-metta-authority.md`. It has no `CLAUDE.md`, `AGENTS.md`, `CONTEXT.md`, `CONTEXT-MAP.md`, `docs/agents/issue-tracker.md`, `docs/agents/domain.md`, or `docs/agents/triage-labels.md`. No issue or slice files and no blocking-edge representation were found. The roadmap is a useful architecture plan, but it is not an implementation spec or tracker-backed slice plan.

**Gap.** The workflow cannot be resumed by another agent with a configured tracker, canonical terms, approved seams, or dependency order. Add the setup files and publish the next roadmap phase as numbered, independently verifiable vertical slices. Do not put file paths or implementation snippets in issue bodies unless a schema or state machine is the decision itself.

**Concrete files/checks.** Add or select one of `CLAUDE.md` or `AGENTS.md`; add `CONTEXT.md` (single context is appropriate unless the repository is intentionally split); add `docs/agents/issue-tracker.md` and `docs/agents/domain.md`; add `docs/agents/triage-labels.md` if triage is adopted; add spec/slice records under the configured tracker. Check that every slice states its end-to-end behavior, acceptance criteria, seam, and blockers.

### 2. TDD seams and test quality

**Requirement.** Tests must observe behavior through public interfaces, at pre-agreed seams. Use the highest existing seam, confirm it before writing tests, write one failing test before minimal implementation, and repeat one seam/test/implementation at a time. Avoid private-method tests, implementation-coupled mocks, tautological expected values, horizontal “all tests then all code” work, and unverified seams.

**Observed evidence.** `phase1/test_phase1.py` tests public module functions and `PaperVenue`; `packages/test_phase2.py` tests `AegisFluxCoordinator` and typed risk validation. These are useful behavioral seams, and all direct suites currently pass. However, no seam register or spec records which seams were agreed, no red-before-green evidence is retained, and no tests cover the frontend or the full lifecycle. The root `package.json` test script omits `phase1/` and `packages/`, so the declared gate does not execute all existing tests. There is no schema-validation test command.

**Gap.** TDD compliance is not auditable from the repository. More importantly, coverage stops at signal-to-risk evidence. The architecture’s execution intent, idempotency, ambiguous venue outcome, reconciliation mismatch, restart recovery, policy-runtime parity, and independent kill-plane seams are absent or untested.

**Concrete files/checks.** Maintain a seam section in each spec or slice. Extend `phase1/test_phase1.py` and `packages/test_phase2.py` at public interfaces, and add tests for `ExecutionIntent`, paper order lifecycle, unknown submission outcomes, reconciliation, and kill-plane behavior before implementing them. Make the root test command run `phase1`, `packages`, `services`, Rust, frontend lint/type checks, and JSON-schema validation. Verify red-first work in PR history or issue links rather than relying on a retrospective claim.

### 3. Domain glossary and decisions

**Requirement.** Maintain a root `CONTEXT.md` containing only project-specific language. Definitions must be short and opinionated, with `_Avoid_` synonyms. Update it inline when terminology is resolved. Use ADRs only for hard-to-reverse, surprising trade-offs, with sequential names under `docs/adr/`; do not turn the glossary into an implementation spec.

**Observed evidence.** `ARCHITECTURE.md` and `docs/AEGISFLUX_ROADMAP.md` use important terms such as signal, desired exposure, risk-approved exposure, execution intent, venue report, reconciliation, kill plane, environment, and MeTTa policy kernel. They do not define canonical meanings or avoided synonyms in the required glossary format. Existing ADRs are a good start, but there is no link from an agent setup file to the domain document.

**Gap.** Agents can silently alternate between “signal” and “order,” “decision” and “approval,” or “venue outcome” and “fill.” That is high risk in this domain because the architecture explicitly says a signal is never an order and an agent response is never a risk approval.

**Concrete file/check.** Add `CONTEXT.md` with terms such as **SignalProposal**, **RiskDecision**, **ExecutionIntent**, **VenueReport**, **UnknownOutcome**, **ReconciliationMismatch**, **KillPlane**, **Environment**, and **ApprovedTarget**. For each, define what it is and list forbidden substitutes. Cross-check code, schemas, README, architecture, tests, and issue titles against the glossary.

### 4. Codebase design and seams

**Requirement.** Prefer deep modules: a small interface with substantial behavior behind it, placed at a clean seam. Treat the full interface as types, invariants, ordering, errors, configuration, and performance. Inject dependencies rather than constructing them internally; return results rather than hiding side effects; prefer one real seam over many speculative adapters.

**Observed evidence.** `packages/aegisflux/coordinator.py` has a narrow `evaluate_signal` entry point and explicitly avoids venue calls. `packages/risk/engine.py` has a useful typed-context seam and an append-only evidence adapter. These are good design directions. The coordinator directly imports the concrete risk evaluator and constructs its `EvidenceLog`; the evidence log reads and appends the file itself, and there is no injected clock, policy evaluator, ledger, venue, or kill-plane adapter. `validate_context` also converts several inputs to strings instead of enforcing the schema’s domain types and enum values.

**Gap.** The seams are not documented, and important complexity remains unearned or untestable at the highest interface. The current coordinator is a risk-evidence adapter, not the full lifecycle module promised by `ARCHITECTURE.md`. The runtime does not execute `metta/risk_reasoner.metta`; `policy_hash()` hashes the source file but `evaluate_signal()` calls deterministic Python risk evaluation with `require_metta_runtime=False`.

**Concrete files/checks.** Document module/interface ownership in `ARCHITECTURE.md` or the relevant spec. Keep the coordinator’s external seam, then inject clock, policy evaluator, evidence sink, and authoritative ledger state where variation is real. Add contract tests for schemas and rejection of malformed enums, decimals, timestamps, and missing facts. Require a policy-runtime parity test proving that the pinned MeTTa evaluator cannot approve malformed or missing facts.

### 5. Implementation and review

**Requirement.** Implementation must use TDD at agreed seams, run focused tests and type checks during the work, run the complete suite once at the end, invoke two-axis review against a fixed point, and commit after review. Review must report Standards and Spec separately. A review requires a resolved fixed point, non-empty `git diff <fixed-point>...HEAD`, a discovered spec source, documented standards, and an independent clean context. The tracker configuration must exist before review.

**Observed evidence.** `CONTRIBUTING.md` only requires separation of market, execution, and reasoning concerns, contract-preserving integrations, failure-path tests, and no secrets. The target has no review workflow or pull-request configuration. `npm test`/`make test` pass, but they omit the direct `phase1` and `packages` tests; frontend lint/type checking and build are separate or absent from the gate. The target is on a GitHub remote, but no issue-tracker configuration tells skills how to resolve issues or review specs.

**Gap.** A passing local command is not an auditable implementation gate. There is no proof that a change was reviewed against both repository standards and the originating spec, and the current skill sequence has a known sequencing hazard: review of `HEAD` does not include uncommitted work. Use an immutable candidate commit and a separate clean review context, then merge or release only after approval.

**Concrete files/checks.** Add a CI workflow that runs the complete test/build/lint/schema gate on pull requests. Require a review checklist with: fixed point, three-dot diff, commit list, spec source, Standards findings, Spec findings, and clean working tree. Add branch protection or an equivalent merge gate. Run `git diff --check`, secret scanning, dependency audit, and repository-file consistency checks in CI.

### 6. Repository files needed for compliance

At minimum, the target should contain the following project-owned artifacts:

| File or directory | Purpose | Current state |
|---|---|---|
| `CLAUDE.md` or `AGENTS.md` | Select and explain installed skills | Missing |
| `CONTEXT.md` or deliberate `CONTEXT-MAP.md` | Canonical domain language | Missing |
| `docs/agents/issue-tracker.md` | Issue operations and blocking-edge convention | Missing |
| `docs/agents/domain.md` | Domain-document consumer/layout rules | Missing |
| `docs/agents/triage-labels.md` | Canonical triage labels, if used | Missing |
| `docs/adr/` | Durable architectural trade-offs | Present, two ADRs |
| Spec and slice records in configured tracker | Traceability, acceptance criteria, blockers | Missing in the checked-out tree |
| Pull-request CI workflow | Executable quality and security gates | Missing |
| Test/seam documentation | Agreed public interfaces and prior art | Missing |

## Recommended slice order

1. **Repository workflow and glossary setup**: add the agent setup files, issue-tracker choice, domain glossary, and links to existing ADRs. No blocker.
2. **Schema and risk seam contract**: validate `SignalProposal`, `RiskContext`, and `RiskDecision` through the coordinator’s public seam, including malformed and missing facts. Blocked by slice 1.
3. **Paper execution and reconciliation**: add approved-delta execution, idempotency, durable lifecycle events, unknown outcomes, restart recovery, and mismatch blocking. Blocked by slice 2.
4. **Independent kill plane and policy-runtime parity**: test stop/cancel behavior independently of the coordinator and pin/verify MeTTa evaluation. Blocked by slice 3.
5. **Review and release gate**: wire complete tests, lint/type/schema/security checks, candidate-commit review, and branch protection. Blocked by slices 1–4.

## Checks to make executable

```sh
# Repository setup and vocabulary
for f in CLAUDE.md AGENTS.md CONTEXT.md docs/agents/issue-tracker.md docs/agents/domain.md; do test -e "$f"; done
find docs/adr -maxdepth 1 -type f -name '[0-9][0-9][0-9][0-9]-*.md' | sort

# Complete existing test surface
python3 -m unittest discover -s phase1 -p 'test_*.py'
python3 -m unittest discover -s packages -p 'test_*.py'
python3 -m unittest discover -s services -p 'test_*.py'
cargo test --manifest-path backend/Cargo.toml
pnpm --dir frontend lint
pnpm --dir frontend build

# Review and repository hygiene
git diff --check
git diff <fixed-point>...HEAD
git log <fixed-point>..HEAD --oneline
git grep -nEi 'api[_-]?key|secret|token|password|private[_-]?key' -- ':!*.lock'
```

The first five setup checks currently fail because the files are absent. The three Python suites and Rust tests pass when run directly. The target’s current root test command is incomplete and should not be treated as the full AegisFlux compliance gate.

## References

[1]: `/tmp/aegisflux-skills/skills/engineering/tdd/SKILL.md` "AegisFlux TDD skill"
[2]: `/tmp/aegisflux-skills/skills/engineering/domain-modeling/SKILL.md` "AegisFlux domain-modeling skill"
[3]: `/tmp/aegisflux-skills/skills/engineering/codebase-design/SKILL.md` "AegisFlux codebase-design skill"
[4]: `/tmp/aegisflux-skills/skills/engineering/implement/SKILL.md` "AegisFlux implement skill"
[5]: `/tmp/aegisflux-skills/skills/engineering/code-review/SKILL.md` "AegisFlux code-review skill"
[6]: `/home/ubuntu/aegisflux/ARCHITECTURE.md` "AegisFlux target architecture"
[7]: `/home/ubuntu/aegisflux/docs/AEGISFLUX_ROADMAP.md` "AegisFlux target roadmap"
[8]: `/home/ubuntu/aegisflux/packages/aegisflux/coordinator.py` "Decision coordinator implementation"
[9]: `/home/ubuntu/aegisflux/packages/risk/engine.py` "Typed risk engine and evidence log"
[10]: `/home/ubuntu/aegisflux/phase1/test_phase1.py` "Phase-one public-seam tests"
[11]: `/home/ubuntu/aegisflux/packages/test_phase2.py` "Phase-two coordinator/risk tests"
[12]: `/home/ubuntu/aegisflux/package.json` "Declared repository test command"
[13]: `/home/ubuntu/aegisflux/CONTRIBUTING.md` "Target contribution rules"

<!-- Audit performed without modifying source files. -->
