# Project rules

## Layout
| Path | Content |
| --- | --- |
| `backend/` | FastAPI app `feed`, background worker, Alembic migrations, tests |
| `comments/` | Separate FastAPI service for comments |
| `frontend/` | Next.js 15 App Router, TypeScript |
| `nginx/` | Entry proxy |
| `.cursor/rules/` | Detailed rules; read the ones matching the files you touch |

## Commands
- `make up` starts the whole stack on http://localhost:8080, `make down` stops it.
- `make test`, `make lint`, `make typecheck` must pass before a commit.
- Python packages are managed with `uv`, frontend packages with `npm`.

## Rules
- Code, comments and commit messages are in English; documents for readers are in Russian.
- Schema changes go through Alembic.
- Configuration comes from environment variables; new ones are added to `.env.example` and `docker-compose.yml`.
- Before a merge, go through `.cursor/rules/code-review-rules.mdc`.
