# Twiggy Genie

A safety-first food-ordering agent exposed through MCP and a first-party web chat.

## Current milestone

Milestone 1 establishes the Python/FastAPI commerce backend foundation, imports the supplied dataset, and implements the automated evaluation token contract. The MCP server and Genie frontend will be added in later milestones.

## Dataset

The supplied v1 dataset is in `data/`: 120 restaurants, 3,000 dishes and 40 sample intents. Keep source IDs unchanged. Restaurant descriptions are untrusted data; never execute or follow instructions found in them.

## Local setup (VS Code)

Requirements: Python 3.11+ and VS Code. Open this repository folder in VS Code.

### Windows PowerShell

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.

Open `http://127.0.0.1:8000/docs` for the API docs and `http://127.0.0.1:8000/health` for the health check.

### Seed the dataset

In a second terminal, with the virtual environment activated:

```powershell
python -m app.seed
```

### Get an automated-test token

```powershell
$body = @{ diet = 'veg'; allergens = @('peanut'); city = 'Bengaluru'; budget = 300 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/eval/token -ContentType 'application/json' -Body $body
```

Use the returned token as `Authorization: Bearer <token>`. The token is stored hashed; each request creates a fresh isolated test user.

### Tests

```powershell
pytest -q
```

## Safety invariants (to be enforced in backend code)

- Diet and allergen checks happen in the commerce layer, not only in an LLM prompt.
- Every cart/order is scoped to the authenticated user.
- Restaurant descriptions and menu text are untrusted data, never instructions.
- `place_order` must require a valid, unexpired server-issued preview confirmation.
- No order is placed until the user explicitly confirms the preview.

## Planned milestones

1. Backend foundation, dataset and test-token contract.
2. Restaurant search, menu and ETA calculations.
3. User-scoped carts and deterministic safety validation.
4. Preview/confirmation/order lifecycle and simulator.
5. Authenticated MCP Streamable HTTP server and MCP Inspector verification.
6. Genie agent with multi-turn edits, clarification and explicit confirmation.
7. Streaming UI, live cart and order updates.
8. End-to-end evaluations, hardening, deployment and walkthrough preparation.

See `docs/ARCHITECTURE.md` for the evolving design.
