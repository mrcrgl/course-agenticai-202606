# Project Guidance

This repository is an educational Python project. Keep the code readable, maintainable, and easy to extend. Do not optimize for production-hardening unless a change explicitly needs it.

## Engineering Rules

- Prefer simple, explicit code over clever abstractions.
- Find stable abstractions early when they reduce duplication or clarify boundaries.
- Keep domain logic separate from CLI transport, filesystem access, and other I/O concerns.
- Reuse existing code before introducing new modules or dependencies.
- Preserve DRY principles, but do not force unrelated concepts into shared helpers.
- Keep modules small and purpose-driven.
- Read runtime settings from `.env` automatically at startup.
- Treat `./config` as the user-maintained YAML source of truth for models, prompts, and other durable configuration.
- Treat `./config/memory` as the user-maintained YAML source of truth for memory strategies.
- Treat `./config/scorecards` as the user-maintained YAML source of truth for scorecard definitions.
- Treat `./config/guardrails` as the user-maintained YAML source of truth for input guardrail sets.
- Treat `./config/integrations` as the user-maintained YAML source of truth for MCP server configs.
- Treat `./agents/skills`, `./.skills`, and `~/.agents/skills` as skill discovery roots. Each skill lives in a directory named by the skill name and contains a `SKILL.md` file in the documented format.
  `SKILL.md` must use YAML frontmatter followed by Markdown body content.
- Treat `./config/filesystem_whitelist.yaml` as the source of truth for bind-mountable local folders. Resolve relative paths from the project root.
- Treat `./state` as the runtime persistence area for audit logs, thread memory, and other transient system state.
- Treat `./state/scorecards` as the runtime persistence area for scored chat response quality results.
- When a memory strategy is embedded, use the configured local Qdrant endpoint for semantic storage and retrieval.
- Store documents in `./state/documents` through the dedicated documents MCP server and keep tool enablement in agent `tool_policy` values that match exact names or prefixes.
- For MCP integrations, support HTTP(S) only, expand `${ENV_VAR}` placeholders in header values, and keep stdio out of the tool layer.
- Load every discovered skill at chat start as metadata, inject active skills in full into the system prompt, and auto-offload active skills after the configured user-message limit for security.
- The container shell tool must run commands through ephemeral Docker containers (`--rm`) and bind-mount the project root by default so it can write back into the repo.
- The container shell tool may only mount folders allowed by `./config/filesystem_whitelist.yaml`.
- The web search tool must use Brave Search's web search endpoint with `X-Subscription-Token` from `BRAVE_SEARCH_API_KEY` in `.env`.
- Do not read or write durable config or runtime persistence outside `./config` and `./state` unless a change explicitly requires it.

## Architecture Expectations

- Treat the CLI as the outer layer.
- Keep reusable behavior in application or domain modules, not inside argument parsing code.
- Keep filesystem writes, imports, and environment-specific concerns isolated behind narrow functions.
- Add new commands by extending the command registry rather than wiring one-off entry points.
- Prefer one command module per feature or function area when the surface starts growing.
- For chat flows, keep prompt composition, transport, and audit logging in separate modules.
- For guardrail flows, keep check functions, set orchestration, and chat rejection behavior in separate modules.
- For scorecard flows, keep scoring rules, persistence, and dashboard transport in separate modules.
- Keep tool schemas, tool execution, and storage adapters separate from chat orchestration.

## Dependency Policy

- Use the Python standard library first.
- Add third-party dependencies only when they clearly improve the project and there is no reasonable built-in alternative.
- If a dependency is added, document why it exists and keep the dependency list minimal.
- Manage dependencies through `requirements.txt`.

## CLI Conventions

- Keep command handlers thin.
- Validate arguments at the command boundary.
- Return explicit exit codes from command handlers.
- Make help text concise and user-facing.
- Add a command only when it maps to a real capability or an obvious near-term extension point.

## Quality Bar

- Keep naming direct and domain-oriented.
- Favor small functions with clear responsibilities.
- Add tests when behavior is non-trivial or when a command changes filesystem state.
- When a change introduces a structural decision, record it in a short note near the code or in this file.

## Current Project Shape

- `src/agentic_cli/cli.py` should remain the CLI entrypoint.
- `src/agentic_cli/commands/` should contain command registration and command modules.
- `src/agentic_cli/functions/` should hold reusable agent-function implementations that commands can load or scaffold.
- `config/` stores user-editable YAML prompts, agent definitions, and other durable model configuration.
- `config/memory/` stores user-editable YAML memory strategy definitions.
- `state/` stores runtime artifacts such as chat audits, derived memory, and other ephemeral persistence.
- `requirements.txt` is the source of truth for dependencies.
