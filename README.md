# Document Intelligence Platform v3

A production-grade document processing platform built for Private Equity (PE) customer onboarding. Upload documents (PDFs, Word, Excel), parse them with confidence scoring, review and correct low-confidence results via a rich side-by-side editor, classify into PE document types, extract structured data, chunk for vector search, and query with a self-evolving retrieval agent.

Supports **two deployment modes** — swap between local dev and Azure production by changing environment variables.

| Mode | Parsing | Vector DB | LLM |
|------|---------|-----------|-----|
| **Dev** | LlamaParse | Qdrant | OpenAI |
| **Prod** | Azure Document Intelligence | Azure AI Search | Azure OpenAI |

---

## Architecture

```mermaid
graph TB
    subgraph Frontend["React Frontend (Port 5173)"]
        FE["Vite + TipTap + react-pdf + TanStack Query"]
    end

    subgraph Backend["FastAPI Backend (Port 8000)"]
        subgraph Providers["Provider Abstraction Layer"]
            P1["Parsing: LlamaParse (dev) | Azure Doc Intelligence (prod)"]
            P2["Vector: Qdrant (dev) | Azure AI Search (prod)"]
            P3["LLM: OpenAI (dev) | Azure OpenAI (prod)"]
        end

        subgraph Pipeline["Document Pipeline"]
            DP["Parse → Confidence → Review → Classify → Extract → Chunk → Vectorize"]
        end

        subgraph Agent["Self-Evolving Retrieval Agent"]
            AG["run → grade → reflect → extract skill → optimize prompt"]
            AG2["3 graders: relevance, accuracy, efficiency"]
            AG3["Memory: episodic + semantic | Skills: SKILL.md files"]
        end

        DB["SQLite (async)"]
        LS["LangSmith (tracing)"]
    end

    subgraph VectorDB["Qdrant (Port 6333)"]
        VS["Vector Store"]
    end

    Frontend -->|REST API| Backend
    Pipeline --> Providers
    Agent --> Providers
    Backend --> VectorDB
```

---

## Document Processing Pipeline

```mermaid
flowchart TD
    UPLOADED --> PARSING
    PARSING --> ConfCheck{confidence >= threshold?}
    ConfCheck -->|YES| AUTO_APPROVED
    ConfCheck -->|NO| PENDING_REVIEW
    PENDING_REVIEW -->|User edits in TipTap\nthen approves| MANUALLY_APPROVED
    AUTO_APPROVED --> PROCESSING
    MANUALLY_APPROVED --> PROCESSING
    PROCESSING --> Classify
    PROCESSING --> Extract
    PROCESSING --> Chunk
    Classify --> Vectorize
    Extract --> Vectorize
    Chunk --> Vectorize
    Vectorize --> COMPLETED
```

**Key behavior:** When a document is approved (auto or manual), the pipeline uses `ParsingResult.active_content` — the human-corrected version if corrections were made, otherwise the original parsed content. This ensures all downstream steps (classify, extract, chunk, vectorize) operate on the best available content.

---

## PE Document Types

The platform classifies documents into 13 Private Equity document types:

| Type | Description | Extraction Schema |
|------|-------------|-------------------|
| K1_TAX | Schedule K-1 tax forms | Tax year, partnership details, income types, capital accounts |
| CAPITAL_CALL | Capital call notices | Fund name, call dates, amounts, wire instructions |
| DISTRIBUTION_NOTICE | Distribution notices | Distribution types, amounts, withholding taxes |
| QUARTERLY_REPORT | Fund performance reports | NAV, IRR, TVPI, DPI, RVPI, portfolio companies |
| FINANCIAL_STATEMENT | Audited/unaudited statements | Assets, liabilities, revenue, expenses, audit details |
| SUBSCRIPTION_AGREEMENT | Fund investment agreements | Investor details, commitment amount, accreditation |
| SIDE_LETTER | Specific investor terms | — |
| PPM | Private Placement Memoranda | — |
| LPA | Limited Partnership Agreements | — |
| INVESTOR_LETTER | Communications to investors | — |
| NAV_STATEMENT | Net Asset Value statements | — |
| WIRE_INSTRUCTIONS | Wire transfer instructions | — |
| OTHER | Unclassified documents | — |

### Classification & Extraction Design

The platform uses a two-stage LLM pipeline: first classify the document type, then extract structured fields using a type-specific Pydantic schema.

#### Classification Architecture

```mermaid
flowchart TD
    subgraph Input["Input"]
        Content["Document content\n(from ParsingResult.active_content)"]
    end

    subgraph Rules["PE_CLASSIFICATION_RULES (12 rules)"]
        R1["k1_tax: Schedule K-1 tax forms\nkeywords: schedule k-1, partner's share, form 1065..."]
        R2["capital_call: Capital call notices\nkeywords: capital call, drawdown notice, wire instructions..."]
        R3["distribution_notice: Distribution notices\nkeywords: distribution, return of capital, net distribution..."]
        R4["...9 more rules (quarterly_report, financial_statement,\nsubscription_agreement, side_letter, ppm, lpa,\ninvestor_letter, nav_statement, wire_instructions)"]
    end

    subgraph Service["ClassificationService"]
        Build["_build_classification_prompt()\n• System: 'You are a PE document classifier'\n• Document Types: rules with descriptions + keywords\n• Content: first 4000 chars of document"]
        LLM["llm.with_structured_output(_ClassificationOutput)\n.ainvoke(prompt)"]
        Output["_ClassificationOutput (Pydantic):\n• document_type: str\n• confidence: float (0.0-1.0)\n• reasoning: str"]
    end

    subgraph Result["Classification Result"]
        CR["Classification model:\n• document_type\n• confidence\n• reasoning"]
    end

    Content --> Build
    Rules --> Build
    Build --> LLM
    LLM --> Output
    Output --> CR
```

**Key design decisions:**

- **Keyword-assisted LLM classification**: Each `ClassificationRule` carries keywords (5-7 per type) that are included in the prompt as hints, improving accuracy without hard-coding a rule engine
- **Structured output enforcement**: `with_structured_output(_ClassificationOutput)` forces the LLM to return a valid Pydantic model — no parsing of free-text responses needed
- **Content truncation**: Only the first 4000 characters are sent to the LLM to keep classification fast and cost-effective while providing enough context
- **Pluggable rules**: The `classify()` method accepts optional custom rules, defaulting to `PE_CLASSIFICATION_RULES` — enabling future domain extension without modifying the service

#### ClassificationRule Model

```python
# core/interfaces.py
class ClassificationRule(BaseModel):
    label: str            # e.g., "k1_tax"
    description: str      # e.g., "Schedule K-1 tax forms from partnerships..."
    keywords: List[str]   # e.g., ["schedule k-1", "partner's share", "form 1065"]
```

