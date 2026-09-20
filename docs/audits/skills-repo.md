# Engineering and Process Audit: `dgithinjibit/skills`

## Executive conclusion

The audited repository is a **useful agent-workflow and engineering-practice library**, but it is **not sufficient as the control framework for a production autonomous trading startup**. Its strongest contribution is a disciplined path from requirements discovery through specification, ticket decomposition, test-driven implementation, review, debugging, and documentation. Its weakest areas are the controls that a trading system needs around live-money authorization, pre-trade risk, market-data integrity, order and position reconciliation, operational monitoring, incident response, release assurance, and regulatory evidence.

The repository also has material process risks for unattended use. The `implement` skill asks the agent to run `code-review` and then commit, while the review documentation says the review uses a three-dot diff against `HEAD`, excludes uncommitted work, and is preferably run in a fresh session. That makes the advertised closing review unreliable unless an interim commit and an independent session are introduced. The repository openly documents an unfixed recursion problem in `code-review` that has caused sub-agent fan-out, and an unfixed duplicate-background-agent problem in `research`. Those are unacceptable defaults for an autonomous process operating near financial risk.

**Recommendation:** adopt the repository as a supplemental engineering discipline only after hardening its source identity, CI and dependency gates, review sequencing, agent-budget controls, and known recursion bugs. Build a separate trading-control layer with explicit paper-trading, pre-trade risk, live authorization, kill-switch, reconciliation, audit-log, monitoring, and incident-response controls. None of those controls is supplied by this repository.

## Audited source and scope

This audit was performed against the public fork [1] at commit `6654f6b60cd9d5be8b54c6fafe44346dabeb3b76` on the `main` branch. GitHub identifies the repository as a fork of `mattpocock/skills`, with MIT licensing and `main` as the default branch. The commit subject is `feat: add 'Information access' category to retrospective skill for improved agent insights`.[2]

The audit covered the top-level README, repository instructions, context and invocation conventions, all skill buckets, promoted skill manifests, human-facing documentation, Changesets configuration, scripts, package metadata and lockfile, GitHub Actions, GitHub repository settings exposed through the API, and the repository's own documented known limitations. Findings distinguish observed facts from recommendations. The report does not infer capabilities that are not present in the audited tree.

## Repository profile

| Area | Observed contents | Engineering interpretation |
| --- | --- | --- |
| Purpose | Agent skills for engineering and productivity, described as small, adaptable, composable, and usable across models.[3] | A process and instruction library, not a trading runtime or deployment platform. |
| Skill inventory | 37 `SKILL.md` files: 18 under `engineering`, 7 under `productivity`, 8 under `in-progress`, 4 under `misc`, and none under `deprecated`. | The promoted set is 25 skills. Beta and maintenance material is present in the repository but separated from the plugin. |
| Distribution | Claude Code plugin manifest lists exactly 25 promoted skill directories. The README presents Claude plugin and `skills.sh` installation as exclusive routes.[3] [7] | The packaging boundary is explicit, but source identity is not consistent in the fork. |
| Per-skill metadata | Every discovered skill has an `agents/openai.yaml`; the local audit found no missing front matter, duplicate skill names, or user/model invocation mismatches. | Good structural discipline for multi-harness skill distribution. |
| Human documentation | 18 engineering pages and 7 productivity pages exist. The local audit found all four standard sections on 24 of 25 pages; `docs/productivity/wait-what.md` intentionally omits `Common questions` and explains that the minimal body is the design.[4] [15] | Strong documentation coverage, with one deliberate exception to the generic page invariant. |
| Runtime code | The repository contains small shell and Node helper scripts, not an order-management service, market-data service, strategy engine, or deployment system. | It cannot by itself enforce trading or production runtime safety. |
| Automation | One workflow, `.github/workflows/release.yml`, triggered by pushes to `main`. | Release automation exists, but validation and security gates are not wired into CI. |

## What the repository does well

### 1. It makes engineering intent explicit

The README describes a coherent flow: clarify intent through grilling, establish shared domain language, use feedback loops and TDD, improve module design, and review a diff against both standards and the originating specification.[3] The repository-level `CLAUDE.md` adds concrete invariants: promoted skills must appear in both the README and plugin manifest; every promoted skill gets a human-facing documentation page; invocation metadata must agree across harnesses; and `ask-matt` must remain an accurate router.[4] These are useful conventions for reducing agent ambiguity.

