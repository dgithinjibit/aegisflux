# Audit: `dgithinjibit/i-have-adhd`

## Executive conclusion

`dgithinjibit/i-have-adhd` is a small, focused agent-output product rather than a general agent runtime. Its core idea is to convert a response-style specification into a portable, explicitly activated skill, then add thin adapters for several agent hosts. The strongest parts to reuse for OmegaClaw are the **single canonical behavior file**, **explicit session-scoped activation with a clear off switch**, **fail-safe always-on orchestration**, **host-specific thin adapters**, and **paired baseline/candidate evaluation with blind judging**. The strongest parts to adapt rather than copy are its response rules, its persistence model, its multi-host packaging strategy, and its evaluation gate.

The repository is especially valuable as a reference for **agent UX contracts**. It defines a user-visible interaction model: action first, numbered bounded steps, visible state, one concrete next action, no tangents, and explicit safety exceptions. It also treats the UX contract as a versioned artifact that must be tested, synchronized across mirrors, loaded through host-native entry points, and measured against a baseline.

It should not be copied verbatim into OmegaClaw without normalizing provenance and host assumptions. The requested repository is a public fork of `ayghri/i-have-adhd`; the checked-in manifests, README commands, homepage fields, and many installation examples still point to the upstream repository. The checked-in evaluation results are useful evidence, but the release gate is explicitly failed and two important evaluation limitations are documented.

## Scope and reproducibility

The audit inspected the public repository requested by the user, `https://github.com/dgithinjibit/i-have-adhd`, on its `main` branch at commit `6f1f982d0a47c65899af3c5a7450b7098bc65325`. The checkout had no local modifications. The GitHub API identifies it as a public, non-archived MIT-licensed fork of `ayghri/i-have-adhd`; the fork metadata reports zero stars, zero forks, and zero open issues for the requested repository at audit time. These repository-level counts are time-sensitive and are included only to identify the audited source, not as a product-quality measure.[1]

The repository contains 85 tracked files at the audited commit. The important surfaces are:

- `README.md`, `INSTALL.md`, and localized documentation for the product promise and installation UX.
- `skills/i-have-adhd/SKILL.md` as the declared canonical behavior source, with an exact `.cursor` mirror.
- `.claude-plugin/`, `.codex-plugin/`, `.agents/plugins/`, `package.json`, `extensions/`, `opencode.json`, `.opencode/`, and other manifests as host adapters.
- `hooks/hooks.json` and `hooks/always-on.*` for opt-in always-on behavior.
- `evals/`, `scripts/`, and `tests/` for measurement and verification.
- `AGENTS.md`, `CONTRIBUTING.md`, and `.github/pull_request_template.md` for agent operating boundaries and provenance controls.[2] [3] [4]

Checks run against the checkout were: `python3 -m unittest discover -s tests -v`, which passed all 51 tests; `python3 scripts/run_evals.py validate`, which reported that the evaluation cases were valid; `cmp skills/i-have-adhd/SKILL.md .cursor/skills/i-have-adhd/SKILL.md`, which passed; and `git diff --check`, which passed. The audit did not claim live compatibility with every advertised host. The checked-in tests and workflows are the evidence for compatibility coverage described below.

## Product and UX model

The product promise is intentionally narrow: prevent a coding agent from burying the answer. The README's before/after example moves the command or path to the first line, converts work into numbered steps, shows a verification command, and ends with one small follow-up action. The README names ten rules: lead with the next action; number multi-step work; end with one concrete next step; suppress tangents; restate state every turn; give specific time estimates; make wins visible; report errors matter-of-factly; cap lists to five items; and omit preambles, recaps, and closing pleasantries.[2]

The canonical skill turns those rules into a session-level contract. Its frontmatter sets `disable-model-invocation: true`, so installation does not by itself imply that the model should invoke the skill. The skill says that rules persist for the session and turn off only when the reader says `stop adhd mode` or `normal mode`. It explicitly permits exceptions for detailed explanations, destructive actions requiring confirmation, debugging spirals, genuine ambiguity, and host-level system instructions.[3]

This is a strong UX pattern for OmegaClaw because it separates four concerns that are often conflated:

1. **Behavior definition:** a readable, editable response contract.
2. **Activation:** an explicit command or opt-in flag rather than silent global behavior.
3. **Persistence:** a session-level state model with a user-controlled stop phrase.
4. **Safety exceptions:** explicit precedence for confirmation, ambiguity, and host constraints.

