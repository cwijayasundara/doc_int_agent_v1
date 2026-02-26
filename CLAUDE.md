# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Backend
```bash
# Start backend (dev with hot reload)
cd backend && uvicorn app.main:app --reload --port 8000

# Install dependencies
cd backend && pip install -r requirements.txt

# Start Qdrant (required for vector search)
docker run -p 6333:6333 -p 6334:6334 qdrant/qdrant:latest
```

### Frontend
```bash
cd frontend && npm install
cd frontend && npm run dev          # dev server on :5173
cd frontend && npm run build        # production build (tsc + vite)
```

### Docker (all services)
```bash
docker compose up --build           # backend :8000, frontend :5173, qdrant :6333
```

### Environment
Copy `backend/.env.example` to `backend/.env` and set at minimum `OPENAI_API_KEY` and `LLAMA_CLOUD_API_KEY`.

## Architecture

### Dual-Deployment Provider Abstraction

The entire backend is provider-agnostic. Three interfaces (`backend/app/core/interfaces.py`) define contracts for parsing, vector search, and LLM. Concrete implementations live under `backend/app/providers/`. Swap stacks by changing three env vars:

| Interface | Dev Provider | Prod Provider |
|-----------|-------------|---------------|
| `DocumentParsingProvider` | `providers/parsing/llamaparse.py` | `providers/parsing/azure_doc_intel.py` |
| `VectorSearchProvider` | `providers/vector/qdrant.py` | `providers/vector/azure_search.py` |
| LLM/Embeddings | `providers/llm/openai_provider.py` | `providers/llm/azure_openai.py` |

`ProviderFactory` in `providers/config.py` instantiates the correct provider. All dependency injection flows through `backend/app/dependencies.py` (provider-level singletons) and `backend/app/api/dependencies.py` (service-level).

### Two-Phase Document Pipeline

The pipeline (`services/pipeline_service.py`) has a deliberate pause point:

**Phase 1** — `parse_document()`: Calls parsing provider, evaluates `aggregate_confidence` against threshold. If below threshold, document enters `PENDING_REVIEW` and processing stops. If above, it's `APPROVED`.

**Phase 2** — `process_approved_document()`: Runs only after approval (auto or manual). Uses `ParsingResult.active_content` (corrected content if human-edited, otherwise original). Steps: classify → extract → chunk → vectorize.

The `ParsingResult.active_content` property in `core/models.py` is the key mechanism ensuring corrections flow downstream.

### Confidence Scoring

- **Azure Doc Intelligence**: Native per-word/paragraph/table-cell scores. Weighted aggregate: `0.3*page + 0.5*paragraph + 0.2*table_cell`.
- **LlamaParse**: Heuristic — base 0.85, penalty for sparse pages, bonus for tables.
- Threshold is configurable at runtime via API and defaults to 0.85.

### Self-Evolving Retrieval Agent

Located in `backend/app/evolution/` and `backend/app/agent/`. A LangGraph `StateGraph` (`evolution/orchestrator.py`) runs this loop:

`run_batch → analyze → reflect → compress_memories → extract_skills → optimize_prompt → aggregate_metrics → [continue/end]`

- **State schemas**: `evolution/state.py` — `Trajectory` (dataclass), `GraderResult`, `AnalysisResult`, `EvolutionMetrics`, `OrchestratorState` (all TypedDicts).
- **Three graders** in `evolution/graders/`: retrieval_relevance (LLM), answer_accuracy (LLM), efficiency (rule-based with retrieval-tuned thresholds: 5s/30s latency, 5k/25k tokens).
- **Plateau detection**: Stops if avg_score improves <5% for 2 consecutive cycles.
- **Skills**: Extracted as `SKILL.md` files (YAML frontmatter + markdown body) into `data/skills/`.
- **Prompts**: Versioned as JSON in `data/prompts/` with lineage tracking.
- **Memory**: JSON-backed episodic/semantic store in `data/memory/` with Jaccard deduplication and consolidation.

The retrieval agent (`agent/retrieval_agent.py`) uses `create_react_agent` from LangGraph with three tools: `hybrid_search`, `get_document_metadata`, `rerank_results`.

### PE Domain Models

`core/pe_models.py` defines 13 `PEDocumentType` variants and 6 Pydantic extraction schemas (K1Tax, CapitalCall, DistributionNotice, QuarterlyReport, FinancialStatement, SubscriptionAgreement). `PE_SCHEMA_REGISTRY` maps doc types to schemas for automatic extraction. `PE_CLASSIFICATION_RULES` provides keyword-based rules used by the LLM classifier.

### Database

SQLAlchemy async with aiosqlite (`db/database.py`). Single `DocumentRow` table with JSON columns for `parsing_result`, `classification`, `extraction`, and `metadata` — chosen for flexibility over rigid schemas. Repository pattern in `db/repositories.py`.

### Frontend

React 18 + Vite + TypeScript. Key architectural decisions:
- **TipTap** (ProseMirror-based) for rich editing of parsed content with table support.
- **react-pdf** for original PDF display in side-by-side review.
- **TanStack Query** for all server state — hooks in `src/hooks/` wrap API calls from `src/api/`.
- **Recharts** for evolution dashboard visualizations.
- Routes defined in `src/App.tsx`, all wrapped in a shared `Layout` with sidebar navigation.

### API Structure

All endpoints under `/api/v1/`. Router in `api/v1/router.py` composes sub-routers. Two dependency files: `backend/app/dependencies.py` for provider singletons, `backend/app/api/dependencies.py` for service construction using those providers.