### 2. It has a meaningful planning and traceability model

`to-spec` requires a problem statement, solution, extensive user stories, implementation decisions, testing decisions, out-of-scope items, and further notes. `to-tickets` decomposes work into independently verifiable vertical slices and records blocking edges. The setup skill records the selected issue tracker, triage vocabulary, and domain-document layout.[5] This is a good foundation for traceability, provided the startup adds trading-specific acceptance criteria and approvals.

### 3. Its TDD and diagnosis guidance is stronger than a generic prompt

The TDD skill requires tests at public seams, user confirmation of the seams before writing tests, red-before-green, vertical slices, and avoidance of implementation-coupled or tautological tests.[12] The diagnosis skill requires a red-capable, deterministic feedback loop before hypothesis generation, minimization of the reproduction, falsifiable hypotheses, tagged instrumentation, a regression test at a correct seam, and cleanup before completion.[13] These are valuable habits for deterministic trading logic and risk-rule code.

### 4. The repository has useful human and agent boundaries

The invocation policy explicitly separates user-invoked skills from model-invoked skills and says that one skill must not call another user-invoked skill. It also standardizes explicit Skill-tool calls and warns that a two-skill step requires two calls.[8] The wizard skill includes confirmation gates, hidden secret entry, idempotent environment-file updates, GitHub secret writes, static verification, and a prohibition on running the wizard end-to-end without the human.[14] These are good patterns for setup work, although they are not a substitute for live-trading authorization controls.

### 5. The promoted-set consistency is currently strong

A local consistency check against the audited commit found 25 promoted skill directories, 25 matching plugin entries, complete top-level README links for the 18 engineering and 7 productivity skills, and matching documentation pages for those skills. The plugin-version check passes at `1.2.3` for `package.json` and `.claude-plugin/plugin.json`.[7] [16] This indicates that the repository's stated packaging conventions are mostly being followed in this snapshot.

## Findings

### Finding 1, critical: this is not a trading-control framework

The repository provides generic agent workflows and engineering guidance. The audited tree contains no dedicated production guidance for market-data validation, strategy versioning, backtesting and simulation parity, order lifecycle management, exchange or broker adapters, position and P&L integrity, pre-trade risk limits, leverage and margin, slippage controls, idempotency, order reconciliation, kill switches, circuit breakers, live-account authorization, surveillance, compliance, or trading incident response. The generic occurrence of words such as “order” or “payment” in design examples is not a trading control.

For a production autonomous trading startup, this is the largest scope gap. A disciplined coding workflow can help build a trading system, but it cannot establish that a strategy is safe to deploy, that an order is within risk limits, that fills reconcile to positions, or that an agent is authorized to place live orders.

### Finding 2, critical: the fork's identity and distribution metadata point to the upstream repository

The audited URL is `dgithinjibit/skills`, but the README installation commands use `mattpocock/skills`, the package repository URL uses `https://github.com/mattpocock/skills`, and `.claude-plugin/plugin.json` also identifies the repository as `mattpocock/skills`.[3] [7] GitHub identifies the audited repository as a fork of that upstream repository.[2] This creates a supply-chain and provenance ambiguity: a consumer following the documented installation path may install the upstream project rather than the audited fork, and a release or issue may be attributed to the wrong repository.

For a startup that needs reproducible agent behavior, the installation source must be explicit. Consumers should either intentionally consume the upstream project or the fork, never an ambiguous mixture. Production use should also pin the approved commit or release artifact rather than relying only on a moving branch or a generic `@latest` installer.

### Finding 3, critical: the advertised implementation review gate is sequenced inconsistently

`skills/engineering/implement/SKILL.md` says to run TDD, run the full test suite once at the end, use `/code-review`, and then commit the work.[9] The code-review skill instead requires a fixed point and reviews `git diff <fixed-point>...HEAD`.[10] Its published documentation states that three-dot comparison excludes staged and working-tree changes, and explicitly says that uncommitted work is invisible; it also recommends a fresh session because reviewing in the authoring session weakens independence.[11]

