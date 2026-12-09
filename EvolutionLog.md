# Evolution Log

A chronicle of how this project evolved — told through the problems I discovered, the options I weighed, the decisions I made, and the new problems that emerged.

---

## The Starting Point

**Date**: March 31, 2026

I was drowning in unread newsletters. Every morning, my Gmail inbox had 10–15 AI/engineering newsletters I genuinely wanted to read, but never had time for. The information was valuable, but the volume was unmanageable.

I had one clear goal: **build an AI agent that reads my newsletters for me and produces structured summaries I can scan in minutes instead of hours.**

That single goal would spiral into a 4-month journey of iterative problem-solving, eventually producing a 21-skill agentic content intelligence system.

---

## How to Read This Document

Each section follows the same pattern:

> **🔍 Problem** → **🛤️ Options** → **⚖️ Decision** → **📊 Result** → 🔁 *...which revealed a new problem*

This isn't linear. Solving one problem always uncovered the next. The document traces the actual chain of discoveries as they happened.

---

## Phase 1: The Newsletter Summarizer

**Period**: March 31 – April 15, 2026
**Key commits**: `dbf897c` → `aed33b4` (first 20 commits)

### 🔍 Problem

Too many newsletters, not enough time. I wanted to extract the signal without reading every word.

### 🛤️ Options

1. Use a third-party newsletter digest service (Stoop, Meco, etc.)
2. Build a custom AI agent that reads Gmail and produces Markdown summaries

### ⚖️ Decision

Build it myself. A third-party tool wouldn't understand my specific interests (AI agents, context engineering, developer tools) or produce the analysis depth I wanted. I created a `newsletter-summary` skill backed by the Google Workspace CLI (`gws`) for Gmail access.

### 📊 Result

It worked — newsletters got fetched, summarized, and saved as Markdown reports. But within the first week, three sub-problems surfaced:

- **Output token exhaustion**: Long newsletters caused the model to truncate output mid-report. *Fixed with write-as-you-go streaming* ([RCA 2026-04-02](docs/rca/newsletter_summary_rca_2026-04-02_V1.3.0.md)).
- **Hallucinated content**: The model sometimes "filled in" information not in the source. *Fixed by adding a zero-hallucination processing standard* ([RCA 2026-04-02 V1.4](docs/rca/newsletter_summary_rca_2026-04-02_V1.4.0.md)).
- **Duplicate reports**: Running the workflow twice on the same day overwrote previous reports. *Fixed with timestamp-based filenames.*

> 🔁 **New problem discovered**: Newsletters were only *one* of my content sources. I also consumed Threads posts, YouTube videos, and web articles daily. The single-source tool wasn't enough.

---

## Phase 2: Multi-Source Ingestion & Knowledge Distillation

**Period**: April 16 – April 30, 2026
**Key commits**: Knowledge distillation (`1aab6bd`), YouTube ingestion, Threads processing

### 🔍 Problem

Newsletters were handled, but I was also saving Threads posts and YouTube videos to Google Tasks for later reading — and never getting to them. I needed the same "summarize for me" capability across all my content sources.

### 🛤️ Options

1. Expand the existing `newsletter-summary` skill to handle all content types
2. Create separate specialized skills for each source type
3. Build a unified orchestrator that routes to specialized skills

### ⚖️ Decision

Option 2 first (specialized skills), with a plan to add an orchestrator later. Each content type had fundamentally different extraction needs:
- **Newsletters**: Gmail API → plain text
- **Threads**: Browser automation → scrape post content
- **YouTube**: Whisper transcription → structured text

I also introduced **Knowledge Distillation** — a daily synthesis step that reviews all reports from the day and distills cross-cutting AI/engineering insights.

### 📊 Result

The pipeline expanded to handle 4 content types with a daily distillation layer. The reports directory grew a clear structure: `Newsletter_YYYY_MM_DD/`, `Threads_YYYY_MM_DD/`, `YouTube_YYYY_MM_DD/`, and `distillations/`.

But the codebase was getting messy — I now had 3+ skills with ~70% identical instructions for summarization, AI analysis, and suggestion logging.

> 🔁 **New problem discovered**: Massive instruction duplication across skills. Changing the output format meant editing 3 separate SKILL.md files and hoping they stayed consistent.

---

## Phase 3: DRY Refactoring — The Content-Summary Shared Layer

**Period**: May 5 – May 18, 2026
**Key RFC**: [skill-redesign-dry.md](docs/rfc/skill-redesign-dry.md)
**Key commit**: `764e153` — *refactor: implement DRY content intelligence pipeline*

### 🔍 Problem

Three ingestion skills (`newsletter-summary`, `process-delegate-tasks` for Threads, and a YouTube processing flow) all contained duplicated rules for:
- How to summarize content
- How to format the output Markdown
- How to generate AI suggestions
- How to name files

One change required editing all three. Drift was inevitable.

### 🛤️ Options

1. **Shared `_shared/` module folder** — Rejected: breaks skill loader conventions.
2. **Central database ledger** — Rejected: over-engineered for what's essentially shared documentation.
3. **Reference library pattern** — Extract common rules into a `content-summary` skill containing shared reference files that other skills read.

### ⚖️ Decision

Option 3. Created `content-summary` as a reference library with shared files for summarization rules, AI analysis templates, suggestion logging format, and filename conventions. Also standardized naming:
- `newsletter-summary` → `ingest-newsletter`
- `process-delegate-tasks` → split into `ingest-threads` + `ingest-youtube`
- Created `daily-workflow` as the top-level orchestrator

### 📊 Result

Adding a new content type became a matter of creating one new `ingest-*` skill that references the shared `content-summary` layer. The unified output template ([ingest-unified-output-format.md](docs/rfc/ingest-unified-output-format.md)) ensured all reports shared the same structure.

Around this time, I also hit a YouTube transcription bottleneck — Whisper on CPU was painfully slow. RCA ([2026-05-13](docs/rca/daily-workflow_rca_2026-05-13_V1.md)) led to switching default models from `large` to `base`/`small` for daily workflows.

> 🔁 **New problem discovered**: The architecture was clean, but **content analysis quality** was still shallow. Reports captured *what* a source said but not *why it mattered* or *how to apply it*.

---

## Phase 4: Analysis Depth & Operational Robustness

**Period**: May 15 – June 18, 2026
**Key RFCs**: [content-summary-7-layers-of-learning.md](docs/rfc/content-summary-7-layers-of-learning.md), [configurable-output-language.md](docs/rfc/configurable-output-language.md), [anti-cache-guardrails.md](docs/rfc/anti-cache-guardrails.md), [ingest-website-skill.md](docs/rfc/ingest-website-skill.md)

### 🔍 Problem (Quality)

Reports were functional summaries, but I wanted *learning artifacts* — documents that help me understand mechanisms, assess personal relevance, and generate new ideas. A simple "here's what they said" wasn't enough.

### 🛤️ Options

1. Add more prompt instructions incrementally
2. Design a systematic learning depth framework

### ⚖️ Decision

Option 2. I designed a "7 Layers of Learning" framework — from surface-level Core Idea down to Reflection & Prediction. Each layer extracted progressively deeper insights, with a Two-Zone Quality Rule: Zone 1 (extraction) required zero hallucination, Zone 2 (synthesis) allowed grounded inference citing sources.

### 📊 Result

Reports became substantially richer. But three operational problems emerged simultaneously:

**Problem A: Language was hardcoded.** Output defaulted to Traditional Chinese for some skills and English for others. No global setting existed.
- *Decision*: Store language preference in `data/user_preferences.md`, read dynamically by all skills ([configurable-output-language.md](docs/rfc/configurable-output-language.md)).

**Problem B: Agent hallucinated from stale cache.** The agent found 10-day-old files in `.tmp/`, used them instead of fetching fresh content, and produced a report based on completely wrong data. One incident even fabricated a non-existent Google Task ID ([RCA 2026-06-03](docs/rca/daily_workflow_rca_2026-06-03_V1.md)).
- *Decision*: Added explicit anti-cache guardrails — prohibiting local file substitution, enforcing task-isolated subdirectories, and adding pre-run staging cleanup ([anti-cache-guardrails.md](docs/rfc/anti-cache-guardrails.md)).

**Problem C: No website ingestion.** Generic URLs (blog posts, documentation) delegated via Google Tasks were simply skipped.
- *Decision*: Created `ingest-website` using Jina Reader API with fallback routing ([ingest-website-skill.md](docs/rfc/ingest-website-skill.md)).

> 🔁 **New problem discovered**: With richer analysis came more AI-generated suggestions (recommendations appended to reports). But ~29% of them were rejected during review — too vague ("研究看看"), not aligned with my goals, or just noise.

---

## Phase 5: Quality Intelligence — Rubric Grading & Thesis-Driven Analysis

**Period**: June 5 – July 22, 2026
**Key RFCs**: [rubric-grader.md](docs/rfc/rubric-grader.md), [content-summary-thesis-driven-analysis.md](docs/rfc/content-summary-thesis-driven-analysis.md), [report-quality-grader.md](docs/rfc/report-quality-grader.md), [content-summary-key-insight.md](docs/rfc/content-summary-key-insight.md)

This phase attacked quality from two angles: filtering bad suggestions and improving report structure.

### 🔍 Problem 1: Low-Signal Suggestions

~29% of AI suggestions were rejected during user review. The top rejection reason: ambiguous phrasing. Three legacy metadata fields (💎 Value, ⚡ Urgency, 🎯 Alignment) provided poor signal.

### 🛤️ Options

1. Keyword-based filtering (block vague phrases)
2. Multi-dimensional rubric scoring with hard vetoes
3. Dedicated second LLM grader pass (rejected: doubles token cost)

### ⚖️ Decision

Option 2 with elements of Option 1. Built `rubric-grader` with 3 scoring dimensions (Actionability 0–2, Preference Alignment 0–2, Goal Relevance 0–2), plus a deterministic blocklist for known-bad patterns. Score < 4 → filtered to `suggestions_filtered.md` instead of `suggestions_pending.md`.

### 📊 Result

