# AI Evolution Lab

A 34-round iterative AI product development log — building **Clarity**, an AI-powered decision journaling app, using Claude Code. Every round ships a real feature with before/after notes.

**Live:** http://101.47.159.90/ | Landing: http://101.47.159.90/landing

## What is this?

Each `round_NNN_*.md` file is one development round:
- What was built
- Prompts used
- Outcome and lessons

The `clarity-app/` folder is the actual app code, evolved across all 34 rounds.

## Rounds Overview

| Range | Theme |
|-------|-------|
| 000–005 | Baseline, persistence, landing, deployment |
| 006–010 | Shareable sessions, paywall, 4-lenses, DNA, timeline |
| 011–020 | Search, digest, onboarding, voice, dark mode, mobile, pricing |
| 021–034 | Micro-interactions, skeletons, copy, stats, heatmap, markdown, streaks |

## App Stack

- **clarity-app/** — FastAPI + SQLite + Gemini 2.5 Flash (streaming)
- **clarity-landing/** — marketing page
- **clarity-openclaw-integration/** — OpenClaw (Claude Code) agent integration
- Deployed on Volcengine ECS (Jakarta) — nginx → uvicorn :8765

## Run Locally

```bash
cd clarity-app
pip install fastapi uvicorn google-genai
uvicorn app:app --port 8765
```

## Lessons

- Ship every round — no "planning phases"
- Each round = one user-visible change
- Document as you go, not after

Built with [Claude Code](https://claude.ai/code).