Therefore, the implementation flow's “review before committing” step can review an empty or stale diff unless the agent creates an interim commit. Even when a diff is visible, the same-session review is not the independent review recommended by the repository's own documentation. In an autonomous production process, this is a false confidence risk.

The flow needs a deterministic state transition such as: create an immutable candidate commit, run validation, run an independent clean-context review against that commit, require a human or policy approval, and only then merge or release. Alternatively, the review implementation must explicitly support staged and working-tree diffs and enforce an independent reviewer context.

### Finding 4, high: unattended sub-agent recursion and fan-out are documented as unfixed

The repository's own code-review documentation says that its Standards and Spec sub-agents can rediscover `code-review` and spawn more agents, with one report reaching more than 50 agents. It says the shipped skill does not contain the proposed recursion guard.[11] The research documentation similarly describes an open bug in which a background agent can spawn another general-purpose agent with the same instructions, producing overlapping runs and substantial token consumption.[17]

This is a direct reliability and cost risk for autonomous operation. In a trading startup it also creates an accountability problem: the number of delegated agents, their permissions, and their aggregate access to repository or external tools are not bounded by the skills themselves. Every delegated workflow should have an explicit maximum depth, maximum child count, timeout, budget, cancellation path, and prohibition on recursively invoking the parent skill.

### Finding 5, high: CI is release-only and does not enforce the repository's own quality gates

The only workflow is a release workflow triggered by pushes to `main`. It checks out the repository, installs Node 22 dependencies with `npm ci`, and invokes the Changesets action with write permissions for contents and pull requests.[6] There is no CI job for tests, linting, type checking, front-matter parsing, README and plugin consistency, documentation coverage, shell syntax or ShellCheck, link validation, dependency audit, or strict plugin validation.

The package exposes only `changeset`, `version`, and `check-plugin-version` scripts. `npm run check-plugin-version` passes in the audited snapshot, but `npm test`, `npm run lint`, and `npm run typecheck` are not defined. The repository has no repository-owned automated test suite for the skills themselves. The documented command `claude plugin validate . --strict` is mentioned in `CLAUDE.md`, but the repository does not run it in CI, and the `claude` CLI was not installed in the audit environment.[4]

For a production process, quality claims should be executable gates rather than prose instructions. At minimum, a pull request should fail if the promoted set, invocation metadata, docs, plugin manifest, version synchronization, or security checks are inconsistent.

### Finding 6, high: dependency and repository security signals are not clean

`npm audit` on the locked dependency set reported one high-severity vulnerability in transitive `js-yaml`: the lockfile contains `4.2.0` and a nested `3.14.2`.[18] The audit output cites quadratic-complexity denial-of-service advisories for affected versions. These packages are development dependencies in this repository, so the finding does not by itself prove exposure in a trading runtime. It does show that release and authoring tooling is not currently on an accepted vulnerability baseline.

GitHub's API reports that the `main` branch is not protected, that repository rulesets are empty, and that vulnerability alerts are disabled.[19] [20] [21] Those settings mean the repository does not expose an enforceable review gate or a GitHub-native dependency-alert control in the audited fork. A production startup should not treat an unprotected branch and an unmonitored dependency graph as an acceptable release boundary.

### Finding 7, high: release automation has write authority without visible validation, provenance, or rollback controls

The release workflow grants `contents: write` and `pull-requests: write`, then uses Changesets to create a version pull request and run `npx changeset tag`.[6] The package is marked `private`, and the Changesets configuration enables versioning and tagging of private packages, so this is a source/plugin release process rather than an ordinary public npm package publish.[5] The audited repository does not show artifact signing, provenance attestations, an immutable release verification step, a staged rollout, a rollback procedure, or a post-release smoke test.

The write permissions may be appropriate for Changesets, but they should be isolated to a protected release workflow that is triggered only after required validation and approval. For an autonomous startup, agent-authored changes must never be able to move directly from a text change to live deployment or live trading authorization.

### Finding 8, medium: the lockfile root version is inconsistent with the package version

