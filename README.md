# Agentic CLI

An educational Python CLI for experimenting with an agentic chat loop, YAML-based agent configuration, and local audit logging.

## What It Does

- Loads runtime settings from `.env`.
- Reads durable configuration from `./config` YAML files.
- Writes chat audit records and derived memory entries to `./state`.
- Sends chat messages to an OpenAI-compatible streaming chat completions endpoint.
- Can compare two strings by generating embeddings and computing cosine similarity.
- Can store embedded memory in a local Qdrant instance for semantic retrieval.
- Scores chat replies with configurable scorecards and stores the results in local YAML state.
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
AGENTIC_EMBEDDING_MODEL=text-embedding-3-small
AGENTIC_QDRANT_URL=http://localhost:6333
AGENTIC_SKILL_MAX_USER_MESSAGES=5
BRAVE_SEARCH_API_KEY=your-brave-search-api-key
AGENTIC_CONFIG_DIR=./config
AGENTIC_STATE_DIR=./state
```

Notes:

- `AGENTIC_API_BASE_URL` must point to an OpenAI-compatible chat completions endpoint root.
- `AGENTIC_MODEL` is the default model name. You can also set a model per agent in `config/agents/*.yaml`.
- `AGENTIC_EMBEDDING_MODEL` is the default model name for the `compare` command.
- `AGENTIC_QDRANT_URL` points to the local Qdrant endpoint used for embedded memory strategies.
- `AGENTIC_SKILL_MAX_USER_MESSAGES` controls how long an activated skill stays loaded before auto-offload.
- `BRAVE_SEARCH_API_KEY` is used by the `web_search` builtin tool and is sent as `X-Subscription-Token` to Brave Search.
- `config/` is the source of truth for user-maintained YAML configuration.
- `state/` is the source of truth for runtime audit logs and other transient persistence.
- `config/filesystem_whitelist.yaml` controls which local folders the container shell tool may bind-mount. Relative paths are resolved from the project root.

## Agent Config

Agent profiles live in `config/agents/` as YAML files.
Memory strategies live in `config/memory/` as YAML files.
Scorecards live in `config/scorecards/` as YAML files.
Guardrail sets live in `config/guardrails/` as YAML files.
MCP integration configs live in `config/integrations/` as YAML files.
The repository includes `config/integrations/documents.yaml` for the local documents server and `config/integrations/github.yaml` for the GitHub MCP server.
Skills are discovered from `./agents/skills`, `./.skills`, and `~/.agents/skills`.
Each skill lives in a directory named after the skill and contains a `SKILL.md` file with YAML frontmatter and Markdown instructions.

Each agent should define:

- `slug`
- `name`
- `default`
- `model`
- `tool_policy`
- `role`
- `boundaries`
- `dos`
- `donts`
- `behaviour`

The base system prompt lives in `config/base_system_prompt.yaml` and is injected into every call before the active agent profile.

Memory strategy links live on each agent profile in `memory_strategies`.
Scorecard links live on each agent profile in `scorecards`.
Guardrail set links live on each agent profile in `guardrail_sets`.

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
PYTHONPATH=src .venv/bin/python -m agentic_cli compare "foo" "bar"
PYTHONPATH=src .venv/bin/python -m agentic_cli new my_function
PYTHONPATH=src .venv/bin/python -m agentic_cli run my_function
PYTHONPATH=src .venv/bin/python -m agentic_cli mcp-server documents
PYTHONPATH=src .venv/bin/python -m agentic_cli scorecards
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
- `/tools` lists all tools and marks the ones enabled for the active agent.
- `/skills` lists all discovered skills.
- `/skills active` shows active skills.
- `/skill activate {name}` activates a skill.
- `/skill offload {name}` offloads a skill.
- `/prompt` prints the rendered system prompt for the active agent.
- `/memory` shows basic memory statistics for the active agent.
- `/close` derives closing memory and exits the CLI.

Tool policies are configured per agent using exact names or prefixes. A policy like `documents.` enables `document_create`, `document_read`, `document_update`, and `document_list` from the documents MCP server.
For MCP tools, use the fully qualified name or a prefix for the integration key. For example, `github.` enables every tool exposed by `config/integrations/github.yaml`.
The builtin skill tools are `skill_activate` and `skill_offload`; both are enabled for the shipped agents.
The container execution tool is `run_container_shell`. It runs commands in a disposable Docker container and bind-mounts the project root by default so it can write back into the repo.
You can pass `mount_dir` to use another local folder, but only folders listed in `config/filesystem_whitelist.yaml` are allowed.
The web search tool is `web_search`. It uses Brave Search's web search endpoint and returns a compact YAML summary of the results.

An MCP integration file looks like this:

```yaml
key: github
name: GitHub MCP
url: https://example.com/mcp
headers:
  Authorization: "Bearer ${GITHUB_PAT}"
```

Only HTTP and HTTPS MCP transports are supported. Stdio transport is intentionally skipped in this project.

The repository ships a local documents server integration:

```bash
PYTHONPATH=src .venv/bin/python -m agentic_cli mcp-server documents
```

It reads and writes YAML documents in `state/documents/` over HTTP and is enabled for all shipped agents through `documents.` policies.

Skill handling rules:

- All discovered skills are loaded at chat start as metadata.
- Activating a skill injects the full `SKILL.md` content into the system prompt.
- Activated skills auto-offload after `AGENTIC_SKILL_MAX_USER_MESSAGES` user turns.
- Skill state can be managed manually with `/skills`, `/skills active`, `/skill activate {name}`, and `/skill offload {name}`.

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
- `injection.top_k`
- `injection.score_thrshold`
- `embedded`

If `embedded: true`, the CLI writes vector records to Qdrant and uses semantic matches during memory injection.

Derived memory entries are written to `state/memory/<agent>/<strategy>/`.

Documents are stored in `state/documents/` as YAML files with document metadata and content.

## Guardrails

Guardrails validate user prompts before they are rendered, audited, sent to memory, or sent to the LLM.
Every guardrail set linked in the active agent profile is executed in order, and the first failing rule rejects the prompt immediately.

The default `default_input_safety` set blocks:

- email addresses
- base64-like encoded content
- whitespace-delimited strings longer than 32 characters
- prompts longer than 3000 characters
- configured German and English bad words
- valid IBAN numbers

## Scorecards

Scorecards evaluate each successful `on_llm_reply` event for agents that link them in `config/agents/*.yaml`.
The default `chat_quality` scorecard checks reply length, estimated or reported token usage, time to first token, tool usage, available tools, latency, and sampled content language.

Results are written to `state/scorecards/<agent>/<scorecard>/`.

Serve the local dashboard for the last 100 scorecard results:

```bash
PYTHONPATH=src .venv/bin/python -m agentic_cli scorecards --host 127.0.0.1 --port 8765
```

To run Qdrant locally:

```bash
docker compose up -d
```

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
