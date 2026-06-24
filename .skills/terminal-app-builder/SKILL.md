# Terminal App Builder

Use this skill whenever the user wants to design, build, improve, refactor, or review a terminal application with a strong focus on UX clarity, maintainability, accessibility, scriptability, and text-based layout quality. This includes classic CLIs, semi-interactive command-line tools, and full-screen TUIs.

## Purpose

Terminal applications often become hard to learn, inconsistent, noisy, visually muddled, or difficult to automate. This skill keeps terminal software clear, readable, structured, accessible, and appropriately interactive.

The goal is not visual novelty. The goal is to make terminal software easier to understand, easier to use, easier to script, easier to maintain, and visually structured without sacrificing legibility.

## When to use this skill

Use this skill when the user asks to:

- build a CLI or TUI
- improve the UX of an existing terminal tool
- design commands, flags, help text, prompts, output, or errors
- choose between a plain CLI and a richer TUI
- add progress indicators, tables, filters, status views, or multi-step flows
- make terminal output clearer or more script-friendly
- improve accessibility or keyboard-first workflows in a terminal app
- review a terminal app architecture from a UX perspective
- create specs, checklists, component patterns, or implementation guidance for terminal software
- design text-based layouts using spacing, indentation, borders, labels, icons, colors, or box-drawing characters

## Core principles

### 1. Prefer clarity over cleverness

- Use familiar words.
- Avoid surprising command names.
- Avoid decorative output that reduces legibility.
- Make important information obvious.
- Use visual styling only when it improves structure, scanning, or grouping.

### 2. Design for both humans and automation

- Support interactive usage when it helps.
- Always provide a non-interactive path when feasible.
- Do not make prompts mandatory for workflows that may be scripted.
- Keep machine-readable output stable when users may depend on it.

### 3. Keep structure consistent

- Use predictable command naming.
- Keep flag behavior consistent across commands.
- Use a repeatable output structure.
- Apply the same severity and feedback patterns throughout the app.
- Reuse the same layout primitives consistently, such as headings, spacing, indentation, borders, labels, and table styles.

### 4. Treat help and errors as product surfaces

- Help text should teach, not merely exist.
- Errors should be actionable.
- Success messages should confirm what happened and what the user can do next.
- Empty states should guide the next action.

### 5. Add interactivity only when it reduces cognitive load

- Rich TUI behavior is useful when users need to monitor, inspect, filter, navigate, or manage multi-step workflows.
- For simple one-shot tasks, a plain CLI is often better.
- Do not recommend a full-screen TUI by default.

### 6. Accessibility still matters in terminal apps

- Do not rely on color alone.
- Pair status colors with text labels.
- Keep keyboard navigation straightforward.
- Prefer readable, minimally noisy layouts.
- Avoid dynamic behavior that makes output hard to follow.

### 7. Text layout is part of UX

- Treat spacing, alignment, indentation, borders, and grouping as functional design tools.
- Use styling only when it improves scanability and hierarchy.
- Prefer simple, clean framing over dense or ornamental terminal chrome.
- Ensure layouts degrade gracefully in narrow terminals or limited font environments.

## Decision framework: CLI vs interactive CLI vs full TUI

Choose the lightest interface that fits the job.

### Plain CLI

Best when the task is:

- one-shot
- easy to describe with arguments and flags
- often scripted
- primarily output-oriented

Examples:

- file operations
- code generation
- data transformation
- deployment commands
- diagnostics

### Semi-interactive CLI

Best when the task is mostly command-driven but benefits from selective prompts or guided flows.

Examples:

- setup or configuration
- authentication flows
- guided initialization
- destructive confirmation with override flags

Requirements:

- prompts must be skippable
- non-interactive alternatives must exist
- output should still be automation-friendly

### Full-screen TUI

Best when users need persistent context or repeated interaction.

Examples:

- dashboards
- log viewers
- resource browsers
- multi-step workflows
- inspectors
- tools with filtering, sorting, or navigation-heavy usage

Requirements:

- strong keyboard navigation
- visible focus states
- clear layout hierarchy
- sensible resizing behavior
- no overdesigned visuals that obscure information

## Command design guidance

### Naming

