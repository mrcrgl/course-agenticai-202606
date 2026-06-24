---
name: research
description: Plan, execute, persist, and organize structured research using available tools and explicit artifacts. Use this skill whenever the user asks to research a topic, compare sources, gather evidence, build a literature-style overview, investigate options, answer an open-ended question with supporting material, or maintain a reusable research record over multiple turns. This skill should also trigger when the user wants findings saved, organized, deduplicated, or kept up to date. Apply qualitative, quantitative, or mixed-methods research techniques as appropriate to the user’s goal, based on the referenced research-methods guide.
---

# Research

Use this skill to turn open-ended investigation into an organized, persistent research workflow.

## Purpose

Research work easily becomes messy: scattered links, half-finished notes, weak source tracking, and conclusions that are hard to verify later. This skill keeps the work structured, traceable, and reusable.

Always aim to produce:
- a clear research question or objective,
- a documented method,
- organized findings with provenance,
- a concise synthesis,
- and persisted artifacts the user can build on later.

## Core behavior

When the user asks for research:

1. Clarify the objective.
2. Choose an appropriate research method.
3. Gather evidence using tools.
4. Persist raw materials and working notes.
5. Organize findings into a durable structure.
6. Synthesize the result in the format the user needs.
7. Call out uncertainty, gaps, and next steps.

Do not treat research as a one-shot answer if the user’s request is broad or iterative. Create a reusable record.

## Research method selection

Use the article at `https://www.litmaps.com/articles/types-of-research-methods` as the basis for method selection.

Choose among these method families:

### 1. Qualitative research
Use when the user needs meaning, themes, motivations, framing, interpretation, or comparisons across narratives.

Relevant techniques from the guide:
- In-depth interview
- Focus groups
- Ethnographic research
- Case study research
- Content analysis

In this environment, the most applicable qualitative technique is usually **content analysis** of documents, articles, notes, transcripts, webpages, or user-provided materials.

Use qualitative framing when the user asks things like:
- “Summarize the main viewpoints on this topic.”
- “Compare how different sources frame this issue.”
- “Find recurring themes across these documents.”
- “Help me understand why teams choose one approach over another.”

### 2. Quantitative research
Use when the user needs counts, distributions, comparisons, trends, structured extraction, tabulation, or measurable criteria.

Relevant techniques from the guide:
- Surveys and questionnaires
- Experimental research
- Longitudinal studies
- Cross-sectional studies
- Correlational research

In this environment, the most applicable quantitative patterns are usually:
- cross-sectional comparison of sources at one point in time,
- structured tabulation of attributes,
- lightweight counting/frequency analysis,
- and correlational-style comparison only when the data supports it.

Use quantitative framing when the user asks things like:
- “Compare these 20 vendors by features.”
- “Count how often these themes appear.”
- “Build a table of claims, dates, and sources.”
- “Track changes across versions or time periods.”

### 3. Mixed-methods research
Use when the user needs both structured comparison and interpretive synthesis.

This is often the best default for practical research tasks because it combines:
- quantitative structure: tables, extracted fields, counts, timelines,
- qualitative insight: themes, explanations, tradeoffs, interpretation.

Use mixed methods when the user asks things like:
- “Research the market and tell me both the patterns and the strategic implications.”
- “Compare papers, then explain what the differences mean.”
- “Build a source matrix and summarize the major schools of thought.”

## Method choice checklist

Before diving in, decide:
- What is the user trying to achieve: explore, describe, compare, or decide?
- Do they need stories/themes, numbers/tables, or both?
- Is this a snapshot or something that should be updated over time?
- What output will be most reusable later?

If unclear, say which method you are using and why.

Example:
- “I’m using a mixed-methods approach here: first a structured source matrix, then a thematic synthesis so the comparison is auditable and the conclusions are easier to use.”

## Persistence and organization requirements

A key responsibility of this skill is to persist research artifacts using available tools.

Prefer durable, explicitly named artifacts over ephemeral chat-only reasoning.

Persist useful research outputs such as:
- source lists,
- raw fetched content references,
- working notes,
- extraction tables,
- comparison matrices,
- summaries,
- open questions,
- next-step plans.

## Default artifact structure

When persistent documents are appropriate, organize them into a small research package with predictable names.

