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
- Treat `./state` as the runtime persistence area for audit logs, thread memory, and other transient system state.
- Do not read or write durable config or runtime persistence outside `./config` and `./state` unless a change explicitly requires it.

## Architecture Expectations

- Treat the CLI as the outer layer.
- Keep reusable behavior in application or domain modules, not inside argument parsing code.
- Keep filesystem writes, imports, and environment-specific concerns isolated behind narrow functions.
- Add new commands by extending the command registry rather than wiring one-off entry points.
- Prefer one command module per feature or function area when the surface starts growing.
- For chat flows, keep prompt composition, transport, and audit logging in separate modules.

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