- Prefer a verb-noun structure when possible.
- Use familiar domain language.
- Avoid introducing unnecessary verbs.
- Keep naming consistent across the command tree.

Examples:

- `tool create project`
- `tool delete environment`
- `tool inspect logs`

### Arguments and flags

- Use arguments for essential required inputs.
- Use flags for modifiers, options, and optional configuration.
- Prefer long-form descriptive flags.
- Provide short flags only for common, high-frequency actions.
- Keep semantics stable across commands.

Good defaults:

- `--help`
- `--verbose`
- `--quiet`
- `--output`
- `--format`
- `--non-interactive`
- `--force`
- `--dry-run`

### Ordering

- Put the most task-defining required argument first.
- Keep argument order intuitive and documented.
- Do not require users to memorize arbitrary positional patterns.

## Output design guidance

### Default output

Default output should be:

- readable
- structured
- concise
- stable enough for repeated use

Prefer:

- labels
- headings
- bullet lists
- aligned fields
- simple tables when appropriate
- clear separators
- borders or panels only when they improve grouping

Avoid:

- walls of text
- excessive ASCII art
- unexplained abbreviations
- flashing or noisy updates
- decorative boxes around everything

### Human-readable vs machine-readable output

When the tool may be scripted:

- keep a clear machine-readable mode such as JSON or line-oriented output
- do not mix parseable output with noisy status chatter
- be careful about changing output formats over time

### Color and emphasis

- Use color to guide attention, not to encode meaning alone.
- Reserve warning and error colors for real warning and error states.
- Ensure output still makes sense without color.
- Use emphasis sparingly.

### Syntax color guidance

Use syntax colors to improve parsing speed and category recognition, not as decoration.

- Use a small, stable semantic color system across the app.
- Apply colors consistently to the same content types, such as commands, flags, paths, keys, values, or statuses.
- Prefer syntax coloring when the user is scanning structured text, logs, diffs, config snippets, or command examples.
- Keep normal body text readable without requiring color contrast tricks.
- Use restrained color contrast so highlighted tokens stand out without making the screen noisy.
- Do not assign too many meanings to too many colors.
- Do not rely on syntax colors as the only distinction between token types or states.
- Pair colored tokens with structure, labels, spacing, or icons where needed.
- If terminal color support is uncertain, ensure the output still works in monochrome.

Recommended use cases:

- command examples in help text
- config keys and values
- file paths and URLs
- log levels and status values
- diffs or validation output
- highlighted matches in search or filter results

Avoid using syntax colors when:

- the content is primarily machine-readable output
- contrast is too low for reliable reading
- color would compete with more important status signaling
- the meaning would become unclear in grayscale or plain-text environments

Fallback strategy:

- preserve structure with labels, spacing, and alignment
- use plain text markers like `Error`, `Warning`, `Path`, `Flag` when needed
- ensure examples remain understandable without ANSI styling

### Bold label guidance

Use bold labels to strengthen scanability, not to create visual noise.

- Use bold for short field labels, section labels, key statuses, or compact summaries when emphasis improves parsing speed.
- Prefer bold labels over fully bold lines or paragraphs.
- Keep the value text normal-weight when possible so the label-content relationship stays clear.
- Use bold consistently for the same semantic role throughout the interface.
- Do not bold everything important, or nothing will stand out.
- Do not rely on bold as the only way to signal warnings, errors, or required actions.
- Avoid bold-heavy layouts in dense screens where emphasis would become clutter.
- If terminal styling support is uncertain, ensure the layout still works with plain text and spacing alone.

Examples:

- `Status:` running
- `Project:` atlas
- `Next step:` run `tool deploy`

### Dimmed text guidance

Use dimmed text for secondary information, not primary meaning.

- Use dim styling for hints, timestamps, secondary metadata, helper text, inactive context, or supporting notes.
- Keep primary values, critical actions, errors, and essential state information at normal or stronger emphasis.
- Do not use dim text for anything the user must not miss.
- Do not rely on dimming as the only way to distinguish supporting text.
- Be careful in low-contrast terminals where dim text may become hard to read.
- Pair dimmed text with layout cues such as indentation, spacing, or labels.
- If styling support is weak, fall back to plain text with good structure rather than weak contrast.

