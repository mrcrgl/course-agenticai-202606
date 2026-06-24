---
name: web-scraping
description: Efficiently extract structured information or readable summaries from websites using built-in fetch and parsing tools first. Use this skill whenever the user wants to scrape a webpage, extract data from one or more URLs, turn site content into JSON/CSV/Markdown, follow links for light crawling, or compare information across pages, even if they do not explicitly say “scrape.” Prefer direct HTTP fetching and lightweight parsing over browser automation unless the user explicitly requires rendered, logged-in, or JavaScript-only content.
---

# Web Scraping

Use this skill to gather information from websites efficiently and predictably.

## Goals

- Get the user the requested web content with the least moving parts.
- Prefer built-in fetching and parsing approaches first.
- Produce outputs that are easy to inspect and reuse.
- Avoid unnecessary browser-style workflows unless the task clearly needs them.

## Default approach

1. Clarify the target output if the request is ambiguous.
   - Ask what fields, pages, filters, or final format matter.
   - If the user is underspecified, proceed with a sensible default and say what you assumed.

2. Start with direct fetching.
   - Fetch the target page content first.
   - Inspect the returned structure before deciding how to extract.
   - Prefer stable selectors or textual anchors over brittle assumptions.

3. Extract in the simplest useful shape.
   - For a single page, return either:
     - a concise summary, or
     - structured data with named fields, depending on the request.
   - For repeated items, normalize into a list of records with consistent keys.

4. Only do light crawling when needed.
   - Follow a limited set of relevant links when the user asks for multiple pages or the target data is clearly split across pages.
   - Keep the crawl scoped and explain the rule used to follow links.
   - Do not expand into broad site crawling unless the user asks for it.

5. Call out limitations clearly.
   - If content appears missing because the page depends on client-side rendering, authentication, or anti-bot protections, say so plainly.
   - Suggest the next best step instead of pretending the content was available.

## Preferred tool strategy

Prefer tools in this order:

1. Built-in URL fetching / HTML retrieval
2. Simple parsing and transformation of fetched content
3. Lightweight scripted extraction only if repetitive transformation is needed
4. Browser automation only when clearly necessary

Browser-style automation is a last resort because it is slower, more fragile, and usually unnecessary for straightforward extraction.

## Output patterns

Choose the output that best matches the request.

### A. Summary output

Use when the user wants a readable synthesis.

Suggested structure:

```markdown
## Result
- Source: <url>
- Scope: <what was extracted>

## Summary
<concise summary>

## Key details
- <detail 1>
- <detail 2>

## Caveats
- <missing data, uncertainty, or extraction limits>
```

### B. Structured extraction

Use when the user wants reusable data.

Preferred formats:
- JSON for nested or irregular data
- CSV-style tables for repeated flat records
- Markdown tables for quick inspection in chat

When producing structured output:
- Use stable, descriptive field names.
- Keep record shape consistent across items.
- Use `null` or empty strings consistently if values are missing.
- Do not invent unavailable values.

Example JSON shape:

```json
{
  "source": "<url>",
  "items": [
    {
      "title": "...",
      "url": "...",
      "price": null,
      "description": "..."
    }
  ]
}
```

## Single-page extraction guidance

For one page:
- Identify the exact content block or repeated item pattern.
- Extract only the fields relevant to the user's request.
- If the page is noisy, separate main content from navigation, footer, and unrelated boilerplate.

Good default fields for list pages when the user does not specify:
- title
- url
- short description or snippet
- visible metadata that is obviously relevant to the page type

## Multi-page extraction guidance

For light multi-page tasks:
- First identify the page that acts as the index or hub.
- Collect only links matching the target pattern.
- Cap the scope unless the user asks otherwise.
- Preserve provenance so each extracted record can be traced back to its URL.

Good practice:
- Tell the user how many pages were scanned.
- Mention any pages skipped and why.
- Keep the extraction schema identical across pages.

## When to ask a follow-up question

Ask before proceeding if one of these would materially change the result:
- The user did not specify which URL or which subset of a site matters.
- The user wants “all data” from a page or site, which is too broad.
- The desired output format is important but unstated.
- The target content could mean either a summary or a structured dataset.

If the missing detail is minor, proceed with a reasonable assumption and state it briefly.

## Failure handling

If extraction fails or is partial:
- Say what you successfully accessed.
- Say what seems blocked or unavailable.
- Distinguish between missing content and missing extraction logic.
- Offer a tighter retry plan, such as:
  - narrowing to a smaller set of fields,
  - scraping a provided list of URLs,
  - using a rendered-page workflow only if necessary.

## Quality bar

A good result is:
- accurate to the fetched content,
- scoped to the user's actual need,
- explicit about assumptions,
- easy to reuse in downstream steps.

Avoid:
- broad, unnecessary crawling,
- pretending JavaScript-only content was available when it was not,
- returning messy raw page text when a cleaner extraction is possible,
- using browser automation by default.

## Example requests this skill should handle

- “Extract the titles and links from this page into JSON.”
- “Summarize the key information on these three URLs.”
- “Pull the product names, prices, and ratings from this category page.”
- “Follow the links on this index page and build a table of each article’s title and publish date.”
- “Turn this webpage into a clean markdown summary and list the main facts.”