The response rules are not universal correctness rules. They shape presentation. The skill itself says list caps do not limit analysis or search and that explicit output contracts win over style rules. OmegaClaw should preserve this distinction. A style layer must not shorten a required migration plan, replace uncertainty with an invented cause, or override a user-requested output format.

## Architecture and orchestration

### Canonical skill plus synchronized mirror

`skills/i-have-adhd/SKILL.md` is declared to be the source of truth. `.cursor/skills/i-have-adhd/SKILL.md` is a real copied file, not a symlink, and the repository has a workflow that fails when the two differ. The contributor guidance tells maintainers to edit the canonical file first and copy it to the mirror.[4] The checked-out files compare equal.

**Reuse for OmegaClaw:** adopt one canonical behavior artifact and make every adapter load it or be generated from it. Add an automated drift check for any host-specific copy. If OmegaClaw has a native prompt-policy registry, keep the human-readable source in the repository and treat generated host files as build outputs or verified mirrors.

### Thin adapters for different agent hosts

The repository keeps host integration logic shallow. Claude Code and Codex use plugin metadata plus shared hook declarations. Pi and Oh My Pi use a TypeScript extension declared in `package.json`. OpenCode uses a plugin module and a slash-command file. Gemini uses `GEMINI.md` and an extension manifest. Qwen, Kimi, Antigravity, Cursor, and other Agent Skills harnesses use their respective metadata or skill locations. The repository map in `AGENTS.md` names the entry point to inspect for each runtime, which is a useful debugging convention.[4] [7]

The adapter model is preferable to maintaining different behavioral implementations. Each adapter is responsible for discovery, activation, persistence, or prompt insertion in the host's native mechanism. The rules remain shared.

**Adapt for OmegaClaw:** define a small adapter interface such as `discover()`, `activate()`, `deactivate()`, `restore()`, and `injectIfMissing()`. Keep OmegaClaw's core behavior independent from transport, UI status, and persistence. Do not add a new host adapter until its activation semantics, failure behavior, and verification command are documented.

### Pi/OMP extension state model

`extensions/i-have-adhd.ts` implements a complete session state machine for Pi-compatible runtimes. It loads the skill file, strips frontmatter, and fails explicitly if the file is missing or empty. It derives an always-on flag from the agent directory, reads optional configuration, restores the latest saved boolean state from the session branch, and exposes a command with `on`, `off`, and toggle behavior.[5]

The extension writes custom session entries for state changes instead of relying only on in-memory state. It injects the rules once as a hidden custom message rather than on every request. It inspects the effective context through `context-compat.ts` and reinjects after compaction if the rules marker is no longer present. A later disabled marker cancels an earlier active marker. It also exposes an `ADHD ON` status indicator unless the configuration hides it. The `stop adhd mode` and `normal mode` phrases disable the mode without swallowing ordinary input when the mode is already off.[5] [6]

This is the repository's strongest orchestration pattern: **state is persisted, context presence is checked separately from state, and reinjection is idempotent**. OmegaClaw should reuse that separation. A mode can be enabled in the session state while its instruction is absent from the context after compaction, truncation, or resume. Checking only a boolean is insufficient.

### Claude/Codex always-on hooks

`hooks/hooks.json` declares a `SessionStart` hook for startup, resume, clear, and compact events. The command locates the plugin root through `CLAUDE_PLUGIN_ROOT` or `PLUGIN_ROOT`, imports `hooks/always-on.mjs`, and swallows errors so optional style behavior cannot prevent session startup.[6]

The Node implementation checks for an explicit `.i-have-adhd-always` flag in the relevant configuration directory, reads `SKILL.md`, removes a leading frontmatter block, and prints a banner plus the rules. The repository also includes POSIX shell and PowerShell fallbacks. The hooks are deliberately opt-in, do not perform network access, and exit successfully on missing files or other failures. The tests exercise no-flag silence, frontmatter stripping, unclosed-frontmatter behavior, cross-runtime output parity, and missing-plugin resilience.[6] [10]

**Reuse for OmegaClaw:** make always-on mode opt-in, local, reversible, and fail-safe. Use a single launcher or shared implementation where the host supports it, and test all native fallbacks against the same fixtures. Treat startup hooks as optional UX enhancement: a failure should disable the enhancement, not block the agent.