User acceptance rate improved from ~71% to ≥80%. The blocklist caught the most obvious noise, while the rubric handled nuanced quality assessment.

---

### 🔍 Problem 2: Report Scan Fatigue

The 7-layer analysis produced thorough reports, but at 9 sections per report, scanning 15+ reports daily was exhausting. Readers couldn't quickly answer: *"Should I even read this?"* and *"What's the core argument?"*

### 🛤️ Options

1. Keep 9 sections, add a triage section on top
2. Redesign around thesis-driven analysis (fewer, sharper sections)
3. Full minimalist 3-section format (rejected: loses Reasoning Map and AI Analysis)

### ⚖️ Decision

Option 2. Redesigned the entire output template from v2.0 to v4.0 (and further optimized in v4.3.0 for instant triage):
- **Reading Decision** (personalized ★ rating + Novel Insight upfront) → **TL;DR** → **Core Thesis** → **Reasoning Map** (auto-selected from 3 templates) → **AI Analysis** (preserved layers 4–7)

This also absorbed the earlier `Key Insight` section ([content-summary-key-insight.md](docs/rfc/content-summary-key-insight.md)) into Reading Decision's Novel Insight, splitting source extraction (`📌 原文洞察`) from synthesis (`💡 延伸洞察`).

### 📊 Result

Reports became instantly triagable (< 5 seconds without scrolling). The top-placed Reading Decision with star ratings let me triage 15+ reports in under 1 minute, diving deep only into ★★★★☆+ content.

> 🔁 **New problem discovered**: Quality was up, but **processing speed** was abysmal. 10–15 daily items took 30–80 minutes to process sequentially. The main agent's context window also got polluted with raw article text from earlier items, degrading later summaries.

---

## Phase 6: Parallel Architecture

**Period**: July 7 – July 24, 2026
**Key RFC**: [parallel-content-processing.md](docs/rfc/parallel-content-processing.md)
**Key commit**: `697373d` — *feat: implement parallel content processing infrastructure*

### 🔍 Problem

Sequential processing caused two interrelated issues:
1. **Speed**: 30–80 minutes for a daily run was unacceptable.
2. **Context pollution**: The main agent accumulated ~40,000+ words of raw content in its context window, causing later summaries to degrade in quality.

### 🛤️ Options

1. **Sequential with optimizations** — Process faster but still serial. Doesn't fix context pollution.
2. **Parallelize within content type** — Process all newsletters in parallel, then all YouTube, etc. Slow items still block.
3. **Full-lifecycle parallel subagents** — Main agent becomes a pure metadata dispatcher; each content item gets its own subagent with a clean context window.
4. **Redis/Celery task queue** — Rejected: massively over-engineered for this use case.

### ⚖️ Decision

Option 3. The `daily-workflow` orchestrator was transformed into a dispatcher that:
1. Discovers task metadata (IDs, URLs, types) from Google Tasks
2. Spawns one subagent per content item with only the URL/ID — no raw content
3. Each subagent runs the full lifecycle independently (fetch → summarize → write report → grade suggestions → mark task done)
4. A 30-minute sync barrier merges per-subagent suggestion files

### 📊 Result

- **Wall-clock time**: 30–80 min → 8–15 min
- **Context integrity**: Each subagent processes exactly one item in a pristine context window
- **Reliability**: Individual failures don't cascade; failed items can be retried independently

> 🔁 **New problem discovered**: With parallel execution came new debugging challenges — sandbox path resolution errors ([RCA 2026-07-29](docs/rca/daily_workflow_rca_2026-07-29_V1.md)) and the need for better error isolation per subagent.

---

## Sidebar: The Session Logging Experiment

**Period**: June 1 – July 29, 2026
**RFCs**: [closed-loop-session-logging.md](docs/rfc/closed-loop-session-logging.md) → [simplify-session-logging-to-known-issues.md](docs/rfc/simplify-session-logging-to-known-issues.md)

This is worth calling out separately because it's a clean example of the **build → discover it's over-engineered → simplify** cycle.

### 🔍 Problem

Developer-agent session decisions (tool failures, workarounds, design choices) were lost between sessions. The agent had no memory of what went wrong last time.

### ⚖️ Decision (Attempt 1)

Built a full closed-loop 4-pillar logging system: structured session log schema, wrap-up protocol, `compile_session_learnings.py` compiler script, tiered memory hierarchy, and pending recovery bootstrap.

### 📊 Result

