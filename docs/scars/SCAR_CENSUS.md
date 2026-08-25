# The scar census — sealed study, measured 2026-08-24

**Scar tissue (n): the fraction of an agent contract's prohibitions born
in the same commit as code changes.**

Agent contracts — `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `GEMINI.md` —
are standing orders to AI coding agents, published with their full git
revision history. This study replayed those histories and dated every
prohibition's birth.

## The sealed result

Predictions were staked and cryptographically timestamped (RFC3161 +
OpenTimestamps) BEFORE any candidate repository was read. The candidate
list (40 flagship repositories) was frozen at seal; 12 pilot repositories
were excluded from it by name. Verdict rule frozen in code.

**VERDICT: SUPPORTED.**

| Staked | Range | Measured |
|---|---|---|
| P1 — pooled co-committed fraction | 0.35–0.75 | **0.65** (243/374) |
| P2 — contracts individually ≥ 1/3 | ≥ 60% | **87%** (13/15) |

## The table (qualifying contracts, ≥10 births; misses printed with hits)

| Contract | Births | Co-committed | Fraction |
|---|---:|---:|---:|
| BerriAI/litellm · CLAUDE.md | 61 | 39 | 0.64 |
| posthog/posthog · AGENTS.md | 60 | 42 | 0.70 |
| apache/airflow · AGENTS.md | 38 | 22 | 0.58 |
| prisma/prisma · AGENTS.md | 29 | 28 | 0.97 |
| pytorch/pytorch · CLAUDE.md | 27 | 7 | **0.26** |
| home-assistant/core · AGENTS.md | 26 | 12 | 0.46 |
| google-gemini/gemini-cli · GEMINI.md | 21 | 10 | 0.48 |
| sst/opencode · AGENTS.md | 20 | 15 | 0.75 |
| n8n-io/n8n · AGENTS.md | 18 | 13 | 0.72 |
| withastro/astro · AGENTS.md | 17 | 11 | 0.65 |
| QwenLM/qwen-code · AGENTS.md | 13 | 12 | 0.92 |
| strapi/strapi · AGENTS.md | 12 | 2 | **0.17** |
| calcom/cal.com · AGENTS.md | 11 | 10 | 0.91 |
| openai/openai-python · AGENTS.md | 11 | 11 | 1.00 |
| microsoft/playwright · CLAUDE.md | 10 | 9 | 0.90 |

8 of 40 candidates had no contract; 0 were uncloneable. The pytorch and
strapi rows are the misses and they print with the hits. The pilot that
motivated the study (12 other repos, 302 births, 54%) is labeled PILOT in
the seal and is never pooled with this table.

- Results digest: `CENSUS_RESULTS.json`
  sha256 `12ad912d688743cb11ae4f42e804b2f274791672d87e0052a4db0efc61b0f5ba`
- Seal: study `prereg_scars_2026Q3`, claims sha256
  `bd91ace89b9de469…`, receipt `088000375cc77533…`, four timestamp
  witnesses; measurement recorded as a dated amendment the same day.

## What the sentence says, exactly

Across 15 flagship AI-agent instruction files, 243 of 374 prohibition
rules were each added in a commit that also changed code. That is 65%.
Each rule has a birth commit, a date, and a diff.

## What it does not say

Co-committed is a fact about commits: the rule and the change arrived
together. It is never a claim that the change caused the rule, and never
a claim about any person. This is a reading of the record.

## Run it on your own repository

    uvx campanile scars .          # counts and dates
    uvx campanile scars . --rules  # every commandment with its birth date

## A defect we found and kept

The pilot's first walker used `git log --follow --reverse`, which
silently truncates history to a single commit. The sealed method
documents the trap and never passes `--reverse` to git. The bug is part
of the published record because finding it is what the discipline is for.

## Note on scope

The sealed census read root-level contract files from the frozen filename
list. The `scars` command walks the entire tree and will also find nested
contracts, so its number for a repository can exceed the sealed table's
row for that repository (litellm: 138 births across all contracts vs 61
in the sealed root file). The sealed number is the sealed number.