All 12 PE rules are defined in `core/pe_models.py` as `PE_CLASSIFICATION_RULES`. Each rule maps a `PEDocumentType` enum value to its natural-language description and domain keywords.

#### LLM Prompt Construction

The prompt sent to the LLM follows this structure:

```
You are a Private Equity document classifier. Classify the following
document into one of the given types.

## Document Types
- k1_tax: Schedule K-1 tax forms from partnerships, showing partner's
  share of income, deductions, and credits (keywords: schedule k-1,
  k-1, partner's share, form 1065, tax year, ...)
- capital_call: Capital call notices requesting investors to fund
  committed capital (keywords: capital call, drawdown notice, ...)
  [... 10 more types ...]

## Document Content (first 4000 chars)
[truncated document text]

Respond with the document_type, a confidence score (0-1), and brief
reasoning.
```

#### Extraction Pipeline (Post-Classification)

Once a document is classified, the `ExtractionService` looks up the corresponding Pydantic schema from `PE_SCHEMA_REGISTRY` and uses the same `with_structured_output()` pattern:

```mermaid
flowchart TD
    subgraph ClassifyResult["Classification Result"]
        DocType["document_type = 'k1_tax'"]
    end

    subgraph Registry["PE_SCHEMA_REGISTRY (6 schemas)"]
        direction LR
        M1["k1_tax → K1TaxSchema\n(16 fields: tax_year, income types, capital accounts)"]
        M2["capital_call → CapitalCallSchema\n(14 fields: fund, dates, amounts, wire info)"]
        M3["distribution_notice → DistributionNoticeSchema\n(14 fields: types, amounts, withholding)"]
        M4["quarterly_report → QuarterlyReportSchema\n(15 fields: NAV, IRR, TVPI, portfolio)"]
        M5["financial_statement → FinancialStatementSchema\n(16 fields: assets, liabilities, audit)"]
        M6["subscription_agreement → SubscriptionAgreementSchema\n(14 fields: investor, commitment, accreditation)"]
    end

    subgraph Extract["ExtractionService.auto_extract()"]
        Lookup["PE_SCHEMA_REGISTRY.get(doc_type)"]
        Prompt["Build prompt:\n'Extract structured data from PE document'\n+ full document content"]
        LLM2["llm.with_structured_output(schema)\n.ainvoke(prompt)"]
        Dump["result.model_dump() → dict of fields"]
    end

    subgraph Output["ExtractionResult"]
        ER["fields: dict\nraw_fields: dict\nschema_name: str"]
    end

    DocType --> Lookup
    Registry --> Lookup
    Lookup --> Prompt
    Prompt --> LLM2
    LLM2 --> Dump
    Dump --> Output
```

**Schema coverage:** 6 of the 13 document types have extraction schemas. The remaining 7 (side_letter, ppm, lpa, investor_letter, nav_statement, wire_instructions, other) raise `ValueError` if extraction is attempted — the pipeline logs a warning and skips extraction for these types.

#### Example: K1 Tax Extraction Schema

```python
class K1TaxSchema(BaseModel):
    tax_year: Optional[str] = None
    partnership_name: Optional[str] = None
    partnership_ein: Optional[str] = None
    partner_name: Optional[str] = None
    partner_tin: Optional[str] = None
    partner_type: Optional[str] = None
    ordinary_business_income: Optional[float] = None
    net_rental_income: Optional[float] = None
    interest_income: Optional[float] = None
    dividends: Optional[float] = None
    royalties: Optional[float] = None
    net_short_term_capital_gain: Optional[float] = None
    net_long_term_capital_gain: Optional[float] = None
    net_section_1231_gain: Optional[float] = None
    other_income: Optional[float] = None
    guaranteed_payments: Optional[float] = None
    distributions: Optional[float] = None
    partner_capital_account_beginning: Optional[float] = None
    partner_capital_account_ending: Optional[float] = None
    partner_share_of_liabilities: Optional[float] = None
```

All fields are `Optional` — the LLM returns `null` for fields it cannot find in the document, avoiding hallucination of values.

#### End-to-End Classification + Extraction Flow

```mermaid
flowchart TD
    A["Document approved\n(auto or manual)"] --> B["PipelineService.process_approved_document()"]
    B --> C["content = parsing_result.active_content"]
    C --> D["ClassificationService.classify(content)"]
    D --> E{"Classification\nconfidence >= 0.5?"}
    E -->|YES| F["doc_type = result.document_type"]
    E -->|NO| G["doc_type = 'other'\n(low confidence fallback)"]
    F --> H{"PE_SCHEMA_REGISTRY\nhas schema for doc_type?"}
    G --> H
    H -->|YES| I["ExtractionService.auto_extract(content, doc_type)\n→ ExtractionResult with structured fields"]
    H -->|NO| J["Skip extraction\n(log warning, no schema for type)"]
    I --> K["Continue to chunking + vectorization"]
    J --> K
```

This two-stage design ensures:
1. **Classification is always attempted** for every approved document
2. **Extraction is schema-driven** — only runs when a Pydantic schema is registered for the classified type
3. **Graceful degradation** — unrecognized document types still proceed through chunking and vectorization, just without structured extraction
4. **Corrected content flows through** — both classification and extraction operate on `active_content`, incorporating any human corrections from the review workflow

---

## Self-Evolving Retrieval Agent

The retrieval agent follows a closed-loop self-improvement pattern using LangGraph:

```mermaid
flowchart LR
    run_batch --> analyze --> reflect --> compress_memories
    compress_memories --> extract_skills --> optimize_prompt --> aggregate_metrics
    aggregate_metrics --> PlateauCheck{improvement < 5%\nfor 2 cycles?}
    PlateauCheck -->|YES| STOP
    PlateauCheck -->|NO| run_batch
```

**Three graders evaluate each retrieval run:**
1. **Retrieval Relevance** (LLM judge) — Are the retrieved chunks relevant to the query?
2. **Answer Accuracy** (LLM judge) — Is the synthesized answer correct and complete?
3. **Efficiency** (rule-based) — Latency (ideal <5s), tokens (ideal <5k), steps (ideal <3)

**Classification:** successful (≥0.75), partial (≥0.50), failed (<0.50)

**Skills:** When a run scores ≥0.70, the system extracts the retrieval pattern as a reusable `SKILL.md` file stored in `data/skills/`.

**Prompts:** Failed runs trigger metaprompt-based optimization, creating a new versioned prompt in `data/prompts/`.

**Plateau detection:** Evolution stops automatically if average score improves less than 5% for 2 consecutive cycles.

---

## API Reference