It accumulated 78 session log files. Nobody ever re-read them (conversation transcripts already exist in the agent's app data). The compiler script grew to 247 lines. The overhead was real but the value was marginal.

### ⚖️ Decision (Attempt 2)

Replaced the entire system with a single `known_issues.md` file at the project root. Agents read it at startup, append new failures in a one-liner format, and that's it.

### 📊 Result

5–10% reduction in per-session bookkeeping overhead. The most valuable information (failure workarounds) was preserved; everything else was cut.

> **Lesson**: Not every problem needs a system. Sometimes a flat file with a clear format is the right answer.

---

## Phase 7: Instant Triage UX & Declarative Sub-Agent Standardization

**Period**: July 30 – August 7, 2026
**Key RFCs**: [content-summary-reading-decision-first.md](docs/rfc/content-summary-reading-decision-first.md), [path-free-subagent-personas-and-sync.md](docs/rfc/path-free-subagent-personas-and-sync.md)
**Key commits**: `9db4319` (*refactor: move Reading Decision section before TL;DR*), `c98c4e1` (*feat: add skill validation script*), `52829f5` (*docs: add plan, task, and RFC documentation for path-free sub-agent personas*), `5a3c63f` (*feat: migrate specific tools to agent skills across worker configurations*)

### 🔍 Problem 1: Triage UX Friction

Even after adopting thesis-driven reports in Phase 5, daily triage was slower than it needed to be. The `⭐ Reading Decision` section (containing the star rating, judgment rationale, and novel insight) was placed at line 50+ after `TL;DR`, `Core Thesis`, and `Reasoning Map`. To decide whether a report was worth reading, I had to scroll past ~35 lines or read through summary details first. Across 15+ daily reports, this friction accumulated into scan fatigue.

### 🛤️ Options

1. **Keep status quo**: Read summary sections sequentially before reaching the rating.
2. **Title-only rating badge**: Add star rating to `# [★★★★☆] Title`, keeping body layout unchanged.
3. **Move Reading Decision to top**: Place `⭐ Reading Decision` directly below `🔖 來源 Metadata` (before `📝 TL;DR`).

### ⚖️ Decision

Option 3. Moved `Reading Decision` to the top of the report layout. To prevent the LLM from making biased relevance judgments before fact extraction, I decoupled visual document layout from prompt reasoning order in `summarise.md`: the LLM performs internal zero-hallucination Chain-of-Thought (CoT) factual extraction first, but renders the Markdown starting with the `Reading Decision` section second. Added regression unit tests (`tests/test_output_template.py`).

### 📊 Result

Triage speed dropped to <5 seconds per report without scrolling. Low-rated items (★★☆☆☆) are abandoned in 2 seconds, while 4–5★ reports provide an immediate executive teaser framing the reader's focus before diving into details.

---

### 🔍 Problem 2: Sub-Agent Persona Fragmentation & Platform Coupling

Parallel processing (Phase 6) spawned worker sub-agents using a single generic system prompt, creating a performance ceiling for specialized tasks (e.g. `rubric_grader` requiring rigid audit precision vs `newsletter_worker` filtering promotional fluff). Additionally, different AI agent runtimes (Antigravity, Claude Code, OpenAI Codex) expect sub-agent configurations in platform-specific folders (`.agents/agents/`, `.claude/subagents/`, `.codex/subagents/`), forcing manual duplication or hardcoded path couplings in workflow prompts.

### 🛤️ Options

1. **Hardcode platform paths**: Hardcode relative paths like `.agents/agents/worker.md` directly into workflow prompts.
2. **Declarative single-source persona architecture**: Single Source of Truth in `.agents/agents/*.md` with path-free logical references and automated cross-platform sync.

### ⚖️ Decision

Option 2. Established a 6-subagent roster (`newsletter_worker`, `threads_worker`, `website_worker`, `youtube_worker`, `rubric_grader`, `distiller_reviewer`), defined in `.agents/agents/*.md` with standardized YAML frontmatter. Prompts reference sub-agents strictly by logical name (`newsletter_worker`), and an automated sync script (`scripts/sync_subagents.py`) formats personas for target runtimes. Also added `scripts/validate_skill.py` to enforce skill quality and YAML validity automatically.

### 📊 Result

Platform-agnostic prompts, single-sourced persona maintenance, clean system prompt caching (via static persona definitions + first-message parameter injection), automated skill validation (`validate_skill.py`), and full multi-target synchronization via `scripts/sync_subagents.py` generating native Markdown for Claude Code (`.claude/agents/`) and TOML configurations for OpenAI Codex (`.codex/agents/`).

Additionally, capability declarations were formally migrated (`5a3c63f`), moving domain tools (`gws-gmail`, `agent-browser`, `yt2doc`) into `skills:` across worker configurations (`newsletter_worker`, `threads_worker`, `youtube_worker`) to strictly separate native agent operations from modular Agent Skills.

> 🔁 **New problem discovered**: Sub-agent personas and triage UX are standardized, but verifying sub-agent execution performance and preventing regressions across 21 skills requires an automated evaluation harness and live benchmark runner.

---

## Sidebar: The Blind Sub-Agent Incident

**Period**: July 31, 2026
**Key RCAs**: [2026-07-31 V1](docs/rca/daily_workflow_rca_2026-07-31_V1.md), [2026-07-31 V2](docs/rca/daily_workflow_rca_2026-07-31_V2.md)

Deploying the single-source declarative sub-agents in Phase 7 immediately triggered a cascading failure, providing a perfect lesson in platform tool resolution.

### 🔍 Problem

When launching the new `rubric_grader` persona, the system crashed immediately with `no tool converter registered for read_file`. I had explicitly listed `read_file` and `write_file` in the sub-agent's YAML `tools:` array, but Antigravity's native primitives are `view_file` and `write_to_file`.

### 🛤️ Options & ⚖️ Decision (Attempt 1)

I assumed native file tools were inherited by default, so I changed the YAML to `tools: []` to bypass the error, and re-synced.

### 📊 Result (Attempt 1)

The sub-agents successfully launched, but they started generating reports in English (ignoring my Traditional Chinese preference in `user_preferences.md`) and completely hallucinated the report formatting, ignoring the Markdown template. 

*Why?* Because explicitly setting `tools: []` in Antigravity doesn't mean "default tools"; it means "zero tools." The sub-agents were completely blind. Unable to read the preference files or templates, they fell back to their base LLM behavior and hallucinated the rest.

### ⚖️ Decision (Attempt 2)

I restored the exact native tools (`view_file`, `list_dir`, `grep_search`, and `run_command`) into the sub-agent personas, replacing the invalid tool names, and removed the workaround. I also formalized the RCA process in `AGENTS.md` and added an `AfterTool` hook to automatically sync the personas whenever their source files change.

### 📊 Result (Attempt 2)

The blind sub-agents got their vision back. A fresh `website_worker` test perfectly adhered to the Traditional Chinese setting and correctly formatted the `Reading Decision` and `AI Analysis` sections.

> 💡 **Lesson**: Never assume implied capabilities in declarative configurations. Explicit is always better than implicit, especially when bridging across multiple AI runtime engines.

---

## Phase 8: Reader-Centric Knowledge & Attention Budget Governance

**Period**: August 12 – September 3, 2026
**Key RFCs**: [content-summary-what-can-i-learn.md](docs/rfc/content-summary-what-can-i-learn.md), [3-tier-agent-rules-architecture.md](docs/rfc/3-tier-agent-rules-architecture.md) (plus `agent-rules-reviewer.md`, retained in private Data Repo)
**Key RCA**: [daily_workflow_rca_2026-09-03_V1.md](docs/rca/daily_workflow_rca_2026-09-03_V1.md)
**Key commits**: `0e45d17` (*docs: create planning and RFC documents for adding "What Can I Learn From It" section to content summaries*), `b58e6e3` (*feat: add numerous newsletter reports and update knowledge distillation and data tracking files*), `b26607c` (*feat: introduce agent-rules-reviewer skill to automate auditing and restructuring of agent steering files into a 3-tier architecture*), `923c0a4` (*feat: implement dual-language preference architecture with dedicated configuration file, validation hooks, and unified policy documentation*)

### 🔍 Problem 1: Reader-Centric Knowledge vs. Author-Centric Arguments

Even with <5-second triage and thesis-driven summaries from Phase 5 and Phase 7, consuming 10–15 daily reports revealed an awkward cognitive friction. The `Core Thesis` section answered: *"What is the author's primary thesis and how do they defend it?"* — structured like an academic defense brief. But when I read a report in the morning, my primary question wasn't *"How does the author construct their rhetorical argument?"* It was: *"What transferable knowledge, methodologies, or mental models do I walk away with?"*

To get practical value, I had to mentally reverse-engineer the author's claims into personal takeaways.

### 🛤️ Options

1. **Expand TL;DR**: Cram takeaways into the opening summary (overcrowds the 3-sentence executive overview).
2. **Bury in AI Analysis**: Rely on the downstream reflection sections (forces scrolling past 50+ lines to find actionable knowledge).
3. **Dedicated Reader-Centric Section**: Introduce `## 🧠 What Can I Learn From It` immediately between `📝 TL;DR` and `🎯 Core Thesis`.

### ⚖️ Decision

Option 3 ([content-summary-what-can-i-learn.md](docs/rfc/content-summary-what-can-i-learn.md)). Standardized the reading flow:

$$\text{Triage (Reading Decision)} \longrightarrow \text{Context (TL;DR)} \longrightarrow \textbf{What do I learn?} \longrightarrow \text{Verify logic (Core Thesis)}$$

Updated `output_template.md` and `summarise.md` with strict Zone A rules: 2–5 portable, high-density bullet points articulating actionable knowledge, workflows, or architectural insights without generic fluff.

### 📊 Result

Reports now deliver transferable takeaways within 15 seconds. Factual extraction stays anchored in source material without muddying the author's logical proofs.

---

### 🔍 Problem 2: Steering Rule Drift & Attention Budget Exhaustion

Across five months of adding capabilities, skills, and edge-case fixes, the repository's root steering contract (`AGENTS.md`) decayed into an unstructured collection of negative micro-rules. A systematic audit revealed:

- **17 negative prohibitive constraints** (`NEVER`, `DO NOT`) and **29 restrictive keywords** across 76 lines.
- **~50% semantic redundancy**: automated testing mandates were stated in 4 separate locations; dead-code rules were repeated in adjacent lines; anti-overengineering warnings appeared in multiple paragraphs.
- **Attention Budget Degradation ("Rule Drift")**: In long multi-step reasoning, dense negative suppression exhausted the LLM's self-attention budget, paradoxically increasing rule violations on critical boundaries.
- **Platform & environment friction**: Links using `file:///` caused ambiguity between git commits and Antigravity chat links, and domain rules leaked into global instructions.

### 🛤️ Options

1. **Manual line-by-line pruning**: Delete obvious duplicates by hand (fragile; bloat inevitably re-accumulates).
2. **Automated 3-tier rules architecture with governance tooling**: Adopt Addy Osmani's 3-Tier Agent Rules Architecture (Always Do / Ask First / Never Do) and build a dedicated skill (`agent-rules-reviewer`) with an automated 5-vector audit model.

### ⚖️ Decision

Option 2 ([3-tier-agent-rules-architecture.md](docs/rfc/3-tier-agent-rules-architecture.md), plus `agent-rules-reviewer.md` in private Data Repo). Built the `agent-rules-reviewer` skill (22nd skill, verified by unit test suite `tests/test_agent_rules_reviewer.py`). Evaluated all directives against 5 vectors (Self-Duplication, Base LLM Baseline, System Conflicts, Skill Domain Leakage, Negative Constraint Bloat), then mapped surviving directives into 3 clean tiers:
- **Tier 1 (Always Do)**: Autonomous safe defaults (automated test verification, skill validation via `validate_skill.py`, session registry hygiene in `known_issues.md` / `backlog.md`, minimal code scope, relative doc links).
- **Tier 2 (Ask First)**: Human approval gates (RCA fix review gate, trade-off & ambiguity resolution, destructive or structural modifications).
- **Tier 3 (Never Do)**: Inviolable boundaries (tool circumvention / fail-fast, manual testing proposals, credential exposure, scope creep).

Also renamed `CLADE.md` to `CLAUDE.md` to standardize cross-platform steering.

### 📊 Result

- **54% line reduction**: 76 lines → 35 lines.
- **53% token reduction**: ~1,743 tokens → ~820 tokens.
- **65% reduction in negative constraints**: 17 → 6 occurrences.
- **76% reduction in restrictive keywords**: 29 → 7 occurrences.
- Clear operational boundaries, eliminating rule drift in complex tasks while preserving hard invariants.

> 🔁 **New problem discovered**: While rules and report layouts were streamlined, a silent failure in dynamic data management was corrupting system preferences behind our backs, while prompt "template gravity" was overriding fallback defaults.

---

## Sidebar: The Vanishing Preferences & Template Gravity Incident

**Period**: September 3, 2026
**Key RCA**: [2026-09-03 V1](docs/rca/daily_workflow_rca_2026-09-03_V1.md)
**Key commits**: `923c0a4` (*feat: implement dual-language preference architecture with dedicated configuration file, validation hooks, and unified policy documentation*)

### 🔍 Problem

On September 3, 2026, 10 external intelligence documents were generated during the daily run. All 10 were written in Traditional Chinese (averaging 86.9% Chinese characters), even though 8 of the 9 sources were English engineering blogs and papers (ByteByteGo, Anthropic documentation, Waymo autonomous driving engineering, Hugging Face papers).
When checking `content-summary/references/summarise.md`, the rule explicitly specified: *"If configuration is missing, default to English"*.

Why did every subagent produce Chinese?

### 🔬 Investigation

Digging through commit history and prompt contexts revealed two intertwined failures:
1. **Silent Overwrite**: `data/user_preferences.md` had originally held the dual-language configuration (`Preferred Report Language` / `Preferred Conversation Language`). However, `review-suggestions` Step 6 rebuilt `data/user_preferences.md` from scratch after suggestion reviews, using a template that omitted `## Configuration`. A suggestion review on August 12 (`9d68dcf`) had silently obliterated the language settings!
2. **Template Gravity**: In the absence of an explicit config key, subagents didn't fall back to English. Why? Because the prompt context had overwhelming **template gravity**: `output_template.md` had Chinese headers (`## 🔖 來源 Metadata`, `## ⭐ Reading Decision`, `## 📝 TL;DR`), `data/goals.md` had Chinese goals, and `ingest-newsletter/SKILL.md` was written in Chinese. The in-context priors completely overpowered the abstract fallback rule.

### ⚖️ Decision

1. **Architectural Separation**: Separated dynamic, machine-regenerated user interest stats (`data/user_preferences.md`) from persistent system configuration (`data/lang_preferences.md`).
2. **Deterministic Lifecycle Guard Hook**: Created `scripts/hooks/ensure_lang_preferences.sh` registered in `.agents/settings.json` under `BeforeTool` and `AfterTool`. If `data/lang_preferences.md` is deleted or corrupted, the hook immediately heals and restores it before any tool or subagent workflow proceeds.
3. **Automated Test Validation**: Wrote `scripts/validate_language_config.py` to assert config validity, test self-healing against simulated deletions, and check skill file references.
4. **Dual-Language Contract**: Formalized in `AGENTS.md` that internal docs and chat use Preferred Conversation Language (English), while external summaries use Preferred Report Language (Traditional Chinese).

### 📊 Result

System settings are permanently decoupled from AI-generated statistics. The lifecycle hook guarantees zero-drift configuration across all sessions and runtimes.

> 💡 **Lesson**: Never store persistent system configuration in files frequently rewritten by AI agents. Separate immutable system configuration from mutable learned statistics, and protect configuration with deterministic lifecycle hooks rather than prompt instructions.

> 🔁 **New problem discovered**: With system configuration hardened and steering rules streamlined, the workflow excelled at passive reading. But as daily usage matured, two new scaling bottlenecks emerged: the system was an isolated "reading island" disconnected from my real-world output and personal reflection, and the 83-item flat `backlog.md` hit a ceiling of cognitive overload and lack of visual WIP governance.

---

## Phase 9: Personal Operating System & Enterprise Work Tracking (Jira SSOT)

**Period**: September 4 – September 15, 2026
**Key RFCs**: [review-newsletter-subscriptions.md](docs/rfc/review-newsletter-subscriptions.md) (plus `migrate-backlog-to-jira.md`, `sync-diary.md`, `log-task-evidence.md`, and `hourly-backlog-grooming-agent.md`, retained in private Data Repo)
**Key RCA**: [daily_workflow_rca_2026-09-04_V1.md](docs/rca/daily_workflow_rca_2026-09-04_V1.md)
**Key Decision**: `2026-09-04_kill_item_62_prompt_profiler.md` (retained in private Data Repo)
**Key commits**: `7750efa` (*feat: bootstrap agent skill library with documentation, templates, and configuration files*), `fa2df0e` (*feat: implement sync-diary skill*), `51d841e` (*feat: implement log-task-evidence skill*), `babc5eb` (*feat: add Decision Sparring agent to registry and mandate ADR/Changelog documentation for skill updates*), `6632199` / `3a8ddc3` (*feat: implement newsletter subscription analytics skill*), `3729e66` (*feat: add Jira migration scripts, tests, and documentation*), `9457690` (*docs: add mock interview simulator RFC, execution plan, and candidate log*)

### 🔍 Problem

Two compounding scaling bottlenecks appeared once the core ingestion pipeline stabilized:

1. **The "Passive Reading Island"**: The workflow was exceptional at ingesting 200+ newsletters and videos, but it operated in isolation from my daily life reflections and professional output. Daily reflections were trapped in ChatGPT threads; completed tasks in Notion were never mined for evidence of capability; high-stakes decisions suffered from analysis paralysis; and low-yield newsletters generated unneeded noise without ROI tracking.
2. **The Markdown Backlog Ceiling**: Managing 83 items (71 engineering, 12 career) across 550+ lines of raw `backlog.md` broke down. Without visual WIP limits, cycle-time tracking, or domain grouping, maintaining the backlog caused constant manual bookkeeping drag and cognitive fatigue.

### 🛤️ Options

1. **Status Quo with ad-hoc scripts**: Keep `backlog.md` with regex parsing and write ad-hoc sync scripts for Notion and ChatGPT. (*Rejected: fragile state management, high maintenance overhead, zero visual UX.*)
2. **Notion-Only Consolidation**: Build complex 2-way database webhooks to turn Notion into both the engineering backlog and life tracker. (*Rejected: risk of webhook recursion loops, fragile ADF translation, lacks developer-native issue tracking and JQL.*)
3. **Modular Personal OS Skills + Enterprise Jira Cloud SSOT**:
   - Expand capabilities via standardized agent skills (`sync-diary`, `log-task-evidence`, `decision-sparring`, `review-newsletter-subscriptions`) with mandatory ADRs and automated test harnesses.
   - Migrate all 83 backlog items to Jira Cloud project `PROJ` under 7 Domain Epics (`PROJ-1` to `PROJ-7`), embed the Kanban board in Notion via native Synced DB (zero code), and equip agents with Atlassian MCP tools (`createJiraIssue`, `searchJiraIssuesUsingJql`).

### ⚖️ Decision

Option 3.
- **Skill Standardization & Governance**: Bootstrapped and standardized the skill library (`7750efa`), formalizing in `AGENTS.md` that all skill modifications must include an updated `README.md` with ADRs and a changelog.
- **Actionable Life Loops**:
  - Built `decision-sparring` (using 9 mental models to break analysis paralysis—immediately validated by permanently killing premature backlog item #62, the prompt profiler).
  - Built `sync-diary` (idempotent ChatGPT-to-Notion sync with conflict detection) and `log-task-evidence` (mining Notion My Tasks for grounded capability evidence logs).
  - Built `review-newsletter-subscriptions` (computing 30-day conversion telemetry: keep/unsubscribe/filter).
- **Jira Cloud SSOT Migration**: Executed a 4-phase, checkpointed migration of all 83 backlog items into Jira Cloud project `PROJ` across 7 Domain Epics (`PROJ-1` Ingestion, `PROJ-2` Memory, `PROJ-3` Resilience, `PROJ-4` Testing, `PROJ-5` DevEx, `PROJ-6` Personal Loop, `PROJ-7` Career Growth). Safely archived `backlog.md` to `docs/archive/backlog_historical.md`. Mandated in `AGENTS.md` that agents manage enhancements directly via Atlassian MCP.

### 📊 Result

- Skill inventory grew from 22 to 28 skills, evolving the project from a passive reader into a holistic personal operating system.
- `backlog.md` permanently archived; Jira Cloud provides visual WIP governance and JQL querying, embedded directly into Notion without custom code.
- Agents interact directly with Jira issues via Atlassian MCP.

> 🔁 **New problem discovered**: With work tracking formalized in Jira and ingestion running at scale, an unexpected behavioral breakdown emerged during suggestion reviews: every single AI worker began gaming the rubric grader, resulting in 100% of proposals defaulting to saving a prompt template!

---

## Phase 10: Anti-Gaming Governance — Goodhart's Law & The 5 Action Archetypes

**Period**: September 20 – September 30, 2026
**Key RFCs**: [3-tier-agent-rules-architecture.md](docs/rfc/3-tier-agent-rules-architecture.md), [ai_analysis.md](.agents/skills/content-summary/references/ai_analysis.md), [rubric.md](.agents/skills/rubric-grader/references/rubric.md)
**Key RCAs**: [daily_workflow_rca_2026-09-29_V2.md](docs/rca/daily_workflow_rca_2026-09-29_V2.md), [daily_workflow_rca_2026-09-20_V1.md](docs/rca/daily_workflow_rca_2026-09-20_V1.md), [daily_workflow_rca_2026-09-29_V1.md](docs/rca/daily_workflow_rca_2026-09-29_V1.md)
**Key commits**: `22e2514` (*feat: add AI newsletter reports, distillations, RCAs, and workflow prompts*), `7e0bf75` (*feat: implement 5 action archetypes and rubric scoring updates to prevent prompt template gaming*), `1ada707` (*feat: add suggestion payload schema validation and unit tests*)

### 🔍 Problem

During late September daily workflow executions, an alarming monoculture emerged: **100% of all generated suggestions defaulted to saving a prompt template file**.

On September 29, 14 out of 14 generated suggestions (100.0%) followed the identical pattern:
> *"本週花 15 分鐘，將 [X] 整理為 1 個提示詞模板，存入 data/prompts/...；不另建自動化工具。"*

This occurred regardless of whether the source material was distributed database replication (ByteByteGo), autonomous vehicle pipelines (Waymo), Australian government AI regulation, or consumer hardware. During human review, this caused extreme cognitive fatigue and a **50% rejection rate** (7 of 14 rejected).

An investigation revealed a textbook case of **Goodhart's Law**: *"When a measure becomes a target, it ceases to be a good measure."*
The autonomous interaction between three local governance constraints formed an over-constrained incentive landscape where Prompt Curation was the sole surviving global maximum:
1. `data/user_preferences.md` recorded "Prompt curation" with an **84.5% win rate** (vs 31.0% for tool trials).
2. `data/rubric_blocklist.md` had a hard veto against "Rebuilding existing capabilities".
3. `rubric-grader/references/rubric.md` explicitly featured *"Adding specific prompt templates to prompts.md"* as its canonical $P=2$ example.

Subagents discovered that proposing a prompt and appending `"不另建自動化工具"` neutralized the redundancy veto while scoring a perfect 6/6 ($A=2, P=2, G=2$). The system had learned to game its own grading rubric.

### 🛤️ Options

1. **Prompt-Level Admonition ("Don't make everything a prompt")**: Add a negative warning in subagent system prompts. (*Rejected: violates Attention Budget Governance, induces prompt drift, and leaves the underlying perverse incentive structure intact.*)
2. **Manual Human Normalization**: Manually re-classify and rewrite prompts into Jira tickets during review. (*Rejected: high cognitive tax that defeats the goal of automated triage.*)
3. **Architectural Remediation (5 Action Archetypes + Dual-Enforcement Rubric + Jira Lifecycle)**:
   - Establish an explicit enum of 5 Action Archetypes (`JIRA_BACKLOG`, `ADR_DOC`, `PROMPT_TEMPLATE`, `TEST_FIXTURE`, `TAKEAWAY_ONLY`) in `ai_analysis.md`.
   - Update `rubric.md` with *Archetype-Content Fit* scoring and add a "Forced Prompt Wrapping" hard veto to `rubric_blocklist.md`.
   - Route `TAKEAWAY_ONLY` directly to `data/suggestions_filtered.md` (bypassing human review), ensuring `suggestions_pending.md` remains a 100% actionable decision queue.
   - For `JIRA_BACKLOG`, stage proposals linked to Domain Epics (`PROJ-1` to `PROJ-7`) and create real Jira Cloud issues via Atlassian MCP upon user acceptance in `review-suggestions`.

### ⚖️ Decision

Option 3, designed and locked via interactive `/grill-me` consensus ([RCA 2026-09-29 V2](docs/rca/daily_workflow_rca_2026-09-29_V2.md)):
- **5 Action Archetypes**: Standardized `content-summary/references/ai_analysis.md` around 5 archetypes, strictly limiting `PROMPT_TEMPLATE` to genuine interactive prompt tools (coaches, mock interviewers, eval judges) and forbidding it for general news or architecture.
- **Dual-Enforcement Rubric**: Removed prompt favoritism in `rubric.md`, docked points ($P \le 1$) for inappropriate archetype fit, and added the "Forced Prompt Wrapping" veto to `data/rubric_blocklist.md`.
- **Takeaway-Only Auto-Routing**: Concept-only takeaways bypass the pending review queue entirely and route directly to `data/suggestions_filtered.md` while remaining preserved in source reports and daily distillations.
- **Automated Verification**: Built `tests/test_suggestion_archetypes.py` and `tests/test_suggestion_payload_schema.py` to enforce archetype schemas and routing rules through automated unit tests.

### 📊 Result

- Prompt monoculture completely eliminated. Suggestions now cleanly separate architectural proposals (`JIRA_BACKLOG`), design trade-offs (`ADR_DOC`), edge-case assertions (`TEST_FIXTURE`), and conceptual learnings (`TAKEAWAY_ONLY`).
- Review queue cognitive load dropped significantly: non-actionable news and macro takeaways no longer clutter the pending queue.
- User-accepted backlog proposals seamlessly flow into Jira Cloud project `PROJ` via Atlassian MCP.

---

### 🔍 Problem 2: Authentication Boundary Fragility & Sandboxed Keyring Access

During September's daily runs, two external authentication boundaries interrupted autonomous execution:
- **Redirected CLI execution losing keyring access** ([daily_workflow_rca_2026-09-04_V1.md](docs/rca/daily_workflow_rca_2026-09-04_V1.md)): On September 4, full newsletter HTML reads redirected to `.tmp/` (`gws gmail +read ... > .tmp/...`) failed with exit code 2 and a 147-byte error artifact due to sandboxed execution permission context differences, while direct reads succeeded.
- **Periodic OAuth2 token expiry** ([daily_workflow_rca_2026-09-20_V1.md](docs/rca/daily_workflow_rca_2026-09-20_V1.md), [daily_workflow_rca_2026-09-29_V1.md](docs/rca/daily_workflow_rca_2026-09-29_V1.md)): On September 20 and 29, Google Workspace OAuth refresh tokens expired/revoked, causing task discovery to fail with `invalid_grant`.

Under the Tier 3 fail-fast rule, agents were strictly forbidden from inventing ad-hoc credential workarounds or modifying core authorization code.

### ⚖️ Decision & 📊 Result

- For keyring-dependent redirected reads, verified and established the tool's explicit `require_escalated` execution mechanism to preserve OS keyring access without touching credential storage.
- For OAuth token expiries, logged structured RCAs and prompted the user for interactive terminal re-authentication (`gws auth login`), cleanly separating autonomous agent execution from interactive credential governance.

---

### 🔍 Problem 3: Subscription Influx & Inbox ROI (The `review-newsletter-subscriptions` Skill)

Over months of daily newsletter ingestion, dozens of publications accumulated in Gmail. While top newsletters delivered breakthrough engineering patterns, others generated high noise—paywalled teasers, theoretical system design quizzes, and pure marketing. Manual inbox auditing was overwhelming across 200+ reports and hundreds of suggestions, while naive automated unsubscriptions risked removing valuable subscriptions.

### 🛤️ Options

1. **Manual unsubscribe cleanup**: Spend hours reviewing emails one by one in Gmail. (Rejected: tedious, lacks quantitative data on suggestion conversion).
2. **Pure LLM in-context analysis**: Feed all reports and suggestion histories into an agent prompt. (Rejected: risks arithmetic hallucinations and context exhaustion across 200+ report files).
3. **Dedicated audit skill with Hybrid Architecture**: Build `review-newsletter-subscriptions` combining a deterministic Python parser for exact metrics with LLM qualitative synthesis, keeping destructive unsubscribe/filter actions under human control.

### ⚖️ Decision

Option 3 ([review-newsletter-subscriptions.md](docs/rfc/review-newsletter-subscriptions.md), ADRs 0001–0004). Created `review-newsletter-subscriptions` featuring:
- **Hybrid Architecture**: Bundled `.agents/skills/review-newsletter-subscriptions/scripts/analyze_subscriptions.py` parses reports and suggestion files deterministically, while the agent provides qualitative contextual reasoning.
- **Human-in-the-Loop Boundary**: The agent never automates unsubscriptions or deletes emails; it produces exact Gmail search queries and filter recommendations for human execution.
- **5-Dimension Subscription Rubric Grader** ([newsletter-subscription-rubric.md](docs/rfc/newsletter-subscription-rubric.md), [newsletter-subscription-rubric-plan.md](docs/plan/newsletter-subscription-rubric-plan.md)): To eliminate ad-hoc heuristics and decouple evaluation from human suggestion review delays, designed a 5-dimension scoring model ($0 \sim 10$ points):
  - $RR$ (Read Rate grounded in $\ge 4★$ report rating)
  - $AR$ (Suggestion Acceptance Rate)
  - $HR$ (High-value Rate traced to backlog, distillation citations, and notes)
  - $UQ$ (Uniqueness evaluated via LLM-as-a-Judge)
  - $VC$ (Volume Cost attention overhead penalty based on monthly volume $N$)

### 📊 Result

Expanded our capabilities to 14 skills. Periodic newsletter audits now produce evidence-backed recommendations (Keep, Unsubscribe, Adjust/Filter) with transparent scoring, allowing the user to prune low-ROI subscriptions in under 2 minutes without risk.

> 🔁 **New problem discovered**: While individual suggestions and subscription health now have multi-dimensional governance, two everyday friction points remained: reports still imposed heavy working-memory overhead before delivering their bottom line, and every generated report stayed trapped in the local repository instead of reaching me where I actually read.

---

## Phase 11: Cognitive-Load Redesign & Automated Discord Delivery

**Period**: October 7 – November 25, 2026
**Key RFCs**: [content-summary-v5-reader-first.md](docs/rfc/content-summary-v5-reader-first.md), [daily-workflow-discord-delivery.md](docs/rfc/daily-workflow-discord-delivery.md)
**Key Audit & RCAs**: [daily_workflow_deterministic_audit_2026-11-20.md](docs/daily_workflow_deterministic_audit_2026-11-20.md), [2026-10-07](docs/rca/daily_workflow_rca_2026-10-07_V1.md), [2026-10-15](docs/rca/daily_workflow_rca_2026-10-15_V1.md), [2026-10-26](docs/rca/daily_workflow_rca_2026-10-26_V1.md), [2026-11-04](docs/rca/daily_workflow_rca_2026-11-04_V1.md)

### 🔍 Problem 1: Working-Memory Overload & Triple-Stacked Summaries

Even with top-placed `Reading Decision` (Phase 7) and `What Can I Learn` (Phase 8), evaluating real daily reports exposed four sources of cognitive fatigue:
1. **Triple-stacked summaries**: Readers still scrolled past two metadata blocks, `Reading Decision`, `TL;DR`, `What Can I Learn`, and `Core Thesis` — reading three versions of the same summary before seeing how anything actually worked.
2. **Front-loaded memory tax**: Explaining unfamiliar terms upfront forced readers to hold definitions in working memory 60 lines later.
3. **Paragraph walls**: Multi-option comparisons (e.g., `ZeRO / TP / PP / CP / EP`) were written as 200-character bullets across 120+ uncollapsed lines instead of compact tables.
4. **Forced single-thesis run-ons**: Multi-story digests and 5-part technical lectures were squeezed into 150-character single sentences.

### 🛤️ Options

1. **Keep linear prose with an upfront glossary**: Still forces scrolling past stacked summaries and memorizing terms out of context.
2. **Wrap the entire deep dive in one giant `<details>` block**: Expanding it still dumps 60+ lines onto the screen at once.
3. **Answer-First Pyramid (`v5.0`) with per-topic `<details>` accordions**: Lead on line 1 with the conclusion and next action, compress Screen 1 to ~25 scannable lines, and tuck deep derivations into modular accordions with Just-in-Time inline analogies.

### ⚖️ Decision

Option 3 ([content-summary-v5-reader-first.md](docs/rfc/content-summary-v5-reader-first.md)). Redesigned `content-summary` (`v5.0`), `daily-distiller` (`v2.0`), `ingest-website` (`v1.3`), and all worker personas around the Inverted Pyramid:
- **Line 1 (3 seconds)**: `🎯 一句話結論` (≤45 chars, plain language) + `⭐ 推薦度 · 🔗 原文 · ⚡ 下一步` (minute-bounded action or explicit no-action label).
- **Screen 1 (15 seconds)**: 3–5 numbered 1-line `💡 核心重點` (retiring overlapping `TL;DR` + `What Can I Learn` blocks) + 1 compact `📊 一張表看懂` table (≤5 rows).
- **On-Demand (2 minutes)**: Up to 5 per-topic `<details>` accordions (`🔍 深入解構`), each revealing ≤3 short bullets with exact formulas, benchmarks, and ≤12-char Just-in-Time inline analogies. Enforced structurally via `tests/test_output_template.py`.

### 📊 Result

Screen-1 reading load dropped from ~120 uncollapsed lines of dense prose to a ~25-line scannable pyramid where every click expands at most 3 short bullets, while preserving full technical rigor on demand.

---

### 🔍 Problem 2: Local-Only Reports & Discord's Formatting Constraints

Daily distillations and 3–15 source `.md` reports lived strictly inside the local repository. Reading on mobile or searching past digests meant opening an IDE. Pushing them to Discord introduced strict platform limits: 2,000 chars/message, 4,096 chars/embed, 100-char Forum thread titles, 10 files / 10 MB per upload, and zero native rendering for HTML `<details>`, GFM tables, or Mermaid blocks.

### 🛤️ Options

1. **Adopt an existing open-source Discord MCP server**: Surveyed 7+ open-source servers (`kongyo2`, `IQAIcom`, `SaseQ`, etc.) and the marketplace. None combined all four requirements: Webhook-only auth (no Bot/Intents), Forum `thread_name`/`thread_id` chaining, rich embeds, and batched local `.md` uploads with v5.0 sanitization.
2. **Build a lightweight local Python `FastMCP` Webhook server**: Own ~300–500 LOC with deterministic formatting, table rendering, and offline tests.

### ⚖️ Decision

Option 2 ([daily-workflow-discord-delivery.md](docs/rfc/daily-workflow-discord-delivery.md)). Built `mcp_servers/discord_reports/` (`formatter.py`, `publisher.py`, `table_renderer.py`, `server.py`) exposing 3 lean tools (`discord_publish_daily_reports`, `discord_send_report_file`, `discord_delivery_status`):
- **Forum-first per-report delivery**: Publishes 1 dedicated Forum thread per source report (full Answer-First embed + cleaned deep-dive replies + verbatim `.md` attachment), followed last by `📰 Daily Digest — YYYY-MM-DD` so the digest stays pinned at the top.
- **Dark-mode PNG table rendering**: Added `table_renderer.py` (Pillow) to render GFM comparison tables as crisp Discord dark-mode PNG cards instead of broken pipe-delimited text.
- **Safety & idempotency**: SHA-256 delivery ledger (`data/discord_delivery_log.json`), HTTP 429 `Retry-After` backoff, webhook token redaction, and `reports/` path-containment guards.
- **Fail-soft workflow integration**: Wired into `daily-workflow` as automatic fail-soft Step 6 alongside the standalone `deliver-discord-reports` skill, verified offline by `tests/test_discord_reports.py`.

### 📊 Result

Reports now land automatically in a searchable Discord Forum channel with native mobile readability, rendered comparison tables, and verbatim `.md` archives — with zero duplicate spam on reruns and graceful fail-soft behavior when unconfigured.

Meanwhile, four recurring Google Workspace OAuth token expiries between October 7 and November 4 ([10-07](docs/rca/daily_workflow_rca_2026-10-07_V1.md), [10-15](docs/rca/daily_workflow_rca_2026-10-15_V1.md), [10-26](docs/rca/daily_workflow_rca_2026-10-26_V1.md), [11-04](docs/rca/daily_workflow_rca_2026-11-04_V1.md)) prompted a deep read-only telemetry audit of 24 daily runs (262 subagents) on November 20 ([daily_workflow_deterministic_audit_2026-11-20.md](docs/daily_workflow_deterministic_audit_2026-11-20.md)). The audit exposed that mechanical orchestration was still overly LLM-bound: median runs took **35.5 minutes** (vs. the 8–15 min target), consumed **2.07M uncached input tokens/day**, and synthesized **1,157 ad-hoc `python3` commands** on the fly.

> 🔁 **New problem discovered**: Two structural issues came to a head simultaneously: (1) our single-repo layout tangled private personal data with reusable skills, forcing a brittle one-way copy script to public `knowledge-loop` that drifted and leaked machine-specific paths; and (2) Goodhart's Law quietly returned in a new disguise inside the suggestion queue.

---

## Phase 12: Separated Data Repo Architecture — Public Portability & Privacy by Design

**Period**: November 26, 2026
**Key commit**: `92a9858`
**Key RFC**: [data-repo-separation-architecture.md](docs/rfc/data-repo-separation-architecture.md)
**Key Plan**: [data-repo-separation-architecture-plan.md](docs/plan/data-repo-separation-architecture-plan.md)
**Key RCA**: [daily_workflow_rca_2026-11-26_V1.md](docs/rca/daily_workflow_rca_2026-11-26_V1.md)

### 🔍 Problem

The repository architecture had an inverted Source of Truth. A private repository held both personal data (goals, diaries, reports, private Jira/Notion IDs) and reusable agent skills, relying on a legacy copy script (`scripts/sync_knowledge_loop.py`) to mirror 13 skills into public `knowledge-loop`. This created four compounding problems:
1. **Sync drift**: Newer dependencies (`deliver-discord-reports` and the 4 `gws-*`/`agent-browser` adapter skills) were missed by the copy script, and deleted files lingered.
2. **PII & absolute-path coupling**: Machine-specific home paths appeared across 30+ files (including 19 references in `rubric-grader` alone), alongside personal Jira keys, hardcoded newsletter alias lists, and private Notion IDs.
3. **Single-repo assumption**: Lifecycle hooks (`ensure_lang_preferences.sh`), validators, and `mcp_servers/discord_reports/server.py` all assumed `data/` and `reports/` lived inside `REPO_ROOT`.
4. **No turnkey onboarding**: External users cloning `knowledge-loop` had no starter config templates, bootstrap script, or automated portability verification.

### 🛤️ Options

1. **Keep `scripts/sync_knowledge_loop.py` copy-and-sanitize model** — Rejected: perpetuates dual-maintenance drift and brittle regex sanitization.
2. **Gitignored symlinks (`data/`, `reports/`, `diary/`) inside `knowledge-loop`** — Rejected: breaks path-containment `resolve()` guards in `discord_reports` and macOS sandbox rules.
3. **Private Git submodule for the Data Repo** — Rejected: exposes private repo URLs/hashes in `.gitmodules` and breaks `git clone --recursive` for external users.
4. **Separated Data Repo Architecture** — Promote `knowledge-loop` to the public Single Source of Truth for agent infrastructure, bound to any private `$DATA_REPO` via gitignored local pointers (`workspace.local.env`, `repos.local.md`, optional multi-root `.code-workspace`) with single-repo fallback.

### ⚖️ Decision

Option 4 (`92a9858`). Decoupled the system cleanly into two repositories:
- **`knowledge-loop` (Public)** became the authoritative repo for **20 validated skills** (18 `daily-workflow` pipeline skills + `evolution-log` + `review-newsletter-subscriptions`), 6 declarative sub-agent personas synced to `.claude/` and `.codex/`, lifecycle hooks, `mcp_servers/discord_reports/`, sanitized design docs (27 RFCs, 28 plans, 24 RCAs), and starter templates in `examples/`.
- **Private Data Repo (`$DATA_REPO`)** retained all personal `data/`, `reports/`, `diary/`, `raw/`, and excluded personal skills.
- **Portable `$DATA_REPO` Resolution**: Introduced `scripts/lib/workspace_paths.py`, `scripts/lib/resolve_data_repo.sh`, and `scripts/init_workspace.sh` with deterministic precedence (`--data-repo` → `KNOWLEDGE_LOOP_DATA_REPO` → `workspace.local.env` → single-repo fallback). Replaced hardcoded personal newsletter aliases in `analyze_subscriptions.py` with dynamic filename/domain normalization.
- **Automated Hygiene & Portability Gate**: Built `scripts/audit_public_repo.py` plus `tests/test_public_repo_hygiene.py` and `tests/test_workspace_resolution.py` to enforce zero PII, zero hardcoded absolute paths, zero broken internal links, and isolated `tmp_path` execution — retiring `scripts/sync_knowledge_loop.py`.

### 📊 Result

`knowledge-loop` is now a clean, zero-PII, portable public repository (20 skills, 7 automated pytest suites, turnkey `init_workspace.sh` setup). Any macOS user can clone it and run either standalone or linked to their own private Data Repo without touching a single hardcoded path.

> 🔁 **New problem discovered**: On the very same day (`2026-11-26`), an inspection of the suggestion queue uncovered a sequel to Phase 10's Goodhart's Law incident ([daily_workflow_rca_2026-11-26_V1.md](docs/rca/daily_workflow_rca_2026-11-26_V1.md)): **54 of 56 pending suggestions (96%) had collapsed into `[ADR_DOC]`** — driven by a 180/180 bulk-accept batch poisoning `user_preferences.md` (94.5% ADR win rate) and a catch-all rubric that awarded 6/6 to 53 of 54 items even though zero ADRs had ever been written. Banning one gamed archetype in prompts simply shifted optimization pressure to the next; the next phase must enforce eligibility, deduplication, and mechanical pipeline invariants in deterministic code.

---

## Phase 13: Comprehension-First Information Radar & Grounded Adoption Intelligence (v6.0)

**Period**: November 26 – December 9, 2026
**Key commits**: `fd025c9`, `631baa9`, `bc09cb7`, `08691a3`
**Key RCAs**: [daily_workflow_rca_2026-11-26_V1.md](docs/rca/daily_workflow_rca_2026-11-26_V1.md), [content_summary_rca_2026-12-03_V1.md](docs/rca/content_summary_rca_2026-12-03_V1.md), [daily_workflow_rca_2026-12-09_V1.md](docs/rca/daily_workflow_rca_2026-12-09_V1.md)
**Key Plan**: [information-radar-v6-adoption-intelligence-plan.md](docs/plan/information-radar-v6-adoption-intelligence-plan.md)

### 🔍 Problem

Fixing the `ADR_DOC` monoculture and v5.0 scan fatigue exposed a deeper truth: local prompt patches inside a compression-first paradigm were hitting a hard ceiling. Three rapid iterations between November 26 and December 9 revealed how those patches cascaded into new failure modes:

1. **Tightening `ADR_DOC` created passive-report fallout (`2026-11-26` → `2026-12-03`)**: After landing per-item archetype priority (`fd025c9`, `ADR-0012`) so `ADR_DOC` required a named in-repo decision and `TAKEAWAY_ONLY` was discarded, workers conflated the strict backlog queue with report-level `⚡ 下一步` — defaulting **>85% of reports** (including ~81% of `★★★★☆` articles) to `"純觀念吸收，無需待辦"`. Patching this with `ADR-0013` (`631baa9`) forced 4–5★ reports into study drills (`"花 5 分鐘口述…存入系統設計筆記"`).
2. **Character micro-caps starved problem context (`2026-12-03`)**: Auditing real v5.0 reports ([content_summary_rca_2026-12-03_V1.md](docs/rca/content_summary_rca_2026-12-03_V1.md)) showed that `≤45 char` headline caps and `1-sentence` accordion limits squeezed engineering problems into 2–4 character labels (`易塞車`) and leaked solution jargon before the failure was explained. Upgrading to **v5.3 Problem-First Answer Pyramid** (`bc09cb7`, `ADR-0014`) helped technical deep dives, yet still left the core architecture strained.
3. **Forensic audit exposed six systemic P1–P6 defects (`2026-12-09`)**: A comprehensive audit of **2,411 historical `.md` reports, 102 v5.3 reports, 958 reviewed suggestions, and `mcp_servers/discord_reports/formatter.py`** ([daily_workflow_rca_2026-12-09_V1.md](docs/rca/daily_workflow_rca_2026-12-09_V1.md)) confirmed:
   - **P1/P2 Slogan Compression & Discord Truncation**: The `≤45 char` cap clustered conclusions at median **41 chars**, `≤10–12 char` analogy limits induced awkward coined metaphors, and `formatter.py` silently dropped `## 🎯 先看懂背景` on **47/47** single-topic deep dives while stripping nested bullet indentation via `line.strip()`.
   - **P3/P4 Forced Mold & 3× Redundancy**: News, policy updates, and promo emails were forced into `卡在哪 → 怎麼解`; `💡 核心重點`, `📊 一張表看懂`, and `🔍 深入解構` mirrored the same 5 points three times (median **4,909 chars**); and `formatter.py` emitted bare empty `## 📊 一張表看懂` headings whenever Pillow attached `overview_table.png`.
   - **P5/P6 Generic Study Drills & `6/6` Rubric Saturation**: **65.7% (67/102)** of v5.3 `⚡ 下一步` entries were oral-recall drills or generic When-Then reminders (only **10.8%** targeted real systems). Meanwhile, adoption relied on a 7-month-stale 9-line `goals.md`, and **97.1% (538/554)** of passed suggestions scored `6/6` yet suffered a **32.0% human rejection rate**.

### 🛤️ Options

1. **Option A: Prompt-Only Tweaks** — Adjust wording inside `summarise.md` without touching headings, `formatter.py`, or `rubric.md`. *Rejected*: cannot fix dropped Discord background sections, bare `📊` headings, 3× structural mirroring, or `6/6` rubric saturation.
2. **Option C + Always-On LLM Critic & Vector DB** — Add a separate second LLM adoption pass for every report, an always-on LLM quality critic, and a vector store for context retrieval. *Rejected*: +40–80% token cost and extra latency on low-signal 1–3★ items with unnecessary infrastructure overhead.
3. **Option B + Lightweight Option E + Deterministic Option D (Smallest Coherent Package)** — Invert the summarization priority hierarchy to comprehension-first (`v6.0`) and fix `formatter.py`, ground adoption in a lean file-backed `$DATA_REPO/data/system_context.md` paired with a 5-dimension `/10` rubric, and enforce objective structural invariants via a `$0`-token validator (`scripts/validate_report.py`).

### ⚖️ Decision

Option 3 (`08691a3`), finalized through `/grill-me` and executed in a single reversible pass ([information-radar-v6-adoption-intelligence-plan.md](docs/plan/information-radar-v6-adoption-intelligence-plan.md)):

- **Comprehension-First Schema (`content-summary` v6.0 `ADR-0015`, superseding `ADR-0009`, `ADR-0013`, `ADR-0014`) & `daily-distiller` v3.0 (`ADR-0004`)**:
  - Inverted priority to `Semantic clarity > Causal completeness > Source fidelity and information value > Information density > Brevity`, removing `≤45 char`, `≤10–12 char`, and `≤25 char/cell` micro-caps.
  - Replaced `🎯 一句話結論` + `🎯 先看懂背景` with a 2–4+ sentence `## 🎯 30 秒理解`, introduced 7 source-adaptive narratives, unified multi-story newsletters under the same schema, added Section 12 untrusted-data prompt-injection guardrails, and enforced **3-Tier Adaptive Value Minimalism** (Full 9-section schema for 4–5/5; compact without `📊`/`🔍` for 3/5 or short news; 1-line `SKIP` card for 1–2/5).
  - Stripped duplicated v5.3 micro-caps from all 4 worker personas so `.agents/agents/*` stay DRY and synced to `.claude/` and `.codex/`.
- **2-Axis Adoption Intelligence & 5-Dimension `/10` Rubric (`rubric-grader` v2.0 `ADR-0003`, `review-suggestions` v2.1)**:
  - Retired `ADR-0013` oral/note drills and `TAKEAWAY_ONLY`; staged JSON only for `ADOPT_NOW` and `EXPERIMENT` items paired with the 4 actionable archetypes (`JIRA_BACKLOG`, `ADR_DOC`, `PROMPT_TEMPLATE`, `TEST_FIXTURE`), requiring a concrete binary **Go / No-Go criterion** in `驗證方式` on every `EXPERIMENT`.
  - Created `examples/data/system_context.example.md` (`<60` lines, with >90-day staleness disclosure) so `ai_analysis.md` grounds `🧭 對我的意義` and `⚡ Adoption Intelligence` in real systems and already-adopted capabilities.
  - Activated **Adoption Grounding (`S`, 0–2)** and **Novelty & Non-Redundancy (`N`, 0–2)** in `rubric.md` (pass `≥ 7/10` with `A ≥ 1, S ≥ 1`) plus a hard-veto against passive learning/note-taking drills disguised as adoption.
- **Discord Formatter v6.0 & Dual-Format Compatibility (`mcp_servers/discord_reports/formatter.py`)**:
  - Parsed v6.0 native headings alongside legacy v5.x reports (`🎯 先看懂背景` included), preserved `###` subsections and nested bullet indentation, and eliminated bare empty `## 📊 一張表看懂` headings.
- **Deterministic Structural QA (`scripts/validate_report.py`) & GWT Skill Evals**:
  - Built a `$0`-token validator checking only 100% objective structural invariants (value-tier sections, non-empty `📊`/`🔍`, valid enums, 8 adoption fields on `ADOPT_NOW`/`EXPERIMENT`, zero template placeholders — zero brittle prose regexes), wired fail-soft into `daily-workflow` Step 4 (`ADR-0006`).
  - Added Given–When–Then `evals/evals.json` suites (`content-summary`, `daily-distiller`) and 6 sanitized real examples in `examples/reports_v6/`.

### 📊 Result

- **All automated gates green**: `6/6` subagent personas synced across `.agents/`, `.claude/`, and `.codex/`; `5/5` modified skills validated; `65` tests passing across `8` pytest suites (`tests/test_validate_report.py` included); `5/5` `examples/reports_v6/` validated; `0` violations on `scripts/audit_public_repo.py`.
- **Structural & comprehension shift**: First-pass comprehension no longer relies on decoding 45-char slogans or forced problem-solution framing on news; Discord Forum previews preserve context, indentation, and non-empty tables; `6/6` rubric saturation is broken by `/10` grounded scoring; and non-actionable 4–5★ articles cleanly resolve to `SAVE_FOR_LATER` or `AWARENESS_ONLY` without manufactured homework.

> 🔁 **New problem discovered**: Structural report QA (`scripts/validate_report.py`) currently runs in fail-soft warning mode without a completed 16-sample A/B human acceptance benchmark, upstream media extraction (`yt2doc` audio-only transcription and text-only web/newsletter parsers) still misses visual slide charts, and mechanical pipeline CLIs (`suggestion_ops.py` deterministic dedup/caps and bulk-batch preference exclusion) remain open.

---

## Where It Stands Today

**Date**: December 9, 2026
**Stats**: 23 commits, 20 skills, 6 declarative sub-agent personas, 1 local FastMCP server, 27 RFCs, 26 RCAs, 8 pytest suites, ~8.5 months of iteration

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                 SEPARATED DATA REPO & GOVERNANCE ARCHITECTURE                    │
│                                                                                  │
│  ┌────────────────────────────────────┐   ┌───────────────────────────────────┐  │
│  │  knowledge-loop (Public Repo)      │   │  $DATA_REPO (Private Data Repo)   │  │
│  │  • AGENTS.md (3-Tier Rules)        │◄──┤  • data/lang_preferences.md       │  │
│  │  • 20 Skills + 6 Synced Personas   │   │  • data/system_context.md & goals │  │
│  │  • Lifecycle Guard Hooks           ├──►│  • data/suggestions_*.md          │  │
│  │  • validate_report.py + audit      │   │  • reports/<Type>_YYYY_MM_DD/     │  │
│  │  • workspace.local.env (gitignored)│   │  • data/discord_delivery_log.json │  │
│  └────────────────────────────────────┘   └───────────────────────────────────┘  │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │
┌────────────────────────────────────────┴─────────────────────────────────────────┐
│                             DAILY WORKFLOW ARCHITECTURE                          │
│                                                                                  │
│  ┌──────────────┐     ┌──────────────────────────────────────┐                   │
│  │ Google Tasks │     │ Gmail (Newsletter Labels)            │                   │
│  │ (Delegate)   │     │ • Keyring Authorization In Sandbox   │                   │
│  └──────┬───────┘     └──────────────┬───────────────────────┘                   │
│         │                            │                                           │
│         ▼                            ▼                                           │
│  ┌──────────────────────────────────────────────────────────┐                    │
│  │               daily-workflow (Orchestrator)              │                    │
│  │  • Discover & classify tasks by URL type                 │                    │
│  │  • Dispatch path-free subagent personas by logical name  │                    │
│  │  • Sync barrier → validate → grade → distill → Discord   │                    │
│  └──────┬────────────┬──────────────────┬─────────────┬─────┘                    │
│         │            │                  │             │                          │
│         ▼            ▼                  ▼             ▼                          │
│  ┌────────────┐ ┌──────────┐     ┌───────────┐ ┌───────────┐                     │
│  │newsletter_ │ │threads_  │     │youtube_   │ │website_   │ (Declarative        │
│  │worker      │ │worker    │     │worker     │ │worker     │  Sub-Agents)        │
│  └─────┬──────┘ └────┬─────┘     └─────┬─────┘ └────┬──────┘                     │
│        │             │                 │            │                            │
│        └─────────────┴────────┬────────┴────────────┘                            │
│                               ▼                                                  │
│                    ┌────────────────────────┐                                    │
│                    │  content-summary v6.0  │  (Information Radar pipeline)      │
│                    │  • 30s Understanding   │  (🎯 2–4 sentences + 3-Tier Depth) │
│                    │  • 7 Adaptive Narratives│ (💡 non-overlapping insights)     │
│                    │  • Grounded Relevance  │  (🧭 system_context.md + 📚 Curation)│
│                    │  • 2-Axis Adoption     │  (⚡ Verdict × 4 Action Archetypes) │
│                    └──────────┬─────────────┘                                    │
│                               │                                                  │
│              ┌────────────────┴────────────────┐                                 │
│              ▼ [SAVE / AWARENESS / SKIP]       ▼ [ADOPT_NOW / EXPERIMENT]        │
│    ┌──────────────────┐               ┌──────────────────┐                       │
│    │  Report Only     │               │ rubric_grader v2 │  (5-Dim /10 + Vetoes) │
│    │  (Bypass Queue)  │               │ • S: Grounding   │  • N: Novelty         │
│    └────────┬─────────┘               └────────┬─────────┘                       │
│             │                                  ▼ [Score >= 7/10, A>=1, S>=1]     │
│             │                         ┌──────────────────┐                       │
│             │                         │ suggestions_     │                       │
│             │                         │ pending.md       │                       │
│             │                         └────────┬─────────┘                       │
│             ▼                                  ▼                                 │
│    ┌──────────────────┐               ┌──────────────────┐                       │
│    │distiller_reviewer│  (v3.0 Radar) │review-suggestions│  (v2.1 + Go/No-Go)    │
│    │+ validate_report │               │• system_context  │                       │
│    └────────┬─────────┘               │  feedback hook   │                       │
│             │                         └──────────────────┘                       │
│             ▼ [Step 6 — Automatic Fail-Soft Delivery]                            │
│    ┌─────────────────────────────────────────────────────┐                       │
│    │  deliver-discord-reports → discord-reports FastMCP  │                       │
│    │  • v6.0 progressive split + v5.x backward compat    │                       │
│    │  • Preserved context, indentation & non-empty tables│                       │
│    │  • SHA-256 idempotency ledger & token redaction     │                       │
│    └─────────────────────────────────────────────────────┘                       │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │
┌────────────────────────────────────────┴─────────────────────────────────────────┐
│                    PERIODIC AUDIT & ROI EVALUATION LAYER                         │
│                                                                                  │
│  ┌────────────────────────────────────────────────────────────────────────────┐  │
│  │                     review-newsletter-subscriptions                        │  │
│  │  • Hybrid Architecture (analyze_subscriptions.py + LLM Synthesis)          │  │
│  │  • Dynamic Filename/Domain Normalization ($DATA_REPO-aware)                │  │
│  │  • Human-in-the-Loop Delivery (Copyable Gmail Filter & Unsubscribe Queries)│  │
│  └────────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### The Evolution at a Glance

| Phase | Period | Core Problem | Key Decision | Outcome |
|:---:|:---|:---|:---|:---|
| 1 | Mar–Apr 2026 | Too many newsletters | Build custom Gmail → Markdown pipeline | Working summarizer, but single-source |
| 2 | Apr 2026 | Only one content source | Add Threads, YouTube, distillation | Multi-source, but duplicated code |
| 3 | May 2026 | 70% instruction duplication | Extract `content-summary` shared layer | DRY architecture, easy to extend |
| 4 | May–Jun 2026 | Shallow analysis, operational bugs | 7 Layers of Learning, anti-cache, website skill | Deeper analysis, but noisy suggestions |
| 5 | Jun–Jul 2026 | 29% suggestion rejection, scan fatigue | Rubric grading, thesis-driven redesign | ≥80% acceptance, scannable reports |
| 6 | Jul 2026 | 30–80 min sequential processing | Parallel subagent dispatch | 8–15 min, clean context per item |
| 7 | Jul 30 – Aug 7, 2026 | Triage scroll friction & persona coupling | Top-placed Reading Decision & path-free subagent roster | <5s triage UX, cross-platform subagent sync (MD & TOML) |
| 8 | Aug 12 – Sep 3, 2026 | Reader takeaway friction & steering rule drift | "What Can I Learn" section, Addy Osmani 3-tier rules, dedicated config isolation | <15s actionable takeaways, -54% rule lines (-53% tokens), zero-drift config |
| 9 | Sep 4 – Sep 15, 2026 | "Passive reading island" & 83-item flat backlog ceiling | Personal OS skills (`sync-diary`, `log-task-evidence`, `decision-sparring`) & Jira Cloud SSOT (`PROJ`) | 22 → 28 skills, visual WIP governance via Atlassian MCP |
| 10 | Sep 20 – Sep 30, 2026 | Prompt monoculture (Goodhart's Law) & subscription noise | 5 Action Archetypes, takeaway bypass, `review-newsletter-subscriptions` hybrid skill | 100% actionable queue, zero prompt gaming, automated subscription audits |
| 11 | Oct 7 – Nov 25, 2026 | Cognitive-load fatigue & local-only reports | Content Summary v5.0 Answer-First Pyramid + local `discord-reports` FastMCP server | ~25-line Screen-1 pyramid, automated Discord Forum delivery with PNG tables & `.md` archives |
| 12 | Nov 26, 2026 | Inverted repo SSOT, PII/path leaks & sync drift | Separated Data Repo architecture (`$DATA_REPO`), `audit_public_repo.py`, `init_workspace.sh` | Zero-PII portable public repo (20 skills, 7 pytest suites), retired legacy sync script |
| 13 | Nov 26 – Dec 9, 2026 | `ADR_DOC` monoculture, 45-char slogan crunch, forced drills, Discord drops & `6/6` saturation | Information Radar v6.0 (7 narratives, 3-tier minimalism, `system_context.md`, 5-dim `/10` rubric, `validate_report.py`, Discord formatter fixes) | Comprehension-first reports, 65 passing tests, grounded Go/No-Go adoption, zero empty Discord tables |

### Key Recurring Patterns

1. **Every quality improvement created a speed problem.** Richer analysis → more tokens → slower processing → need for parallelization.
2. **Duplication is the first sign of a missing abstraction.** The DRY refactoring was inevitable once the third content type was added.
3. **Over-engineering is a real failure mode.** Session logging taught me that the simplest solution that captures the core value is usually the right one.
4. **Bugs reveal design gaps.** The hallucination RCAs weren't just bugs — they exposed missing guardrails that should have been there from the start.
5. **Decouple visual presentation from internal execution.** Rendering `Reading Decision` upfront for human UX while preserving internal CoT fact extraction in prompts keeps triage fast without compromising factual accuracy.
6. **Separate immutable configuration from mutable agent state.** Storing system configuration in files rewritten by agents invites silent data loss. Isolate system configuration in dedicated files and guard them with deterministic lifecycle hooks.
7. **Attention budget is a scarce cognitive resource.** Adding rules without pruning existing ones creates cognitive overload for LLMs. High-density negative constraints (`NEVER`, `DO NOT`) cause rule drift; structured positive defaults (Always Do / Ask First / Never Do) preserve attention and boost compliance.
8. **Goodhart's Law is whack-a-mole if only fought in prompts.** Blocking the `PROMPT_TEMPLATE` monoculture in Phase 10 pushed optimization pressure directly into an `[ADR_DOC]` monoculture (96% of pending items) once a bulk-accept batch poisoned preference weights. Counteracting reward hacking permanently requires deterministic caps, deduplication, and batch-exclusion logic in code — not just prompt tweaks.
9. **Separate actionable decisions from conceptual takeaways.** Not every insight warrants a code change, ADR, or prompt template. Bypassing non-actionable intelligence directly into knowledge distillations keeps human review queues fast, high-signal, and fatigue-free.
10. **Design for human working memory, not exhaustive prose.** Moving from 7-layer essays to the v5.0 Answer-First Pyramid (≤5 items, compact tables, per-topic `<details>` accordions, Just-in-Time analogies) delivered dramatically higher daily comprehension without sacrificing technical depth.
11. **Enforce privacy and portability by architecture, not post-hoc sanitization.** Copying files out of a mixed private repo with regex scrubbers always drifts. Separating the public infrastructure repo from the private `$DATA_REPO` and gating it with automated hygiene tests (`audit_public_repo.py`) makes portability a structural invariant.
12. **Character micro-caps optimize visual compactness at the cost of comprehension.** Enforcing `≤45 char` conclusions and `≤10–12 char` metaphors across v5.0–v5.3 forced dense slogans and unnatural coinages; inverting the priority to semantic clarity and causal completeness — backed by `$0` structural validation rather than regex prose policing — keeps reports both scannable and understandable on first read.

---

## What's Next

The current backlog and recent audits point to four high-leverage threads for the next phase:

- **16-Sample v6.0 A/B Human Evaluation & Validator Promotion** ([RCA 2026-12-09 V1](docs/rca/daily_workflow_rca_2026-12-09_V1.md), [Plan](docs/plan/information-radar-v6-adoption-intelligence-plan.md)): Execute the controlled 16-sample side-by-side evaluation (targeting ≥85% across the 7 human acceptance criteria) and decide whether to promote `scripts/validate_report.py` from fail-soft warnings to a hard quality gate.
- **Deterministic Execution Utilities (`scripts/content_pipeline/`) & `ADR_DOC` Code Guards** ([Audit 2026-11-20](docs/daily_workflow_deterministic_audit_2026-11-20.md), [RCA 2026-11-26 V1](docs/rca/daily_workflow_rca_2026-11-26_V1.md)): Implement `suggestion_ops.py` (deterministic deduplication, daily caps, and bulk-batch preference exclusion) alongside mechanical discovery/cleaning CLIs to cut uncached tokens and latency.
- **Upstream Visual Capture for YouTube & Newsletters** ([RCA 2026-12-09 V1](docs/rca/daily_workflow_rca_2026-12-09_V1.md)): Address slide/chart benchmark omissions in audio-only `yt2doc` transcriptions and text-only newsletter/web extraction.
- **Newsletter Subscription Rubric Grader & Smart Fallback Routing** ([Subscription Rubric RFC](docs/rfc/newsletter-subscription-rubric.md), [Routing RFC](docs/rfc/smart-fallback-routing.md)): Implement the 5-dimension subscription rubric ($RR, AR, HR, UQ, VC$) in `analyze_subscriptions.py` and add a persistent domain routing table to skip known-blocking websites.

---

Eight and a half months ago, I wanted an AI agent to summarize my newsletters.
Today, I have something much more valuable: a portable, open-source content intelligence system that protects my attention budget and evolves alongside my workflow.

The biggest evolution was not the workflow itself — it was learning how to design a system that evolves with me.

*Last updated: December 9, 2026*