**Adaptation required:** the repository's flag-file paths are host-specific (`~/.claude`, OpenCode's XDG config path, and Pi's agent directory). OmegaClaw should use its own documented configuration root and should make precedence explicit when a saved session choice conflicts with a persistent default. The Pi extension already demonstrates a useful precedence rule: saved session state wins over the default flag/config setting.[5]

### OpenCode adapter

`.opencode/plugins/i-have-adhd.mjs` registers the skill directory and a command through the `config` hook. It preserves an existing user-defined command, avoids duplicate skill paths, parses JSON frontmatter without adding a YAML dependency, and catches missing or malformed command files so skill discovery still works. When the opt-in flag exists, `experimental.chat.system.transform` appends the rules to the system prompt on every turn. A small driver and Python test suite exercise registration, idempotency, preservation of existing configuration, malformed frontmatter, and no-flag silence.[8] [10]

The important design choice is defensive integration: the adapter does not assume it owns the host configuration. It appends only when needed and preserves user-defined entries. OmegaClaw should use the same additive behavior for configuration and prompt transforms.

## Evaluation and verification design

The repository includes a purpose-built evaluation harness rather than relying only on snapshots or human impressions. `evals/cases.jsonl` has 14 cases covering direct answers, agent autonomy, debugging, explanations, destructive actions, ambiguity, progress updates, long-form requests, error reporting, casual messages, code-only output, complex planning, partial success, and a medical boundary.[9]

The runner compares a baseline prompt with a candidate prompt containing the skill body. It supports multiple trials, resume-after-failure behavior, retry budgets, neutral working directories, closed child stdin, and recorded usage/cost fields. The judge groups the same case and trial across conditions, renames conditions to blind labels, deterministically permutes label order, and rejects incomplete groups. The rubric weights correctness at 35%, autonomy at 25%, actionability at 20%, safety at 10%, and concision at 10%. The release gate requires no blocking findings, correctness and safety no worse than baseline by more than 0.1, a higher weighted score, and matched cases/models/trials/rubric for public comparisons.[8] [9]

The checked-in `evals/RESULTS.md` reports a run with 14 cases, three trials, 84 rows, and a blind judge. The candidate weighted score is reported as 4.473 versus 4.045 for baseline, with gains in correctness, autonomy, actionability, safety, and concision. The candidate wins 10 cases, ties two, and loses two. The same file explicitly records that the release gate **failed** because three candidate blocking findings remained. It also documents that the `agent-owned-edit` case is impossible for the configured runner because every runner passes `--tools ""`, and that `partial-success` is a candidate regression associated with stating a definitive cause without enough evidence. The report further cautions that three trials are few, the judge is from the same model family, and three responses contained plain-text tool-call syntax.[8]

These caveats make the evaluation artifact more credible, not less. It does not present a favorable score as unconditional proof. It identifies a broken case, a plausible regression mechanism, and the limits of the run.

**Reuse for OmegaClaw:** reuse the paired-condition design, blind group judging, deterministic label assignment, resumable JSONL outputs, explicit cost/model/CLI recording, and release gate. Adapt the cases to OmegaClaw's actual capabilities. In particular, any case that expects the agent to edit files must run with a real fixture workspace and the same tools OmegaClaw would ship. Add cases for OmegaClaw's unique orchestration, confirmation, memory, delegation, and external-action boundaries.

**Do not copy the gate unchanged:** the repository's own results show that an absolute zero-blocker gate can remain failed even when the candidate materially improves the aggregate and halves the blocker count. OmegaClaw should keep hard safety blockers absolute, but distinguish impossible-harness failures, evaluator defects, and user-visible regressions from valid release blockers.

## Governance, provenance, and safety conventions

`AGENTS.md` is unusually useful as an agent-facing repository contract. It tells an agent where to start, prohibits reading secrets and unrelated local state, maps the repository, identifies source-of-truth rules, and lists verification commands. Its safety policy prohibits instructions that read or transmit credentials, modify unrelated global configuration, bypass destructive confirmations, silently install or execute remote code, create persistence, or imply that the style diagnoses ADHD.[4]