### Documents
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Upload a document (multipart/form-data) |
| GET | `/api/v1/documents/` | List documents (filter by status, customer_id) |
| GET | `/api/v1/documents/stats` | Document counts by status |
| GET | `/api/v1/documents/{id}` | Get document details |
| GET | `/api/v1/documents/{id}/file` | Download original file |
| DELETE | `/api/v1/documents/{id}` | Delete document and all associated data |

### Review Workflow
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/documents/pending-review` | List documents needing review |
| GET | `/api/v1/documents/{id}/parsing` | Get parsing result with confidence data |
| PUT | `/api/v1/documents/{id}/parsing/correct` | Submit human corrections |
| POST | `/api/v1/documents/{id}/approve` | Approve and trigger downstream pipeline |
| POST | `/api/v1/documents/{id}/reject` | Reject and reset for re-parsing |
| GET | `/api/v1/documents/settings/confidence-threshold` | Get current threshold |
| PUT | `/api/v1/documents/settings/confidence-threshold` | Update threshold (0.0-1.0) |

### Processing
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/{id}/parse` | Parse document |
| POST | `/api/v1/documents/{id}/classify` | Classify document type |
| POST | `/api/v1/documents/{id}/extract` | Extract structured data |
| POST | `/api/v1/documents/{id}/chunk` | Split into semantic chunks |
| POST | `/api/v1/documents/{id}/process` | Run full pipeline |
| POST | `/api/v1/documents/{id}/reprocess` | Re-run full pipeline |

### Search & Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/search/hybrid` | Hybrid semantic + keyword search |
| POST | `/api/v1/search/chat` | Conversational Q&A with RAG |
| POST | `/api/v1/search/rerank` | Rerank search results |

### Evolution
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/evolution/start` | Start background evolution cycle |
| GET | `/api/v1/evolution/status` | Current cycle status |
| GET | `/api/v1/evolution/metrics` | Historical per-cycle metrics |
| GET | `/api/v1/evolution/skills` | List learned skills |
| GET | `/api/v1/evolution/skills/{id}` | Get skill content |
| GET | `/api/v1/evolution/prompts` | List prompt versions |
| GET | `/api/v1/evolution/prompts/{version}` | Get prompt version |

### Health
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health/` | Health check |
| GET | `/api/v1/health/providers` | Current provider configuration |

---

## Project Structure

```
doc_intelligence_v3/
├── backend/
│   ├── app/
│   │   ├── main.py                          # FastAPI entry point
│   │   ├── dependencies.py                  # DI with provider factory
│   │   ├── core/
│   │   │   ├── models.py                    # Domain models (Document, ParsedResult, etc.)
│   │   │   ├── pe_models.py                 # PE document types + extraction schemas
│   │   │   ├── interfaces.py                # Protocol classes
│   │   │   └── exceptions.py                # Custom exceptions
│   │   ├── providers/
│   │   │   ├── config.py                    # ProviderConfig + ProviderFactory
│   │   │   ├── parsing/
│   │   │   │   ├── base.py                  # DocumentParsingProvider protocol
│   │   │   │   ├── llamaparse.py            # LlamaParse (dev) — heuristic confidence
│   │   │   │   └── azure_doc_intel.py       # Azure Doc Intelligence (prod) — native confidence
│   │   │   ├── vector/
│   │   │   │   ├── base.py                  # VectorSearchProvider protocol
│   │   │   │   ├── qdrant.py                # Qdrant (dev) — dense search
│   │   │   │   └── azure_search.py          # Azure AI Search (prod) — hybrid BM25+HNSW+RRF
│   │   │   └── llm/
│   │   │       ├── base.py                  # LLMProvider protocol
│   │   │       ├── openai_provider.py       # OpenAI (dev)
│   │   │       └── azure_openai.py          # Azure OpenAI (prod)
│   │   ├── services/
│   │   │   ├── storage_service.py           # Local filesystem storage
│   │   │   ├── classification_service.py    # LLM-based PE document classifier
│   │   │   ├── extraction_service.py        # LangChain function-calling extractor
│   │   │   ├── chunking_service.py          # Two-phase semantic chunking
│   │   │   ├── review_service.py            # Confidence threshold + review workflow
│   │   │   ├── pipeline_service.py          # Pipeline orchestrator
│   │   │   └── schema_service.py            # Dynamic PE schema registry
│   │   ├── api/v1/
│   │   │   ├── router.py                    # API router
│   │   │   ├── dependencies.py              # API-level DI
│   │   │   └── endpoints/
│   │   │       ├── documents.py             # Upload, list, get, delete
│   │   │       ├── review.py                # Review workflow endpoints
│   │   │       ├── processing.py            # Parse, classify, extract, chunk
│   │   │       ├── search.py                # Hybrid search + conversational Q&A
│   │   │       ├── schemas.py               # Schema CRUD
│   │   │       ├── evolution.py             # Evolution management
│   │   │       └── health.py                # Health check
│   │   ├── agent/
│   │   │   ├── retrieval_agent.py           # PE retrieval agent (3 tools)
│   │   │   ├── prompt_store.py              # Versioned prompt persistence
│   │   │   └── prompts.py                   # PE-domain retrieval prompts
│   │   ├── evolution/
│   │   │   ├── state.py                     # LangGraph state schemas
│   │   │   ├── orchestrator.py              # Evolution loop (LangGraph StateGraph)
│   │   │   ├── analyzer.py                  # Trajectory analysis pipeline
│   │   │   ├── skill_extractor.py           # SKILL.md extraction + management
│   │   │   ├── prompt_optimizer.py          # Metaprompt-based optimization
│   │   │   └── graders/
│   │   │       ├── retrieval_relevance.py   # LLM judge: chunk relevance
│   │   │       ├── answer_accuracy.py       # LLM judge: answer quality
│   │   │       └── efficiency.py            # Rule-based: latency, tokens, steps
│   │   ├── memory/
│   │   │   ├── store.py                     # JSON-backed episodic/semantic memory
│   │   │   ├── reflection.py                # Post-run LLM reflection
│   │   │   └── compression.py               # Deduplication + consolidation
│   │   └── db/
│   │       ├── database.py                  # SQLAlchemy async + SQLite
│   │       └── repositories.py              # Document repository (CRUD)
│   ├── data/                                # Runtime artifacts (gitignored)
│   │   ├── skills/                          # Learned SKILL.md files
│   │   ├── prompts/                         # Versioned prompt JSON files
│   │   └── memory/
│   │       ├── episodic/
│   │       └── semantic/
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.tsx                          # Routes
│   │   ├── main.tsx                         # Entry point
│   │   ├── api/                             # Axios API clients
│   │   ├── components/
│   │   │   ├── layout/                      # Sidebar + Layout
│   │   │   ├── upload/                      # Drag-and-drop file upload
│   │   │   ├── DocumentViewer/              # Side-by-side PDF + parsed content
│   │   │   ├── RichEditor/                  # TipTap editor with tables
│   │   │   ├── ReviewWorkflow/              # Queue, actions, diff, history
│   │   │   └── search/                      # Search bar, results, chat
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx                # Stats + quick actions
│   │   │   ├── Upload.tsx                   # File upload interface
│   │   │   ├── Documents.tsx                # Document list with filters
│   │   │   ├── DocumentDetail.tsx           # Tabbed detail view
│   │   │   ├── ReviewPage.tsx               # Side-by-side review + approve/reject
│   │   │   ├── Search.tsx                   # Search + chat tabs
│   │   │   ├── EvolutionDashboard.tsx       # Metrics charts, skills, prompts
│   │   │   └── Settings.tsx                 # Confidence threshold + provider config
│   │   ├── hooks/                           # TanStack Query hooks
│   │   └── types/                           # TypeScript interfaces
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── Dockerfile
└── docker-compose.yml
```

