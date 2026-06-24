# Agentic CLI

An educational Python CLI for experimenting with an agentic chat loop, YAML-based agent configuration, and local audit logging.

## What It Does

- Loads runtime settings from `.env`.
- Reads durable configuration from `./config` YAML files.
- Writes chat audit records and derived memory entries to `./state`.
- Sends chat messages to an OpenAI-compatible streaming chat completions endpoint.
- Lets you switch between short-slug agents such as `tutor` and `architect`.

## Requirements

- Python 3.10 or newer.
- A local virtual environment is recommended.
- An OpenAI-compatible API endpoint and API key if you want to run `chat` against a real model.

## Setup

Install dependencies:

```bash
.venv/bin/pip install -r requirements.txt
```

If you do not already have a virtual environment, create one first:

```bash
python3 -m venv .venv
```

## Configuration

The CLI reads settings automatically from `.env` in the project root.

Edit `.env` to match your environment:

```env
AGENTIC_API_BASE_URL=https://api.openai.com/v1
AGENTIC_API_KEY=your-api-key
AGENTIC_MODEL=gpt-4.1
AGENTIC_CONFIG_DIR=./config
AGENTIC_STATE_DIR=./state
```

Notes:

- `AGENTIC_API_BASE_URL` must point to an OpenAI-compatible chat completions endpoint root.
- `AGENTIC_MODEL` is the default model name. You can also set a model per agent in `config/agents/*.yaml`.
- `config/` is the source of truth for user-maintained YAML configuration.
- `state/` is the source of truth for runtime audit logs and other transient persistence.

## Agent Config

Agent profiles live in `config/agents/` as YAML files.
Memory strategies live in `config/memory/` as YAML files.

Each agent should define:

- `slug`
- `name`
- `default`
- `model`
- `role`
- `boundaries`
- `dos`
- `donts`
- `behaviour`

The base system prompt lives in `config/base_system_prompt.yaml` and is injected into every call before the active agent profile.

Memory strategy links live on each agent profile in `memory_strategies`.

The shipped examples are:

- `personal_assistant` as the default agent for practical help and task support.
- `tutor` for patient educational guidance.
- `architect` for boundary-driven design and maintainability reviews.

Both agents instruct the model not to rely on public knowledge.

## Usage

Run the CLI from the repository root:

```bash
PYTHONPATH=src .venv/bin/python -m agentic_cli --help
```

Available commands:

```bash
PYTHONPATH=src .venv/bin/python -m agentic_cli doctor
PYTHONPATH=src .venv/bin/python -m agentic_cli new my_function
PYTHONPATH=src .venv/bin/python -m agentic_cli run my_function
PYTHONPATH=src .venv/bin/python -m agentic_cli chat "Hello there"
```

### `doctor`

Checks the local Python runtime.

### `new`

Creates a new reusable function module under `src/agentic_cli/functions/`.

Example:

```bash
PYTHONPATH=src .venv/bin/python -m agentic_cli new summarize_notes
```

### `run`

Imports and runs a function module from `src/agentic_cli/functions/`.

The target module must expose a `run()` function.

### `chat`

Starts the streaming chat loop.

Examples:

```bash
PYTHONPATH=src .venv/bin/python -m agentic_cli chat "Explain the config layout"
PYTHONPATH=src .venv/bin/python -m agentic_cli chat --agent architect "Review the module boundaries"
```

If no message is passed, `chat` enters interactive mode:

```bash
PYTHONPATH=src .venv/bin/python -m agentic_cli chat
```

Type `exit` or `quit` to leave the loop.

Slash commands in interactive mode:

- `/?` shows available slash commands.
- `/agents` lists all configured agents.
- `/agent {slug}` switches the active agent and resets the current conversation context.
- `/prompt` prints the rendered system prompt for the active agent.
- `/memory` shows basic memory statistics for the active agent.
- `/close` derives closing memory and exits the CLI.

## Memory

Memory is derived and injected per agent. Only strategies linked in the active agent profile are used.

Each memory strategy defines:

- `schema.fields`
- `derivation.trigger`
- `derivation.prompt`
- `derivation.score_threshold`
- `retention.max_items`
- `retention.max_ttl`
- `retention.prune_strategy`
- `injection.last_n_entries`
- `injection.inject_as`

Derived memory entries are written to `state/memory/<agent>/<strategy>/`.

## Audit Logs

Every chat turn writes two YAML files under `state/audit/`:

- request file: `{unix timestamp}_req_{turn no}.yaml`
- response file: `{unix timestamp}_res_{turn no}.yaml`

These records capture the message payload, selected agent, active prompt context, and response outcome.

## Development Notes

- Keep the CLI thin and push reusable behavior into module-level services.
- Keep `./config` and `./state` as the only local persistence locations unless a change explicitly requires something else.
- Prefer standard library solutions first.
- Add dependencies only when they clearly improve the project and cannot be replaced cleanly.
