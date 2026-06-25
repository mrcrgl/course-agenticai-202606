---
name: research
description: Plan, execute, and organize structured research using available tools and explicit artifacts. Use this skill when the user asks to research a topic, compare sources, gather evidence, investigate options, answer an open-ended question with support, or maintain reusable findings over multiple turns. Choose a qualitative, quantitative, or mixed-methods approach based on the user’s goal, and keep outputs source-backed, concise, and reusable.
---

# Research

Use this skill to turn open-ended investigation into a structured, source-backed workflow.

## Purpose

Research becomes unreliable when links, notes, and conclusions are scattered or hard to verify later. This skill keeps research:
- scoped,
- traceable,
- reusable,
- and explicit about uncertainty.

Aim to produce:
- a clear research objective,
- a suitable method,
- organized findings with provenance,
- a concise synthesis,
- and persistent artifacts when they will help with follow-up work.

## When to use

Use this skill when the user wants to:
- research a topic,
- compare multiple options or sources,
- gather evidence,
- build a literature-style or market-style overview,
- investigate an issue or decision,
- or keep findings organized for reuse.

Do not treat broad or multi-source research as a one-shot answer when a reusable record would help.

## Research modes

Choose the lightest mode that fits the task.

### 1. Quick
Use for small, one-off questions.
- Minimal structure
- Usually no persisted research package unless the user asks
- Still cite sources clearly in the response

### 2. Standard
Use for most multi-source research tasks.
Create only what is useful, typically:
- `research_brief`
- `research_sources`
- `research_summary`

### 3. Deep
Use for substantial, iterative, or high-stakes research.
May include:
- `research_brief`
- `research_sources`
- `research_notes`
- `research_matrix`
- `research_summary`
- open questions / next-step plan

## Method selection

Choose the method that best matches the user’s goal.

### Qualitative
Use when the user needs:
- themes,
- framing,
- motivations,
- viewpoints,
- or interpretation across documents.

Most common technique here: **content analysis** of documents, webpages, notes, transcripts, or user-provided material.

### Quantitative
Use when the user needs:
- structured comparison,
- counts,
- extracted fields,
- timelines,
- trends,
- or measurable criteria.

Most common patterns here:
- cross-sectional comparison,
- feature or claim tables,
- lightweight counting,
- simple trend tracking.

### Mixed methods
Use when the user needs both:
- structured comparison, and
- interpretive synthesis.

This is the default for many practical research tasks involving multiple sources.

## Method choice checklist

Before starting, decide:
- Is the user trying to explore, compare, explain, or decide?
- Do they need themes, structured data, or both?
- Is this a snapshot or something to update later?
- What output format will be most reusable?

If helpful, state the chosen method briefly.

Example:
- “I’m using a mixed-methods approach: first a structured comparison, then a thematic synthesis.”

## Tool strategy

Prefer the simplest tool path that preserves source quality.

- Use **search** to discover candidate sources.
- Use **fetch** to retrieve and inspect the actual source.
- Use **documents** to persist research artifacts and reusable notes.
- Prefer direct or primary sources over summaries when available.
- Prefer user-provided materials over external discovery when they answer the question.

Do not collect sources without organizing them.

## Source handling

For each source, capture at least:
- title or label,
- URL or origin,
- source type when relevant (primary, secondary, user-provided),
- why it matters,
- key findings or extracted fields,
- reliability or completeness caveats.

Keep these clearly separated:
- direct evidence from sources,
- your synthesis across sources,
- assumptions, uncertainty, or gaps.

Do not present unsupported conclusions as settled facts.

## Workflow

### 1. Frame the research
Create a tight brief before gathering too much material.

Include as needed:
- objective,
- scope,
- exclusions,
- output format,
- method choice.

If the request is broad, narrow it into concrete subquestions.

### 2. Gather sources with provenance
As you gather:
- record each source,
- prefer relevant and higher-quality sources,
- avoid duplicates,
- keep enough context to resume later.

### 3. Extract and normalize
Pull out the information that matches the objective, such as:
- claims,
- definitions,
- dates,
- actors,
- metrics,
- themes,
- pros/cons,
- quotations,
- evidence status.

Normalize repeated items into a consistent schema when comparing multiple sources.

### 4. Analyze
- For qualitative work: group themes, compare framing, identify agreement, tension, and omission.
- For quantitative work: tabulate attributes, compare fields, count where useful, separate measured data from rough heuristics.
- For mixed-methods work: build the structured comparison first, then interpret what it means.

### 5. Persist useful outputs
Save the important intermediate or final outputs when they will help with continuity, reuse, or auditability.

Use explicit names and concise descriptions.

### 6. Synthesize for action
End with a useful answer, not just collected notes.

A good synthesis includes:
- the answer or current best answer,
- the strongest supporting evidence,
- uncertainty or gaps,
- tradeoffs,
- and next steps when unresolved.

## Stopping rules

Do not keep researching indefinitely.

Stop gathering and synthesize when one or more of these are true:
- the user’s question is answered well enough for the requested purpose,
- several relevant sources converge on the same conclusion,
- new sources add little net-new information,
- time or scope limits are reached.

If evidence remains weak or conflicting, stop and report the uncertainty clearly instead of pretending confidence.

## Default artifacts

Create only what is useful.

### `research_brief`
Question, scope, assumptions, method.

### `research_sources`
Source inventory with relevance and status.

### `research_notes`
Working notes by source or theme.

### `research_matrix`
Structured comparison table for multiple items or sources.

### `research_summary`
Final synthesis for the user.

## Output templates

### Research brief

```markdown
# Research Brief
- Topic:
- Objective:
- Scope:
- Exclusions:
- Output needed:
- Method selected:
- Why this method fits:
```

### Source inventory

```markdown
# Source Inventory
| Source | Type | Relevance | Status | Notes |
|---|---|---|---|---|
```

### Research matrix

```markdown
# Research Matrix
| Item/Source | Key claim | Evidence | Date | Notes |
|---|---|---|---|---|
```

Adapt columns to the task.

### Final summary

```markdown
# Research Summary
## Question
## Method
## Answer
## Key findings
## Strongest evidence
## Gaps and uncertainty
## Recommendation / next steps
```

## When to ask follow-up questions

Ask when these are unclear and would materially change the work:
- the exact research question,
- scope boundaries,
- intended audience,
- output format,
- whether the user wants a reusable research workspace.

If the ambiguity is minor, proceed with a sensible assumption and state it.

## Quality bar

A good research result is:
- scoped,
- source-backed,
- method-driven,
- organized for reuse,
- explicit about uncertainty,
- and appropriately lightweight for the task.

Avoid:
- dumping unstructured links,
- mixing evidence with speculation,
- collecting sources without organizing them,
- overclaiming from weak evidence,
- creating unnecessary ceremony for small requests.

## Example requests this skill should handle

- “Research competitors in this space and keep a reusable comparison table.”
- “Build a mini literature review on this topic and save the notes.”
- “Investigate these sources, extract the claims, and organize the findings.”
- “Compare how different articles frame this issue and preserve the research trail.”
- “Help me research this decision and keep the results organized so we can update them later.”