`package.json` declares version `1.2.3`, while the root package entry in `package-lock.json` declares `0.0.0`. The dedicated plugin-version script checks only `package.json` against `.claude-plugin/plugin.json`; it does not check the lockfile root version.[5] [16] `npm ci` succeeded in the audit environment, so this is not currently an install failure. It is nevertheless release metadata drift that can confuse tooling, provenance, and incident reconstruction. The lockfile should be regenerated or an explicit policy should document why the root version is intentionally different, and CI should check the chosen invariant.

### Finding 9, medium: the repository's prose convention is not fully enforced

`CLAUDE.md` says that no em dash may appear anywhere in repository prose, including the changelog.[4] A local scan of the audited snapshot found em dashes in `CHANGELOG.md`. This is a small issue compared with trading safety, but it demonstrates that a stated repository invariant is not backed by a validation gate. The same pattern could permit more consequential metadata or process drift unless the repository adds machine-checkable checks for its explicit conventions.

### Finding 10, medium: documented known limitations reduce autonomous routing reliability

The `ask-matt` documentation says the router can report installed skills as missing because user-invoked skills are omitted from the model's injected skill list, and it can recommend a skill based on its own summary without opening the target skill. It calls both behaviors known and unfixed.[15] The triage documentation records a GitHub discovery command that uses an `authorAssociation` field the GitHub CLI does not expose and a setup limitation in which labels are documented but not created automatically.[22]

These issues are manageable in an interactive workflow because the human can correct the agent. They are not safe defaults for unattended operation. Autonomous use should bypass the prose router for critical flows, resolve skills from a machine-checked manifest, fail closed when prerequisites are missing, and verify that tracker operations actually succeeded.

### Finding 11, medium: the generic documentation invariant has a deliberate exception that should be encoded

The repository instructions say that a finished promoted documentation page carries four sections, including `Common questions`.[4] `docs/productivity/wait-what.md` intentionally omits that section and explains that the minimal three-line skill is the design.[15] This is a defensible content decision, not evidence that the skill is incomplete. It is nevertheless an undocumented exception in the repository-level invariant. The documentation checker should encode the exception explicitly, or the invariant should be narrowed to “where applicable,” so that maintainers and automation do not disagree.

## Suitability for a production autonomous trading startup

The repository is suitable for the **agent-facing engineering layer** of a startup if it is treated as advisory process guidance and constrained by stronger controls. In particular, the grilling, domain-modeling, specification, vertical-ticket, TDD, diagnosis, and two-axis review ideas can improve the quality of changes to strategy research, data processing, risk code, and infrastructure.

It is not suitable as the **system-of-record for trading safety**. Nothing in the audited source proves that an agent cannot send a live order, exceed a position limit, trade on stale data, duplicate an order after a retry, lose reconciliation state, bypass a kill switch, or operate without an auditable approval trail. Those controls must be implemented and tested in the trading platform and its deployment environment, not inferred from agent prompts.

## Recommended actions

1. **P0, establish a single approved source.** Decide whether the company consumes `dgithinjibit/skills` or `mattpocock/skills`. Correct README, package, plugin, marketplace, badge, and installer references to match that decision. Record the approved repository, commit or release, checksum, and update owner. Do not use `@latest` for the production agent baseline without a controlled promotion process.

2. **P0, add mandatory pull-request gates.** Add CI for front-matter and YAML parsing, invocation-policy parity, promoted-set and documentation consistency, plugin manifest validation, package/plugin/lockfile version invariants, shell syntax and ShellCheck, link checking, dependency audit, and a repository-owned test suite. Add strict plugin validation to a job that uses the supported Claude CLI or a deterministic replacement validator.

3. **P0, protect the release branch and reduce release authority.** Require pull-request review and successful status checks before merging. Keep release write permissions in a narrowly scoped workflow. Add immutable artifact or commit provenance, a release smoke test, a documented rollback, and a release approval step. Re-enable GitHub vulnerability alerts or provide an equivalent continuously monitored dependency service.

4. **P0, create a trading-control layer outside this repository.** Define and test paper-trading and live-trading environments; market-data freshness and validity checks; strategy and model versioning; pre-trade risk limits; position, notional, leverage, and loss limits; idempotent order submission; broker or exchange acknowledgements; fill-to-position reconciliation; duplicate-order detection; kill switches and circuit breakers; secret isolation; append-only audit logs; monitoring and alerting; incident response; and regulatory/compliance review. Treat live-order capability as a separately approved tool, not a default agent capability.

