# Rebuild — agent prompts

One prompt per task for rebuilding the analyzer from scratch, release by release, written for a coding
agent running an open-source model. The plan behind them, with the reasoning and the schedule, is the
doc "ASPICE analyzer — rebuild plan" (tab *Release plan*); task ids here match it.

## How to use

1. **Copy this folder** into the new repository as `docs/rebuild/` before task 0.1. Give the agent the path of
   this repository as `OLD_REPO` (read-only reference).
2. **One task per session.** Give the agent [PREAMBLE.md](PREAMBLE.md) and one task file. The preamble tells it to
   read [GROUND_RULES.md](GROUND_RULES.md) and the task's Context files first.
3. **Order:** follow the table below. A task's *Depends on* line names what must be merged first; tasks without a
   dependency between them can run in parallel sessions.
4. **Merge only on evidence:** the agent's report shows every passing criterion as PASS with the command and its
   output, and a human re-runs the Checks (PREAMBLE section 7) before merging.
5. **A question is not a failure.** When the agent stops and asks, answer by adding the answer to the task file,
   then start a new session.
6. **Release gate:** after the last task of a release, deploy to staging, run the release's gate check (in the
   plan), demo it, and turn findings into tasks for the next release.

## Tasks

| Release | Tasks |
|---|---|
| Rule-book track (beside R0–R1) | [T.1](prompts/T/01-swe3-rule-book.md) SWE.3 rule book · [T.2](prompts/T/02-swe4-ut-rules.md) SWE.4 and UT rules · [T.3](prompts/T/03-identity-spec.md) identity spec · [T.4](prompts/T/04-sample-project.md) sample project · [T.5](prompts/T/05-golden-expectations.md) golden expectations · [T.6](prompts/T/06-test-inventory.md) test inventory |
| R0 Walking skeleton | [0.1](prompts/R0/01-repository-and-ci.md) repository and CI · [0.2](prompts/R0/02-config-loader.md) config · [0.3](prompts/R0/03-database-and-setup.md) database and setup · [0.4](prompts/R0/04-images-and-compose.md) images · [0.5](prompts/R0/05-deploy-pipeline.md) deploy pipeline · [0.6](prompts/R0/06-accounts.md) accounts · [0.7](prompts/R0/07-project-from-local-folder.md) project from folder · [0.8](prompts/R0/08-job-runner-v0.md) runner v0 · [0.9](prompts/R0/09-parse-v0.md) parse v0 · [0.10](prompts/R0/10-api-v0.md) API v0 · [0.11](prompts/R0/11-web-app-v0.md) web app v0 · [0.12](prompts/R0/12-cli-v0.md) CLI v0 |
| R1 First SWE.3, no LLM | [1.1](prompts/R1/01-per-core-inputs.md) per-core inputs · [1.2](prompts/R1/02-input-checks-and-doctor.md) checks and doctor · [1.3](prompts/R1/03-toolchain-in-containers.md) toolchain · [1.4](prompts/R1/04-result-store.md) result store · [1.5](prompts/R1/05-runner-v1.md) runner v1 · [1.6](prompts/R1/06-parallel-parse.md) parallel parse · [1.7](prompts/R1/07-derive.md) derive · [1.8](prompts/R1/08-tables-and-diagrams.md) tables and diagrams · [1.9](prompts/R1/09-flowcharts-from-code.md) flowcharts · [1.10](prompts/R1/10-mermaid-picture-service.md) Mermaid · [1.11](prompts/R1/11-word-export.md) Word export · [1.12](prompts/R1/12-document-checks-in-ci.md) document checks · [1.13](prompts/R1/13-documents-in-the-app.md) documents in the app |
| R2 LLM texts linked to code | [2.1](prompts/R2/01-llm-client.md) LLM client · [2.2](prompts/R2/02-llm-broker.md) broker · [2.3](prompts/R2/03-llm-cache-stats.md) cache and stats · [2.4](prompts/R2/04-prompt-registry.md) prompts · [2.5](prompts/R2/05-text-slots-and-anchors.md) slots and anchors · [2.6](prompts/R2/06-function-texts.md) function texts · [2.7](prompts/R2/07-unit-struct-global-texts.md) unit, struct, global texts · [2.8](prompts/R2/08-flowchart-labels.md) flowchart labels · [2.9](prompts/R2/09-behaviour-diagrams.md) behaviour diagrams · [2.10](prompts/R2/10-narrow-scope-accuracy.md) narrow scope · [2.11](prompts/R2/11-text-and-code-view.md) text and code view · [2.12](prompts/R2/12-performance-gate.md) performance gate |
| R3 SWE.4 and UT | [3.1](prompts/R3/01-swe4-test-specs.md) test specs · [3.2](prompts/R3/02-swe4-exporter.md) exporter · [3.3](prompts/R3/03-ut-export.md) UT export · [3.4](prompts/R3/04-swe4-ut-in-the-app.md) in the app |
| R4 Review & update | [4.1](prompts/R4/01-slot-catalogue.md) catalogue · [4.2](prompts/R4/02-override-service.md) overrides · [4.3](prompts/R4/03-dependents-and-rewrite.md) rewrite · [4.4](prompts/R4/04-flowchart-label-edits.md) label edits · [4.5](prompts/R4/05-swe4-ut-rederive.md) SWE.4 re-derive · [4.6](prompts/R4/06-out-of-date-and-update-file.md) out of date · [4.7](prompts/R4/07-review-api.md) review API · [4.8](prompts/R4/08-edit-mode.md) edit mode · [4.9](prompts/R4/09-review-sheet-and-triage.md) review sheet |
| R5 Git, versions, incremental | [5.1](prompts/R5/01-git-repositories.md) Git · [5.2](prompts/R5/02-onboarding-wizard.md) wizard · [5.3](prompts/R5/03-versions.md) versions · [5.4](prompts/R5/04-staged-generation.md) staged generation · [5.5](prompts/R5/05-run-control.md) run control · [5.6](prompts/R5/06-baseline-and-impact.md) impact · [5.7](prompts/R5/07-carry-forward-and-orphans.md) carry forward · [5.8](prompts/R5/08-incremental-equivalence.md) equivalence · [5.9](prompts/R5/09-compare-and-overview.md) compare and overview |
| R6 Team, approval, logs | [6.1](prompts/R6/01-roles-and-invites.md) roles · [6.2](prompts/R6/02-review-workflow.md) workflow · [6.3](prompts/R6/03-review-and-team-screens.md) screens · [6.4](prompts/R6/04-notifications.md) notifications · [6.5](prompts/R6/05-live-logs.md) live logs |
| R7 Hardening and pilot | [7.1](prompts/R7/01-offline-bundle.md) offline bundle · [7.2](prompts/R7/02-windows-native-install.md) Windows · [7.3](prompts/R7/03-scaling.md) scaling · [7.4](prompts/R7/04-storage-and-backup.md) storage and backup · [7.5](prompts/R7/05-observability.md) observability · [7.6](prompts/R7/06-accessibility-audit.md) accessibility · [7.7](prompts/R7/07-guides.md) guides · [7.8](prompts/R7/08-pilot.md) pilot |

## Every task file has the same shape

Release, dependencies, the plan's task ids it covers, estimate · **Goal** · **Context — read first** · **Files** ·
**Steps** · **Do not** · **Passing criteria** (commands with the result expected; the agent runs and reports each).