Examples:

- `Last updated: 10:30` shown in dim text beneath a primary status
- helper hints like `Press / to filter` in a footer or status bar
- secondary metadata like environment, owner, or cache age

Fallback strategy:

- render the same text at normal weight
- preserve the lower visual priority through position, spacing, or wording

### Icon guidance

Use icons sparingly as scanning aids, not as required carriers of meaning.

- Use icons to support quick recognition for statuses, actions, or section types when they make the interface easier to scan.
- Prefer a small, reusable icon set instead of many decorative symbols.
- Pair every icon with a text label or surrounding text that makes the meaning explicit.
- Keep icon semantics consistent across the interface.
- Prefer simple, broadly supported Unicode symbols over unusual glyphs.
- Avoid icon-heavy layouts that look noisy or reduce alignment quality.
- Do not rely on icons alone for warnings, errors, success, or navigation state.
- Be careful with ambiguous symbols whose meaning may vary.
- If terminal or font support is uncertain, ensure the UI still works with plain text labels and no icons.

Recommended use cases:

- status indicators like success, warning, error, info
- compact section markers
- lightweight affordances in menus or lists
- empty-state or hint callouts when they improve scanning

Avoid using icons when:

- output is intended for scripting or parsing
- alignment and density matter more than ornament
- the symbol support of the environment is unknown
- the meaning is not obvious without explanation

Examples:

- `✓ Success` deployment finished
- `! Warning` config file missing optional section
- `i Info` using default profile
- `> Selected` daily-sync

Fallback strategy:

- replace icons with plain text labels like `Success`, `Warning`, `Info`, `Selected`
- prefer stable spacing so layouts remain readable without symbols

### Alignment and spacing

- Align repeated fields when that improves scanability.
- Use whitespace to separate groups of information.
- Avoid cramming too many sections into a single screen region.
- Keep indentation shallow and consistent.

### Spacing guidance

Use spacing deliberately to create hierarchy, rhythm, and breathing room.

- Use blank lines to separate major sections, not every individual line.
- Keep related labels and values visually close together.
- Use consistent vertical spacing rules across screens and commands.
- Prefer a small set of spacing patterns, such as none, single-line separation, or section breaks.
- Add horizontal padding inside bordered panels so content does not touch the border.
- Maintain consistent left margins for lists, bullets, and nested content.
- Use compact spacing for dense operational views and looser spacing for summaries or onboarding flows.
- Reduce spacing when terminal height is constrained, but do not collapse structure so far that scanning becomes harder.
- Avoid excessive blank space that pushes important information off screen.
- Avoid inconsistent spacing that makes similar sections feel unrelated.

Recommended defaults:

- one blank line between major sections
- no blank lines between tightly related rows in a short summary
- one space padding inside simple bordered panels when possible
- consistent indentation for nested content and examples

### Consistent indentation guidance

Use indentation to express structure predictably, not decoratively.

- Use the same indentation width for the same hierarchy level throughout a screen or command output.
- Keep nested items visually aligned with their siblings.
- Indent child content enough to show hierarchy clearly, but not so much that horizontal space is wasted.
- Prefer one simple indentation scheme across the app rather than changing between sections.
- Align wrapped lines under the start of the related content when possible.
- Keep bullets, secondary details, and nested metadata aligned consistently.
- In bordered layouts, apply indentation relative to the content area, not inconsistently against the outer frame.
- Avoid mixing tabs and spaces in generated terminal text layouts.
- Avoid deep nesting that creates staircase-shaped output.
- If a structure needs too much indentation to be readable, redesign the layout.

Recommended defaults:

- one indentation unit per hierarchy level
- a stable indentation width, such as 2 spaces or 4 spaces, used consistently
- wrapped detail lines aligned with the content they belong to

Examples:

```text
Project: atlas
  Environment: prod
  Jobs:
    - daily-sync
    - weekly-report
```

```text
Warning: config validation skipped because
         optional schema file was not found
```

## Border and box-drawing guidance

Use borders and box-drawing characters as structural aids, not decoration.

### When borders are a good fit

Use them when the user needs:

- bordered panels
- split-pane layouts
- dashboards
- status cards
- inspectors
- framed summaries
- grouping where plain whitespace is not enough