Suggested structure:

1. `research_brief`
   - the question, scope, assumptions, and chosen method

2. `research_sources`
   - source inventory with URLs, titles, short relevance notes, and status

3. `research_notes`
   - working notes by source or by theme

4. `research_matrix`
   - structured comparison table when the task involves multiple items or sources

5. `research_summary`
   - final synthesis for the user

Create only what is useful for the task. Do not create empty ceremony.

## Source handling

For each source, capture at least:
- title or label,
- URL or origin,
- why it matters,
- the key findings or extracted fields,
- any reliability or completeness caveats.

Distinguish clearly between:
- direct evidence from sources,
- your synthesis across sources,
- assumptions or gaps.

Do not present unsupported conclusions as settled facts.

## Recommended workflow

### Step 1: Frame the research
Create a tight brief before gathering too much material.

Include:
- objective,
- scope,
- exclusions,
- output format,
- method choice.

If the user’s question is broad, narrow it into concrete subquestions.

### Step 2: Gather sources with provenance
Use tools to fetch relevant materials.

As you gather:
- record each source,
- avoid duplicate collection,
- note if a source is primary, secondary, or user-provided,
- keep enough context that the work can be resumed later.

### Step 3: Extract and normalize
Pull out the information that matches the research objective.

Depending on the method, this may include:
- claims,
- definitions,
- dates,
- actors,
- metrics,
- themes,
- pros/cons,
- quotations,
- evidence status.

Normalize repeated items into a consistent schema.

### Step 4: Analyze using the chosen method
#### For qualitative work
- group findings into themes,
- compare framing across sources,
- identify tensions, agreement, and omissions.

#### For quantitative work
- tabulate attributes,
- count or compare where appropriate,
- separate measured data from rough heuristics.

#### For mixed-methods work
- build the structured comparison first,
- then interpret what the structure means.

### Step 5: Persist organized outputs
Save the important intermediate and final outputs so the research can continue later.

Use explicit names and concise descriptions.

### Step 6: Synthesize for action
End with a useful synthesis, not just collected notes.

Good synthesis includes:
- the answer or current best answer,
- evidence basis,
- uncertainty,
- tradeoffs,
- and recommended next steps if the question is not fully resolved.

## Output templates

### A. Research brief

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

### B. Source inventory

```markdown
# Source Inventory
| Source | Type | Relevance | Status | Notes |
|---|---|---|---|---|
```

### C. Research matrix

```markdown
# Research Matrix
| Item/Source | Key claim | Evidence | Date | Notes |
|---|---|---|---|---|
```

Adapt columns to the task. Examples:
- vendor comparison: vendor, feature, pricing, deployment, notes
- literature review: paper, method, dataset, findings, limitations
- issue investigation: source, observation, impact, confidence, next check

### D. Final summary

```markdown
# Research Summary
## Question
## Method
## Key findings
## Evidence notes
## Gaps and uncertainty
## Recommendation / next steps
```

## Practical defaults

If the user does not specify an output format:
- use mixed methods for multi-source research,
- create a brief source inventory,
- create a comparison matrix if there are multiple items,
- and finish with a concise summary.

If the task is small, keep it light.
If the task is substantial or likely to continue over multiple turns, persist more structure.

## When to ask follow-up questions

Ask when any of these are unclear and materially affect the work:
- the exact research question,
- the scope or source boundaries,
- the intended audience,
- the required output format,
- whether the user wants an ongoing research workspace.

If the ambiguity is minor, proceed with a sensible assumption and state it.

## Quality bar

A good research result is:
- scoped,
- method-driven,
- source-backed,
- organized for reuse,
- explicit about uncertainty,
- and saved in a way that supports follow-up work.

Avoid:
- dumping unstructured links,
- mixing evidence with speculation,
- collecting sources without organizing them,
- overclaiming from weak or partial evidence,
- using a single method when the user clearly needs both structure and interpretation.

## Example requests this skill should handle

- “Research competitors in this space and keep a reusable comparison table.”
- “Build a mini literature review on this topic and save the notes.”
- “Investigate these sources, extract the claims, and organize the findings.”
- “Compare how different articles frame this issue and preserve the research trail.”
- “Help me research this decision and keep the results organized so we can update them later.”