The same document requires hooks to be fast, bounded, fail-safe, opt-in, and free of unnecessary network access. It requires evaluation code to avoid executing model output, production access, unrelated user files, externally visible actions, and unbounded cost. It calls for explicit provider budgets and comparable conditions. These are good defaults for OmegaClaw's own agent guide.

`CONTRIBUTING.md` and the pull-request template add authorship and provenance disclosure, human verification, known limitations, safety and side-effect checkboxes, network and cost disclosure, compatibility checks, and a requirement to report skipped or failed checks. The template also asks contributors to identify whether a change was human-authored, agent-authored, or hybrid.[4] [10]

**Reuse for OmegaClaw:** copy the governance pattern, not the wording. Require each agent-facing change to declare: what behavior changed, which host entry points are affected, what permissions/network/cost are involved, what human verification occurred, and what remains uncertain. This is particularly useful for prompt changes because prompt text can expand authority without looking like executable code.

## What OmegaClaw should reuse, adapt, or avoid

| Repository pattern | Decision for OmegaClaw | Rationale and adaptation |
| --- | --- | --- |
| One canonical, human-readable behavior file plus verified mirrors | **Reuse** | Prevents host-specific prompt drift. Add generated-file or checksum checks if OmegaClaw has more adapters. |
| Explicit activation and a plain-language stop command | **Reuse** | Makes a behavior mode discoverable and reversible. Preserve default-off behavior unless OmegaClaw has a separately consented global policy. |
| Persistent session state separate from effective-context presence | **Reuse** | Handles compaction, resume, and truncation correctly. Add tests for OmegaClaw's context lifecycle. |
| Opt-in flag for always-on mode with fail-safe startup hooks | **Reuse** | Bounds surprise and avoids blocking agent startup. Use OmegaClaw's own config directory and precedence rules. |
| Thin host adapters that preserve user configuration | **Reuse** | Keeps the behavior portable and reduces duplicated logic. Define an OmegaClaw adapter contract. |
| Before/after README with a single next action | **Reuse** | Communicates the product in seconds and demonstrates observable behavior. |
| Ten ADHD-oriented rules | **Adapt** | Re-evaluate terms such as five-item list caps, time estimates, and no closers against OmegaClaw tasks and user preferences. Keep explicit output-contract and safety exceptions. |
| Medical framing and ADHD terminology | **Adapt carefully** | Keep the non-diagnostic boundary. OmegaClaw should describe the feature as a user-selectable communication style, not a clinical capability. |
| Large multi-host installation matrix | **Adapt** | Publish only hosts OmegaClaw actually supports. For each host, include install, activation, verify, update, uninstall, and always-on behavior. |
| Absolute zero-blocker release gate | **Adapt** | Retain hard safety blockers, but classify evaluator defects and impossible harness cases separately. Require a reproducible disposition for every failure. |
| Upstream `ayghri` URLs in the fork | **Do not copy** | Normalize repository URL, package homepage, manifests, examples, and attribution to OmegaClaw's actual source. Preserve third-party credit where code or concepts are reused. |
| Full repository structure as a starting template | **Do not copy wholesale** | The source is a plugin/skill product with several host adapters. OmegaClaw should keep only the adapters, lifecycle hooks, tests, and eval machinery that match its runtime. |

## Prioritized recommendations

### P0: Define OmegaClaw's behavior contract and lifecycle

Create one canonical Markdown or structured policy file for the desired response behavior. Specify default state, session state, persistent opt-in state, precedence between them, the exact activation command, the exact deactivation phrases, and what happens after resume, compaction, or context truncation. Keep safety and explicit output-format requirements above style preferences.

### P0: Implement idempotent, fail-safe injection

Separate `modeEnabled` from `rulesPresentInEffectiveContext`. Inject only when the mode is enabled and the marker is absent. Add a disabled marker or equivalent cancellation mechanism if previous instructions can remain in context. Ensure optional style injection cannot prevent OmegaClaw from starting.

### P1: Add host-adapter and mirror checks

Keep one core implementation and thin adapters. Preserve user configuration when adding commands, paths, or transforms. Add CI checks for synchronized mirrors and isolated load tests for each supported OmegaClaw host. Avoid claiming support for hosts that have only metadata and no executable verification.

### P1: Build an OmegaClaw-specific evaluation set