---

## Getting Started

### Prerequisites

- **Python 3.12+**
- **Node.js 20+** and npm
- **Docker** and Docker Compose (for Qdrant)
- **API Keys:** At minimum, an OpenAI API key and a LlamaCloud API key for the dev stack

### Option 1: Docker Compose (Recommended)

This starts all three services (backend, frontend, Qdrant) with a single command.

**1. Configure environment variables:**

```bash
cd backend
cp .env.example .env
```

Edit `backend/.env` with your API keys:

```env
# Required for dev mode
OPENAI_API_KEY=sk-...
LLAMA_CLOUD_API_KEY=llx-...

# These defaults work with Docker Compose
QDRANT_URL=http://qdrant:6333
PARSING_PROVIDER=llamaparse
VECTOR_PROVIDER=qdrant
LLM_PROVIDER=openai
PARSING_CONFIDENCE_THRESHOLD=0.85
```

**2. Start all services:**

```bash
cd ..  # back to project root
docker compose up --build
```

**3. Access the application:**

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| Qdrant Dashboard | http://localhost:6333/dashboard |

### Option 2: Local Development (without Docker)

Run each service individually for a faster development cycle with hot reload.

**1. Start Qdrant:**

```bash
docker run -p 6333:6333 -p 6334:6334 qdrant/qdrant:latest
```

**2. Set up the backend:**

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys (see above)

# Start the backend (with hot reload)
uvicorn app.main:app --reload --port 8000
```

**3. Set up the frontend:**

```bash
cd frontend

# Install dependencies
npm install

# Start development server (with hot reload)
npm run dev
```

**4. Access the application:**

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |

---

## Configuration

All configuration is done through environment variables. The backend reads from `backend/.env`.

### Provider Selection

Switch between dev and prod stacks by changing three variables:

```env
# Dev stack (default)
PARSING_PROVIDER=llamaparse
VECTOR_PROVIDER=qdrant
LLM_PROVIDER=openai

# Prod stack (Azure)
PARSING_PROVIDER=azure_doc_intelligence
VECTOR_PROVIDER=azure_search
LLM_PROVIDER=azure_openai
```

### Dev Stack (LlamaParse + Qdrant + OpenAI)

```env
LLAMA_CLOUD_API_KEY=llx-...
LLAMA_PARSE_TIER=agentic            # Options: cost_effective, agentic, agentic_plus, fast

QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=pe_documents

OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

### Prod Stack (Azure)

```env
AZURE_DOC_INTEL_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
AZURE_DOC_INTEL_KEY=...

AZURE_SEARCH_ENDPOINT=https://your-search.search.windows.net
AZURE_SEARCH_KEY=...
AZURE_SEARCH_INDEX=pe-documents

AZURE_OPENAI_ENDPOINT=https://your-openai.openai.azure.com/
AZURE_OPENAI_KEY=...
AZURE_OPENAI_DEPLOYMENT=gpt-4o-mini
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
AZURE_OPENAI_API_VERSION=2024-12-01-preview
```

### Confidence Threshold

The confidence threshold controls automatic approval vs. human review:

```env
PARSING_CONFIDENCE_THRESHOLD=0.85   # 0.0 to 1.0
```

- **>= threshold:** Document is auto-approved, pipeline continues immediately
- **< threshold:** Document enters `PENDING_REVIEW` status for human review
- Can also be changed at runtime via `PUT /api/v1/documents/settings/confidence-threshold`

### LangSmith Tracing (Optional)

```env
LANGSMITH_API_KEY=lsv2_...
LANGSMITH_PROJECT=doc-intelligence-v3
LANGCHAIN_TRACING_V2=true
```

---

## Usage Walkthrough

### 1. Upload a Document

```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "file=@quarterly_report_q3.pdf" \
  -F "customer_id=investor-001"
```

Or use the Upload page in the frontend UI.

### 2. Process the Document

```bash
# Run full pipeline (parse → review check → classify → extract → chunk → vectorize)
curl -X POST http://localhost:8000/api/v1/documents/{document_id}/process
```

If the parsing confidence is below the threshold, the document will enter `PENDING_REVIEW` status.

### 3. Review (if needed)

Open the **Review** page in the frontend. You'll see a side-by-side view:
- **Left panel:** Original PDF rendered with react-pdf
- **Right panel:** Parsed content in an editable TipTap rich text editor

Low-confidence sections are highlighted in yellow/orange. Edit the content, then click **Approve & Continue** to trigger downstream processing.

### 4. Search Documents

```bash
# Hybrid search
curl -X POST http://localhost:8000/api/v1/search/hybrid \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the fund NAV for Q3?", "customer_id": "investor-001", "top_k": 10}'

# Conversational Q&A
curl -X POST http://localhost:8000/api/v1/search/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Compare the IRR across the last 4 quarters", "customer_id": "investor-001"}'
```

### 5. Run Evolution (Optional)

Train the retrieval agent to improve over time:

```bash
curl -X POST http://localhost:8000/api/v1/evolution/start \
  -H "Content-Type: application/json" \
  -d '{
    "queries": [
      "What is the total committed capital?",
      "Summarize the latest K-1 tax distribution",
      "What are the management fees for this quarter?"
    ],
    "max_cycles": 3
  }'
```

Monitor progress on the **Evolution Dashboard** in the frontend, or via:

```bash
curl http://localhost:8000/api/v1/evolution/metrics
curl http://localhost:8000/api/v1/evolution/skills
```

---

## Frontend Pages