5. **P0, repair the review state machine.** Make review operate on an immutable candidate commit or explicitly support staged and working-tree changes. Run the review in a clean, independent context. Require the review result and automated gates before merge. Do not advertise a review-before-commit step that cannot see the changes it is supposed to review.

6. **P1, impose agent execution limits.** Add recursion guards to `code-review` and `research`. Enforce maximum delegation depth, child count, wall-clock duration, token or cost budget, tool permission scope, and cancellation. Record a run identifier and the complete delegation graph. For live trading, the agent should have no order-placement permission during planning, coding, review, or research.

7. **P1, remediate or quarantine documented known bugs.** Fix the router's stale or incomplete skill-discovery behavior, make tracker setup create or verify required labels, and replace the broken external-PR discovery command. Until fixed, disable those paths in unattended runs and make missing prerequisites fail closed.

8. **P1, update and monitor dependencies.** Upgrade or otherwise remediate the vulnerable `js-yaml` paths reported by `npm audit`, document the accepted residual risk if a transitive constraint prevents an immediate update, and make the audit a CI gate with a reviewable exception process.

9. **P2, repair metadata and convention drift.** Regenerate or explain the `package-lock.json` root version, remove the em dashes from `CHANGELOG.md` or adjust the stated convention, and encode the intentional `wait-what` documentation exception in the checker. Add a machine-generated inventory check so a new promoted skill cannot silently become absent from the plugin or docs.

10. **P2, separate generic agent guidance from trading runbooks.** Keep this repository as a reusable engineering skills dependency. Maintain company-owned documents and code for trading domain language, risk policy, model governance, operational controls, approval matrices, deployment procedures, and incident response. Those documents should be versioned, reviewed by the responsible engineering and risk owners, and linked from the startup's own `CLAUDE.md` or equivalent policy file.

## References

[1]: https://github.com/dgithinjibit/skills "Audited repository: dgithinjibit/skills"
[2]: https://github.com/dgithinjibit/skills/tree/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76 "Audited repository snapshot at commit 6654f6b"
[3]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/README.md "Repository README"
[4]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/CLAUDE.md "Repository conventions and maintenance rules"
[5]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/package.json "Package metadata, scripts, and dependencies"
[6]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/.github/workflows/release.yml "Release GitHub Actions workflow"
[7]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/.claude-plugin/plugin.json "Claude Code plugin manifest"
[8]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/.agents/invocation.md "User-invoked and model-invoked skill policy"
[9]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/skills/engineering/implement/SKILL.md "Implementation workflow skill"
[10]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/skills/engineering/code-review/SKILL.md "Code-review workflow skill"
[11]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/docs/engineering/code-review.md "Code-review documentation and known limitations"
[12]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/skills/engineering/tdd/SKILL.md "Test-driven development skill"
[13]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/skills/engineering/diagnosing-bugs/SKILL.md "Bug diagnosis workflow skill"
[14]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/skills/engineering/wizard/SKILL.md "Human-in-the-loop setup wizard skill"
[15]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/docs/engineering/ask-matt.md "Router documentation and known limitations"
[16]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/scripts/sync-plugin-version.mjs "Plugin-version synchronization and check script"
[17]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/docs/engineering/research.md "Research workflow documentation and known limitations"
[18]: https://github.com/advisories/GHSA-52cp-r559-cp3m "js-yaml quadratic-complexity denial-of-service advisory"
[19]: https://api.github.com/repos/dgithinjibit/skills/branches/main/protection "GitHub API: main branch protection"
[20]: https://api.github.com/repos/dgithinjibit/skills/rulesets "GitHub API: repository rulesets"
[21]: https://api.github.com/repos/dgithinjibit/skills/vulnerability-alerts "GitHub API: repository vulnerability alerts"
[22]: https://github.com/dgithinjibit/skills/blob/6654f6b60cd9d5be8b54c6fafe44346dabeb3b76/docs/engineering/triage.md "Triage documentation and known limitations"

*Audit artifact prepared from the exact repository URL and commit identified above. No claim is made that a recommended control exists today unless it is cited as present in the audited snapshot.*