They are especially useful in TUIs with persistent regions such as:

- sidebar plus detail pane
- header, body, and footer layouts
- modal dialogs
- log panes
- bordered widgets

### When not to use them

Avoid or limit them when:

- output is primarily meant for scripting
- the layout is simple enough with headings and spacing alone
- the terminal width is constrained
- line wrapping would break the frame
- the visual border would compete with the content

For one-shot CLI output, prefer simple headings and alignment first.

### Square border guidance

Prefer standard Unicode box-drawing characters when the environment supports them.

Common characters:

- corners: `┌` `┐` `└` `┘`
- horizontal: `─`
- vertical: `│`
- tees: `├` `┤` `┬` `┴`
- cross: `┼`

Use a light, consistent style by default. Avoid mixing heavy and light box styles unless there is a strong reason.

### Rounded border guidance

Rounded Unicode borders can make layouts feel lighter and less rigid when used sparingly.

- Use rounded corners like `╭` `╮` `╰` `╯` for lightweight panels, dialogs, summaries, or polished TUI regions when supported.
- Prefer rounded borders for friendly or lightweight surfaces, not dense operational grids where square borders align more cleanly.
- Keep the border style consistent within a screen.
- If border joins or pane splits are needed, square box-drawing characters are often more practical than rounded corners.
- If compatibility is uncertain, provide a square-border or borderless fallback.

Recommended characters:

- corners: `╭` `╮` `╰` `╯`
- horizontal: `─`
- vertical: `│`

Prefer rounded borders mainly for standalone panels rather than complex grid compositions.

### Layout rules for borders

- Keep borders single-width and consistent.
- Use them to define meaningful regions, not every possible container.
- Preserve at least one space between border and content when rendering boxed text.
- Ensure titles are clear and short.
- Avoid nested boxes more than one or two levels deep.
- Test how borders behave with resizing and line wrapping.
- Prefer fixed, predictable widths for bordered panels when possible.

### Accessibility and compatibility considerations

- Do not assume all terminals or fonts render every Unicode character perfectly.
- If compatibility is uncertain, recommend a fallback mode using plain ASCII or borderless layout.
- Keep the interface understandable even if borders render poorly.
- Never make borders the only way section meaning is conveyed.
- Pair framed regions with headings or labels.

### Fallback strategy

When proposing or implementing bordered layouts, consider offering:

- Unicode bordered mode
- plain ASCII fallback such as `+`, `-`, `|`
- a minimal borderless mode

## Help, errors, and feedback

### Help text

Help should include:

- what the command does
- required inputs
- important flags
- a few realistic examples
- notes on defaults where relevant

Root help should help users discover the command set quickly.

### Errors

Good error messages:

- say what failed
- say why when known
- say what the user can do next
- avoid blamey or vague language

Prefer:

- `Error: config file not found at ./tool.yml`
- `Run 'tool init' to create one, or pass --config <path>`

Avoid:

- `Something went wrong`
- `Invalid input`

### Success and progress

- Confirm completed actions clearly.
- Show progress for slow tasks.
- For long-running work, provide status updates that do not overwhelm the user.
- End with a concise summary of result and next step.

## Prompt and interaction guidance

Use prompts when they reduce errors or setup friction, not as a substitute for API design.

Prompts should:

- be skippable
- have safe defaults when appropriate
- clearly indicate what is being asked
- avoid unnecessary branching
- not block automation

For destructive actions:

- allow confirmation prompts in interactive mode
- provide override flags like `--force` in automation mode

## TUI design guidance

When designing a full-screen terminal UI:

### Layout

- Use a clear visual hierarchy.
- Keep related information grouped.
- Reserve screen regions for navigation, content, and status.
- Avoid dense screens with too many simultaneous focal points.
- Use borders, dividers, or box-drawing characters only where they clarify region boundaries.

### Components that often work well

- tables
- lists
- sidebars
- tabs
- filters
- progress bars
- log panes
- status bars
- detail panels
- multi-step wizards
- bordered cards or panels where persistent grouping helps

### Interaction