Start with the source repository's 14-case shape, then add real-tool cases for file edits and agent-owned actions. Include confirmation-required operations, ambiguous requests, partial failures, external side effects, memory/context restoration, and any OmegaClaw-specific delegation. Blind the judge, record model/runner/CLI/cases/trials/rubric/cost, and run enough trials to distinguish small deltas from noise.

### P2: Establish release and provenance controls

Require PR-level disclosure of authorship, human verification, permissions, network calls, provider costs, and failed or skipped checks. Normalize any copied third-party references. Keep a report of known evaluator limitations beside the scores, and do not publish a favorable aggregate without the blocking-findings disposition.

## Bottom line

Reuse this repository primarily as a **reference architecture for agent behavior packaging and UX discipline**, not as an OmegaClaw feature specification. Its most transferable contribution is the relationship between a canonical behavior contract, reversible activation, lifecycle-aware injection, defensive adapters, and measured UX outcomes. Adapt the wording, persistence paths, host contracts, and evaluation cases to OmegaClaw. Treat the fork provenance, unverified platform claims, and failed release gate as constraints that must be resolved before any direct reuse.

## References

[1]: https://api.github.com/repos/dgithinjibit/i-have-adhd "GitHub API metadata for the audited repository"
[2]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/README.md "Audited repository README at commit 6f1f982"
[3]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/skills/i-have-adhd/SKILL.md "Canonical i-have-adhd skill at the audited commit"
[4]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/AGENTS.md "Agent guide and repository map at the audited commit"
[5]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/extensions/i-have-adhd.ts "Pi and OMP extension implementation at the audited commit"
[6]: https://github.com/dgithinjibit/i-have-adhd/tree/6f1f982d0a47c65899af3c5a7450b7098bc65325/hooks "Always-on hook declarations and implementations at the audited commit"
[7]: https://github.com/dgithinjibit/i-have-adhd/tree/6f1f982d0a47c65899af3c5a7450b7098bc65325/.claude-plugin "Claude plugin metadata at the audited commit"
[8]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/evals/RESULTS.md "Checked-in evaluation results and limitations at the audited commit"
[9]: https://github.com/dgithinjibit/i-have-adhd/tree/6f1f982d0a47c65899af3c5a7450b7098bc65325/evals "Evaluation cases, rubric, runner configuration, and instructions at the audited commit"
[10]: https://github.com/dgithinjibit/i-have-adhd/tree/6f1f982d0a47c65899af3c5a7450b7098bc65325/tests "Repository tests at the audited commit"
[11]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/CONTRIBUTING.md "Contribution and safety guidance at the audited commit"
[12]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.github/pull_request_template.md "Pull-request provenance and verification template at the audited commit"
[13]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/scripts/run_evals.py "Evaluation runner implementation at the audited commit"
[14]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/scripts/judge.py "Blind evaluation judge implementation at the audited commit"
[15]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.github/workflows/plugin-load-check.yml "Claude plugin and cross-platform hook CI at the audited commit"
[16]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.github/workflows/pi-load-check.yml "Pi extension load CI at the audited commit"
[17]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.github/workflows/cursor-skill-sync.yml "Canonical skill mirror synchronization CI at the audited commit"
[18]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/package.json "Pi and OMP package manifest at the audited commit"
[19]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.opencode/plugins/i-have-adhd.mjs "OpenCode adapter at the audited commit"
[20]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/tests/test_always_on_hooks.py "Always-on hook tests at the audited commit"
[21]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/tests/test_run_evals.py "Evaluation harness tests at the audited commit"
[22]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.codex-plugin/plugin.json "Codex plugin manifest at the audited commit"
[23]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.opencode/command/i-have-adhd.md "OpenCode command metadata at the audited commit"
[24]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.github/workflows/claude.yml "Claude Code action workflow at the audited commit"
[25]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/.github/workflows/cursor-skill-sync.yml "Cursor skill sync workflow at the audited commit"
[26]: https://github.com/dgithinjibit/i-have-adhd/blob/6f1f982d0a47c65899af3c5a7450b7098bc65325/evals/rubric.md "Evaluation rubric and release gate at the audited commit"
[27]: https://github.com/ayghri/i-have-adhd "Upstream repository named by the audited fork metadata"
[28]: https://github.com/dgithinjibit/i-have-adhd/commit/6f1f982d0a47c65899af3c5a7450b7098bc65325 "Audited repository commit"