| Page | Path | Description |
|------|------|-------------|
| Dashboard | `/` | Stats cards, recent documents, quick actions |
| Upload | `/upload` | Drag-and-drop file upload with customer ID |
| Documents | `/documents` | Filterable document list with status badges and confidence scores |
| Document Detail | `/documents/:id` | Tabs: Parsed Content, Classification, Extraction, Chunks |
| Review | `/review` | Queue of documents pending review |
| Review Detail | `/review/:id` | Side-by-side PDF viewer + TipTap editor with approve/reject |
| Search | `/search` | Hybrid search results + conversational chat tabs |
| Evolution | `/evolution` | Line/bar charts for metrics, learned skills table, prompt versions |
| Settings | `/settings` | Confidence threshold slider, provider configuration display |

---

## Confidence Scoring

### Azure Document Intelligence (Production)

Uses **native per-element confidence scores** from the Azure API:

- Per-word, per-paragraph, per-table-cell, per-page scores
- Aggregate: `0.3 × mean(page) + 0.5 × mean(paragraph) + 0.2 × mean(table_cell)`

### LlamaParse (Development)

Uses **heuristic confidence** (LlamaParse doesn't provide native scores):

- Base score: 0.85
- Penalty: -0.15 if avg chars/page < 200 (sparse content)
- Bonus: +0.05 if tables detected (structured content)
- All page confidences set to the aggregate heuristic value

### UI Visualization

| Score | Level | Color |
|-------|-------|-------|
| ≥ 0.90 | HIGH | Green |
| ≥ 0.70 | MEDIUM | Yellow |
| < 0.70 | LOW | Red |

---

## Low-Level Design

### 1. Provider Abstraction Layer

The platform uses a **Protocol + Factory** pattern to support two deployment stacks (dev and prod) through a single codebase.

```mermaid
flowchart LR
    subgraph ProviderConfig["ProviderConfig (pydantic-settings)"]
        PP["parsing_provider: llamaparse | azure_doc_intelligence"]
        VP["vector_provider: qdrant | azure_search"]
        LP["llm_provider: openai | azure_openai"]
        CREDS["(all credentials as fields)"]
    end

    subgraph ProviderFactory
        GP["get_parser()"]
        GV["get_vector_store()"]
        GL["get_llm()"]
        GE["get_embeddings()"]
    end

    ProviderConfig --> ProviderFactory
    GP -->|llamaparse| LlamaParse
    GP -->|azure| AzureDocIntel
    GV -->|qdrant| QdrantProvider
    GV -->|azure_search| AzureSearchProvider
    GL -->|openai| ChatOpenAI
    GL -->|azure_openai| AzureChatOpenAI
```

**Key design decisions:**

- `ProviderConfig` extends `pydantic_settings.BaseSettings` — all values loaded from env vars / `.env` file with no prefix
- `ProviderFactory` uses **lazy imports** — Azure SDKs are only imported when the Azure provider is selected, avoiding unnecessary dependencies in dev mode
- Both parsing providers implement the same async `parse(file_path) -> ParsedResult` interface
- Both vector providers implement the same async `upsert/search/delete` interface
- LLM providers return `langchain_core.language_models.BaseChatModel` instances, ensuring compatibility with all LangChain features (`with_structured_output`, `ainvoke`, tool binding)

### 2. Domain Model Layer

All domain models are Pydantic v2 `BaseModel` subclasses defined in `core/models.py`.

```mermaid
classDiagram
    class Document {
        +str id
        +str filename
        +str file_path
        +str file_type
        +int file_size
        +DocumentStatus status
        +str customer_id
        +ParsingResult parsing_result
        +dict classification
        +dict extraction
        +int chunk_count
    }

    class ParsingResult {
        +str document_id
        +str original_content
        +str corrected_content
        +float aggregate_confidence
        +list~float~ page_confidences
        +str status
        +active_content() str
    }

    class ParsedResult {
        +str content_markdown
        +str content_html
        +str raw_text
        +list~PageResult~ pages
        +list~TableResult~ tables
        +float aggregate_confidence
        +dict field_confidences
        +list~float~ page_confidences
        +dict metadata
    }

    class DocumentStatus {
        <<enumeration>>
        UPLOADED
        PARSING
        PENDING_REVIEW
        APPROVED
        PROCESSING
        COMPLETED
        ERROR
    }

    Document --> ParsingResult
    Document --> DocumentStatus
    ParsingResult ..> ParsedResult : created from
```

**`ParsingResult.active_content` property** is the critical design element — it transparently returns human-corrected content when available, ensuring all downstream services (classify, extract, chunk) automatically use the best content without conditional logic.

### 3. Two-Phase Pipeline Design

`PipelineService` orchestrates the entire document processing workflow through composition of specialized services.

```python
# PipelineService.__init__ composes these services:
self.review_service    = ReviewService(config)          # confidence evaluation
self.classification    = ClassificationService(llm)     # LLM-based doc type classification
self.extraction        = ExtractionService(llm)         # structured field extraction
self.chunking          = ChunkingService(embeddings)    # semantic chunking
self.storage           = StorageService()               # filesystem operations
```

**Phase 1 — Parse + Confidence Gate:**

```mermaid
flowchart TD
    A["parse_document(document)"] --> B["parser.parse(file_path)"]
    B -->|"LlamaParse or Azure Doc Intel"| C["ParsedResult"]
    C --> D["review_service.evaluate_confidence()"]
    D --> E{"confidence >= threshold\n(default 0.85)?"}
    E -->|YES| F["status = auto_approved\ndocument.status = APPROVED"]
    E -->|NO| G["status = pending_review\ndocument.status = PENDING_REVIEW\n(pipeline PAUSES)"]
    F --> H["return ParsingResult"]
    G --> H
```

**Phase 2 — Post-Approval Processing:**

```mermaid
flowchart TD
    A["process_approved_document(document, parsing_result)"] --> B["content = parsing_result.active_content\n(corrected if edited, else original)"]
    B --> C["1. Classify\nclassification_service.classify(content)\nllm.with_structured_output(_ClassificationOutput)"]
    C --> D["2. Extract\nextraction_service.auto_extract(content, doc_type)\nPE_SCHEMA_REGISTRY → Pydantic schema"]
    D --> E["3. Chunk\nchunking_service.chunk(content, doc_id)\nHeaders → Paragraphs → PE categories"]
    E --> F["4. Vectorize\nvector_store.upsert(chunks, doc_id)\nQdrant: cosine | Azure: HNSW"]
    F --> G["document.status = COMPLETED"]
```

### 4. Confidence Scoring Algorithms

**Azure Document Intelligence** — native per-element scores:

```mermaid
flowchart LR
    W["Per-word confidence"] -->|mean per page| PS["page_score"]
    P["Per-paragraph confidence"] -->|mean| PaS["paragraph_score"]
    T["Per-table-cell confidence"] -->|mean| TS["table_cell_score"]
    PS -->|"× 0.3"| AGG["Aggregate confidence"]
    PaS -->|"× 0.5 (highest weight)"| AGG
    TS -->|"× 0.2"| AGG
    AGG --> CLAMP["Clamped to 0.0 - 1.0\nDefault 0.9 when no scores available"]
```

**LlamaParse** — heuristic confidence (no native scores):

```mermaid
flowchart TD
    BASE["Base confidence = 0.85"] --> CHECK1{"chars_per_page < 200?"}
    CHECK1 -->|YES| PEN["-0.15 penalty\n(sparse content)"]
    CHECK1 -->|NO| CHECK2{"tables detected?"}
    PEN --> CHECK2
    CHECK2 -->|YES| BON["+0.05 bonus\n(structured content)"]
    CHECK2 -->|NO| FINAL["Final score"]
    BON --> FINAL
    FINAL --> CLAMP["Clamped to 0.0 - 1.0\nAll page confidences = uniform aggregate"]
```

### 5. Classification Service

Uses LangChain's `with_structured_output()` to force the LLM into a Pydantic schema:

```mermaid
flowchart TD
    A["ClassificationService.classify(content, rules?)"] --> B["rules default to\nPE_CLASSIFICATION_RULES\n(13 doc types with keywords)"]
    B --> C["Build prompt:\nPE document classifier +\nDocument Types + Content (4000 chars)"]
    C --> D["llm.with_structured_output\n(_ClassificationOutput).ainvoke(prompt)"]
    D --> E["_ClassificationOutput:\n- document_type: str\n- confidence: float\n- reasoning: str"]
    E --> F["Return Classification"]
```

### 6. Extraction Service

Uses the same `with_structured_output()` pattern but with **dynamic schemas** from the PE schema registry:

```mermaid
flowchart TD
    A["ExtractionService.auto_extract(content, doc_type)"] --> B{"PE_SCHEMA_REGISTRY\nlookup by doc_type"}
    B -->|K1_TAX| S1["K1TaxSchema"]
    B -->|CAPITAL_CALL| S2["CapitalCallSchema"]
    B -->|DISTRIBUTION_NOTICE| S3["DistributionNoticeSchema"]
    B -->|QUARTERLY_REPORT| S4["QuarterlyReportSchema"]
    B -->|FINANCIAL_STATEMENT| S5["FinancialStatementSchema"]
    B -->|SUBSCRIPTION_AGREEMENT| S6["SubscriptionAgreementSchema"]
    S1 & S2 & S3 & S4 & S5 & S6 --> C["llm.with_structured_output(schema).ainvoke(prompt)\n(LLM forced to return matching Pydantic fields)"]
    C --> D["ExtractionResult\nfields=result.model_dump()"]
```

If no schema is registered for the doc type (e.g., SIDE_LETTER, PPM), extraction is skipped with a warning.

### 7. Chunking Service

Two-phase structure-aware chunking with PE domain knowledge:

```mermaid
flowchart TD
    Input["Document content (markdown)"] --> Phase1

    subgraph Phase1["Phase 1: Header-based splitting"]
        H1["Match markdown headers: # ## ### ####"]
        H1 --> H2["Split at header boundaries"]
        H2 --> H3["Produce structure-aligned sections"]
    end

    Phase1 --> SizeCheck{"Section > max_chunk_size\n(2000 chars)?"}
    SizeCheck -->|YES| Phase2
    SizeCheck -->|NO| Meta

    subgraph Phase2["Phase 2: Paragraph splitting"]
        P1["Split on double-newline boundaries"]
        P1 --> P2["Accumulate until max_chunk_size"]
        P2 --> P3["Overlap: last paragraph carried to next chunk (50 chars)"]
    end

    Phase2 --> Meta

    subgraph Meta["Chunk Metadata"]
        M1["id: document_id_chunk_index"]
        M2["chunk_type: section | text"]
        M3["category: PE keyword classification\ncapital_call, distribution, tax_information, etc."]
        M4["page_numbers: from Page N patterns"]
    end
```

### 8. Vector Store Providers

**Qdrant (Dev) — Dense cosine search:**

```mermaid
flowchart TD
    subgraph Setup["Collection Setup (auto-created)"]
        S1["Vector dimension: 1536\nDistance: Cosine"]
    end

    subgraph Upsert["Upsert Flow"]
        U1["embeddings.aembed_documents(texts)"] --> U2["1536-dim vectors"]
        U2 --> U3["PointStruct\nid=hash(chunk_id) % 2^63\nvector + payload"]
        U3 --> U4["client.upsert(collection, points)"]
    end

    subgraph Search["Search Flow"]
        Q1["embeddings.aembed_query(query)"] --> Q2["1536-dim vector"]
        Q2 --> Q3["Build Filter\nFieldCondition(key, MatchValue)"]
        Q3 --> Q4["client.search(collection, vector, filter, top_k)"]
        Q4 --> Q5["Scored hits → SearchResult[]"]
    end
```

**Azure AI Search (Prod) — Hybrid BM25 + HNSW + RRF + Semantic Ranking:**

```mermaid
flowchart TD
    subgraph Index["Index Schema (auto-created)"]
        I1["id: String (key)"]
        I2["chunk_id, document_id: String (filterable)"]
        I3["content: SearchableField\n(analyzer: en.microsoft → BM25)"]
        I4["embedding: Collection(Single)\n(HNSW profile, 1536 dims)"]
    end

    subgraph HybridSearch["Hybrid Search Flow"]
        Q["Query"] --> BM25["BM25 full-text search\nsearch_text=query"]
        Q --> HNSW["HNSW vector search\nVectorizedQuery(k=top_k)"]
        Q --> Filter["OData filter\ndocument_id eq 'abc'"]
        BM25 --> RRF["Reciprocal Rank Fusion (RRF)"]
        HNSW --> RRF
        Filter --> RRF
        RRF --> Semantic["Semantic Ranking\n(transformer-based reranker, top 50)"]
        Semantic --> Results["SearchResult[]"]
    end
```

### 9. Dependency Injection

Two-layer DI separates infrastructure from application logic:

```mermaid
flowchart LR
    subgraph Layer1["Layer 1: Provider DI (dependencies.py)"]
        GC["@lru_cache\nget_config() → ProviderConfig"]
        GF["@lru_cache\nget_factory() → ProviderFactory"]
        GPa["get_parser() → Parser"]
        GVS["get_vector_store() → VectorStore"]
        GLM["get_llm() → BaseChatModel"]
        GEM["get_embeddings() → Embeddings"]
        GC --> GF
        GF --> GPa & GVS & GLM & GEM
    end

    subgraph Layer2["Layer 2: Service DI (api/dependencies.py)"]
        GPS["get_pipeline_service()\n→ PipelineService"]
        GRS["get_review_service()\n→ ReviewService"]
    end

    GPa & GVS & GLM & GEM --> GPS
    GC --> GRS
```

`@lru_cache` ensures `ProviderConfig` and `ProviderFactory` are singletons — only one Qdrant/Azure connection is created per process.

### 10. Self-Evolving Retrieval Agent

**RetrievalAgent** wraps a LangGraph `create_react_agent` with three PE-specific tools:

```mermaid
classDiagram
    class RetrievalAgent {
        +BaseChatModel llm
        +VectorSearchProvider vector_store
        +PromptStore prompt_store
        +MemoryStore memory_store
        +MemorySaver checkpointer
        +invoke(query, customer_id?, thread_id?) ChatResponse
        +stream(query, customer_id?, thread_id?)
        +rebuild_agent()
    }

    class Tools {
        +hybrid_search(query, customer_id?, doc_types?, top_k) JSON
        +get_document_metadata(document_id) JSON
        +rerank_results(query, chunk_ids) JSON
    }

    class ChatResponse {
        +str answer
        +list~SearchResult~ sources
        +str conversation_id
    }

    RetrievalAgent --> Tools : binds via closure
    RetrievalAgent --> ChatResponse : returns
    RetrievalAgent --> PromptStore : reads system prompt
    RetrievalAgent --> MemoryStore : injects memory context
```

**invoke() flow:** Prepends `[Customer: {id}]` to message → `agent.invoke({messages: [HumanMessage]}, config={thread_id})` → extracts final `AIMessage.content` as answer → extracts `SearchResults` from `hybrid_search` ToolMessage outputs.

**rebuild_agent():** Called by `prompt_optimizer` after prompt version upgrade. Re-creates the agent graph with the new system prompt.

### 11. Evolution Engine (LangGraph StateGraph)

The orchestrator is a 7-node LangGraph graph with conditional looping:

**OrchestratorState** (TypedDict): `tasks`, `current_cycle`, `max_cycles`, `trajectories`, `analysis_results`, `cycle_metrics`, `prompt_version`, `should_continue`

```mermaid
flowchart TD
    START((START)) --> run_batch

    subgraph run_batch["run_batch"]
        RB["For each query: agent.invoke(query)\nBuild Trajectory(run_id, task, output, tool_calls, metrics)"]
    end

    subgraph analyze["analyze"]
        AN["For each trajectory:\nanalyze_trajectory(llm, trajectory) → AnalysisResult\nSub-graph: relevance → efficiency → accuracy → classify"]
    end

    subgraph reflect["reflect"]
        RF["For each analysis:\nreflect_and_store(llm, memory_store, ...)\nStore episodic + semantic memories"]
    end

    subgraph compress["compress_memories"]
        CM["deduplicate_semantic(threshold=0.7)\nconsolidate_episodic(max_recent=10)"]
    end

    subgraph skills["extract_skills"]
        ES["Filter: avg_score >= 0.70\nLLM generates skill → duplicate check\nWrite SKILL.md with YAML frontmatter"]
    end

    subgraph optimize["optimize_prompt"]
        OP["analyze_failures() → failure patterns\ngenerate_improved_prompt(llm, ...)\nprompt_store.add_version() → agent.rebuild_agent()"]
    end

    subgraph metrics["aggregate_metrics"]
        AM["Compute avg_score, record cycle metrics\nPlateau: < 5% improvement for 2 cycles → stop"]
    end

    run_batch --> analyze --> reflect --> compress --> skills --> optimize --> metrics

    metrics --> Decision{"should_continue?"}
    Decision -->|YES| run_batch
    Decision -->|NO| END_NODE((END))
```

### 12. Trajectory Analyzer (Sub-Graph)

Each trajectory is graded by a 4-node LangGraph sub-graph:

```mermaid
flowchart TD
    START((START)) --> G1

    subgraph G1["1. retrieval_relevance (LLM-as-judge)"]
        RR["Extract chunk text from hybrid_search outputs\nPrompt: Rate 0-1 relevance to query\nPass: score >= 0.75"]
    end

    subgraph G2["2. efficiency (rule-based)"]
        EF["Tokens: ideal=5k, acceptable=25k (weight 0.5)\nSteps: ideal=3, acceptable=10 (weight 0.3)\nLatency: ideal=5s, acceptable=30s (weight 0.2)\nPass: score >= 0.5"]
    end

    subgraph G3["3. answer_accuracy (LLM-as-judge)"]
        AA["Rate accuracy, completeness, grounding, clarity\nEvaluate answer vs source chunks\nPass: score >= 0.75"]
    end

    subgraph G4["4. classify"]
        CL{"pass_count >= 2\nAND avg >= threshold?"}
        CL -->|"avg >= 0.75"| S["successful"]
        CL -->|"avg >= 0.60"| P["partial"]
        CL -->|"avg >= 0.50\n(any pass_count)"| P2["partial"]
        CL -->|"otherwise"| F["failed"]
    end

    G1 --> G2 --> G3 --> G4
    G4 --> END_NODE((END))
```

### 13. Memory System

**MemoryStore** — JSON file-backed persistence:

```mermaid
graph TD
    MEM["data/memory/"] --> EP["episodic/"]
    MEM --> SEM["semantic/"]
    EP --> EP1["run_id.json\n(per-run experiences)"]
    EP --> EP2["consolidated-date-hex.json\n(compressed summaries)"]
    SEM --> SEM1["fact-hex.json\n(learned facts)"]
    SEM --> SEM2["pattern-hex.json\n(discovered patterns)"]
```

**Reflection** generates memories from each trajectory:

```mermaid
flowchart TD
    A["reflect_and_store(llm, memory_store, ...)"] --> B["LLM prompt: REFLECTION_PROMPT\ntask + output (3000 chars) + tool_calls + grades"]
    B --> C["Returns JSON:\nstrategy, worked_well, improvements, facts[], patterns[]"]
    C --> D["Store episodic:\nrun_id, task, summary, score"]
    C --> E["Store semantic:\neach fact → fact-uuid\neach pattern → pattern-uuid"]
```

**Compression** prevents unbounded memory growth:

```mermaid
flowchart TD
    subgraph Dedup["deduplicate_semantic(threshold=0.7)"]
        D1["Pairwise Jaccard similarity on word tokens"]
        D1 --> D2{"sim > 0.7?"}
        D2 -->|YES| D3["Remove duplicate (keep first)"]
        D2 -->|NO| D4["Keep both"]
    end

    subgraph Consolidate["consolidate_episodic(max_recent=10)"]
        C1["Sort by _stored_at descending"] --> C2["Keep 10 most recent intact"]
        C2 --> C3["Group older by date (YYYY-MM-DD)"]
        C3 --> C4["Create consolidated summary per group"]
        C4 --> C5["Delete individual old memories"]
    end

    subgraph Context["compress_memory_context(task, budget=2000)"]
        X1["Search semantic + episodic by keyword"] --> X2["Budget: tokens × 4 chars"]
        X2 --> X3["Prioritize semantic → then episodic"]
        X3 --> X4["Build formatted context string\ninjected into agent prompt"]
    end
```

### 14. Skill Lifecycle

```mermaid
flowchart TD
    A["Trajectory avg_score >= 0.70"] --> B["extract_skill(llm, analysis, skills_dir)"]
    B --> C["LLM generates:\nname, description, content\nfrom task + tool_calls + output"]
    C --> D{"Duplicate check:\nnormalize name → split words\n>= 2 common words?"}
    D -->|Duplicate| SKIP["Skip creation"]
    D -->|Unique| E["create_skill() → write SKILL.md\nYAML frontmatter + body"]
    E --> F{"validate_skill()\nfrontmatter, name, body present?"}
    F -->|Valid| G["Return skill path"]
    F -->|Invalid| H["Delete file, return None"]

    I["discover_skills(skills_dir)"] --> J["Walk data/skills/*/SKILL.md"]
    J --> K["Parse frontmatter → return dict"]
```

**SKILL.md format:**
```yaml
---
name: multi-query-financial-decomposition
description: Decomposes complex PE financial queries
---
## When to Use
- Query spans multiple document types
## Steps
1. Identify distinct financial concepts
2. Map to PE document type filters
```

### 15. Frontend Component Architecture

```mermaid
graph TD
    App["App.tsx (BrowserRouter)"] --> Layout["Layout (Sidebar + Outlet)"]

    Layout --> Dashboard["Dashboard\nStatsCards + RecentDocuments + QuickActions"]
    Layout --> Upload["Upload\nFileUpload (react-dropzone)"]
    Layout --> Documents["Documents\nDocumentList + StatusFilter + ConfidenceColumn"]
    Layout --> DocDetail["DocumentDetail\nTabs: Parsed | Classification | Extraction | Chunks"]
    Layout --> ReviewPage["ReviewPage"]
    Layout --> Search["Search\nSearchBar + ResultsList | ChatInterface"]
    Layout --> Evolution["EvolutionDashboard\nMetricsChart + SkillsTable + PromptsTable"]
    Layout --> Settings["Settings\nConfidenceThreshold + ProviderConfig"]

    ReviewPage --> ReviewQueue["ReviewQueue\n(no :id → list PENDING_REVIEW)"]
    ReviewPage --> ReviewDetail["Review Detail (:id)"]

    ReviewDetail --> DocViewer["DocumentViewer (split panel)"]
    ReviewDetail --> ReviewActions["ReviewActions\nSave Draft | Approve | Reject"]

    DocViewer --> PdfPanel["Left: PdfPanel\n(react-pdf / PDF.js)"]
    DocViewer --> ParsedPanel["Right: ParsedContentPanel"]
    ParsedPanel --> RichEditor["RichEditor (TipTap)\nStarterKit + Table extension"]
    ParsedPanel --> ConfBadge["ConfidenceBadge + SectionConfidence"]
```

**Data fetching:** TanStack Query hooks (`useQuery` / `useMutation`)
- `hooks/useDocuments.ts` → documents API
- `hooks/useReview.ts` → review workflow API
- `hooks/useSearch.ts` → search + chat API
- `hooks/useEvolution.ts` → evolution metrics + skills API

### 16. Data Flow Summary

The complete data flow from upload to query:

```mermaid
flowchart TD
    Upload["User uploads PDF"] --> Store["POST /upload\nStorageService.save_file\ndata/uploads/id/filename"]
    Store --> Parse["POST /process\nPipelineService.parse_document()"]
    Parse --> Provider["LlamaParse / AzureDocIntel\n→ ParsedResult(markdown, confidence, tables)"]
    Provider --> Eval["ReviewService.evaluate_confidence()"]
    Eval --> ConfGate{"confidence >= 0.85?"}
    ConfGate -->|YES| AutoApproved["AUTO_APPROVED"]
    ConfGate -->|NO| PendingReview["PENDING_REVIEW"]
    PendingReview --> TipTap["User reviews in TipTap editor"]
    TipTap -->|Save Draft| Corrected["corrected_content stored"]
    Corrected --> Approve
    TipTap --> Approve["POST /approve"]
    AutoApproved --> Process
    Approve --> Process["PipelineService.process_approved_document\n(active_content)"]
    Process --> Classify["ClassificationService.classify()\n→ K1_TAX (0.94)"]
    Process --> Extract["ExtractionService.auto_extract()\n→ tax_year: 2024, ..."]
    Process --> ChunkStep["ChunkingService.chunk()\n→ 15 chunks with PE categories"]
    Classify --> Vectorize["VectorStore.upsert(chunks)\n→ indexed for search"]
    Extract --> Vectorize
    ChunkStep --> Vectorize
    Vectorize --> SearchReady["Documents searchable"]
    SearchReady --> Query["POST /search/chat\nRetrievalAgent.invoke(query)"]
    Query --> HybridSearch["hybrid_search → VectorStore.search"]
    Query --> Rerank["rerank_results → VectorStore.rerank"]
    HybridSearch --> Synthesize["LLM synthesizes answer\n→ ChatResponse"]
    Rerank --> Synthesize
```

---

## Tech Stack

### Backend
| Technology | Purpose |
|-----------|---------|
| FastAPI | REST API framework |
| LangChain | LLM orchestration, structured output |
| LangGraph | Agent workflows, evolution loop |
| SQLAlchemy + aiosqlite | Async database (SQLite for dev) |
| Pydantic v2 | Data validation and serialization |
| LlamaParse | Document parsing (dev) |
| Azure Document Intelligence | Document parsing (prod) |
| Qdrant | Vector database (dev) |
| Azure AI Search | Vector + keyword search (prod) |
| OpenAI / Azure OpenAI | LLM and embeddings |
| LangSmith | Tracing and observability |

### Frontend
| Technology | Purpose |
|-----------|---------|
| React 18 | UI framework |
| Vite | Build tool and dev server |
| TypeScript | Type safety |
| TipTap | Rich text editor (tables, headings, lists) |
| react-pdf | PDF rendering |
| TanStack Query | Data fetching and caching |
| Tailwind CSS | Styling |
| Recharts | Charts for evolution dashboard |
| React Router v6 | Client-side routing |
| Lucide React | Icons |
| React Dropzone | File upload |

### Infrastructure
| Technology | Purpose |
|-----------|---------|
| Docker Compose | Multi-service orchestration |
| Qdrant | Vector database container |
| nginx | Frontend static file serving (production) |