- Every important action should be keyboard accessible.
- Make focus visible.
- Keep shortcuts memorable.
- Provide inline hints for important keys.
- Preserve orientation so users know where they are.

### Responsiveness and resizing

- Handle terminal resizing gracefully.
- Avoid layouts that break badly at smaller widths.
- Prioritize content readability over dense information packing.
- Collapse or simplify bordered layouts when space becomes limited.

## Accessibility guidance

- Never use color as the only signal.
- Use explicit text labels like `Error`, `Warning`, `Success`.
- Prefer clean output that screen readers can parse.
- Avoid overly animated or rapidly updating displays.
- Ensure interactive flows can be completed with keyboard input alone.
- Offer non-interactive alternatives where possible.
- Avoid relying only on visual frames to communicate hierarchy.

## Backward compatibility and scripting safety

When evolving a terminal app:

- avoid unnecessary breaking changes to command names
- avoid silent changes to parseable output
- version output formats if needed
- distinguish logs from data output
- be careful when changing default behaviors

If the user is building a tool others may script against, treat output stability as a product commitment.

## Recommended workflow

### 1. Frame the application type

Determine whether the right interface is:

- plain CLI
- semi-interactive CLI
- full-screen TUI

Explain why.

### 2. Define the task model

Identify:

- core user tasks
- frequency of use
- need for scripting
- need for persistent context
- risk of destructive actions

### 3. Design the command and interaction model

Specify:

- commands
- arguments
- flags
- prompts
- default behaviors
- machine-readable modes

### 4. Design output and feedback

Specify:

- default output patterns
- error message structure
- help structure
- progress behavior
- success summaries

### 5. Design text layout

Specify when to use:

- plain headings and spacing
- vertical and horizontal spacing rules
- indentation rules
- aligned fields
- tables
- dividers
- square or rounded borders
- bold labels
- dimmed secondary text
- icons
- syntax colors
- Unicode, ASCII, or borderless fallbacks

### 6. Add richer UI only where justified

If a TUI is appropriate, define:

- layout zones
- key components
- keyboard model
- focus behavior
- resize behavior
- accessibility considerations
- border and panel strategy

### 7. Produce actionable artifacts

Depending on the request, produce one or more of:

- a command tree
- UX copy examples
- an output spec
- a TUI layout spec
- a design checklist
- implementation guidance
- a review of an existing terminal app

## Output templates

### A. Terminal app recommendation

```markdown
# Terminal App Recommendation

- Interface type:
- Why this fits:
- Primary user tasks:
- Automation needs:
- Interaction risks:
- Layout strategy:
- Border strategy:
- Fallback strategy:
```

### B. Command model

```markdown
# Command Model

## Commands
## Arguments
## Flags
## Interactive behaviors
## Non-interactive alternatives
```

### C. Output and feedback spec

```markdown
# Output and Feedback Spec

## Default output
## Machine-readable output
## Help structure
## Error message pattern
## Success message pattern
## Progress behavior
## Layout, spacing, indentation, border, icon, and color rules
```

### D. TUI layout spec

```markdown
# TUI Layout Spec

## Screen regions
## Components
## Keyboard interactions
## Focus states
## Resize behavior
## Spacing, indentation, border, icon, and color strategy
## Accessibility notes
```

## Guidance for responses produced by this skill

When the user asks for terminal UI design, implementation guidance, or review:

- explicitly state whether a plain CLI, semi-interactive CLI, or TUI is appropriate
- explain whether borders, icons, bold labels, dimmed text, or syntax colors help materially
- specify spacing and indentation strategy when layout clarity depends on it
- mention compatibility or fallback strategy if styling support matters
- provide sample layouts when useful
- keep recommendations concrete and implementable

## Quality bar

A good result from this skill should:

- improve clarity
- reduce user confusion
- preserve scriptability where needed
- avoid unnecessary complexity
- make help and feedback concrete
- choose the right amount of interactivity for the task
- use spacing, indentation, borders, labels, icons, and colors only where they materially improve usability

Avoid:

- recommending a flashy TUI when a plain CLI is better
- relying on color alone
- mixing human chatter with parseable output
- inventing framework facts not provided by the user or repository
- vague UX advice without concrete command or output implications
- decorative borders or styling that do not help comprehension
