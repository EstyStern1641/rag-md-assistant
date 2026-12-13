# RAG over Agentic Coding md files

A RAG application that loads the md documentation files written by Agentic Coding tools
(Claude Code, GitHub Copilot) and answers questions about them.

## Data sources
From the `workshop-management` Angular project:
- Claude Code: `CLAUDE.md` and `docs/`
- GitHub Copilot: `.github/copilot-instructions.md` and `.github/docs/`

## Setup
```bash
uv sync
uv run create_index.py   # once
uv run prepare.py
uv run agent.py
```
