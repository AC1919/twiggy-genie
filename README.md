# Twiggy Genie

**An AI-powered food ordering assistant built with React, FastAPI, Gemini and the Model Context Protocol (MCP).**

Twiggy Genie helps customers discover restaurants, explore menus, find food matching their dietary preferences and budget, manage their shopping cart, and place and track orders through a conversational AI interface.

## Live application

- **Frontend:** https://twiggy-genie-pi-three.vercel.app/
- **Backend:** https://twiggy-genie-4jjw.onrender.com
- **API documentation:** https://twiggy-genie-4jjw.onrender.com/docs
- **GitHub:** https://github.com/AC1919/twiggy-genie

## Features

### AI-powered food ordering
- Conversational food discovery using Google's Gemini API.
- English, Hindi and Hinglish support.
- MCP-based tools for restaurant search, menu discovery and order operations.
- Natural-language requests for food, dietary preferences and budget.
- AI-assisted cart operations and order-related conversations.

### Restaurant discovery
- Restaurant and dish search.
- Menu browsing with dish details and prices.
- Budget-conscious food discovery.
- Dietary preference and allergen-aware filtering.

### Shopping cart and orders
- Add dishes to the cart.
- Update quantities and remove items.
- View cart contents and subtotal.
- Preview orders before confirmation.
- Explicit confirmation before placing an order.
- View order history and track or cancel eligible orders.

### Authentication and customer profiles
- Customer registration and login.
- Bearer-token authentication.
- Customer profile management.
- Saved city, dietary preferences, allergens and budget.
- User-scoped carts and orders.

### Safety
- Dietary and allergen validation in the backend.
- Restaurant and menu descriptions treated as untrusted data.
- Server-issued order preview confirmations.
- Order placement requires explicit customer confirmation.
- Authenticated access to customer-specific operations.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| Database | SQLAlchemy, SQLite (local), Neon PostgreSQL (deployment) |
| AI | Google Gemini API |
| Agent integration | Model Context Protocol (MCP) |
| Authentication | Bearer tokens, Argon2 password hashing |
| Deployment | Vercel (frontend), Render (backend), Neon (database) |

## Architecture

The application separates the customer-facing interface, AI agent, MCP integration and backend commerce operations.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the architecture diagram, data model, trust boundaries and design trade-offs.

## Dataset

The supplied v1 dataset contains:
- 120 restaurants
- 3,000 dishes
- 40 sample intents

Original source IDs are preserved. Restaurant descriptions and catalogue text are treated as untrusted data.

## Local setup

### Requirements

- Python 3.11+
- Node.js and npm
- Git
- VS Code (recommended)

### 1. Clone the repository

```powershell
git clone https://github.com/AC1919/twiggy-genie.git
cd twiggy-genie
```

### 2. Set up the backend

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Configure the required environment variables in `backend/.env`. Use your own credentials; never commit API keys, database passwords or tokens.

Typical configuration includes:

```env
DATABASE_URL=your_database_connection_string
TOKEN_SECRET=your_token_secret
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-4-hydrogen
MCP_SERVER_URL=your_mcp_server_url
CORS_ORIGINS=http://localhost:5173
```

For local development, use the database configuration and MCP server setup appropriate to your environment.

### 3. Seed the dataset

With the backend virtual environment activated:

```powershell
python -m app.seed
```

### 4. Start the backend

```powershell
uvicorn app.main:app --reload
```

Backend API documentation:

http://127.0.0.1:8000/docs

Health endpoint:

http://127.0.0.1:8000/api/health

### 5. Start the frontend

Open another PowerShell terminal:

```powershell
cd frontend
npm install
```

Create a frontend `.env` file containing:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Start the development server:

```powershell
npm run dev
```

Open the local Vite URL shown in the terminal, normally:

http://localhost:5173

## Authentication

Create an account through the application and sign in.

The backend exposes:

- `POST /api/auth/signup`
- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/me`
- `PATCH /api/me`

Authenticated requests use a bearer token:

```http
Authorization: Bearer <access_token>
```

Do not publish real access tokens or credentials.

## MCP tools

The Genie agent uses MCP tools to interact with the commerce functionality.

The implemented tool set includes:

| Tool | Purpose |
|---|---|
| `search_restaurants` | Find suitable restaurants |
| `get_menu` | Retrieve restaurant menu information |
| `add_to_cart` | Add dishes to a customer's cart |
| `view_cart` | Retrieve cart contents |
| `preview_order` | Generate an order preview |
| `place_order` | Place an order following confirmation |
| `track_order` | Retrieve order tracking information |
| `cancel_order` | Cancel an eligible order |

Tool execution is authenticated. The backend, rather than the language model, remains responsible for validating customer identity and enforcing order safety.

## Tests

Run backend tests from the `backend` directory with the virtual environment activated:

```powershell
pytest -q
```

## Current implementation status

| Feature | Status |
|---|---|
| Restaurant and dish discovery | Implemented |
| Customer authentication | Implemented |
| Customer profile management | Implemented |
| Cart operations | Implemented |
| Order preview and confirmation | Implemented |
| Order history and tracking | Implemented |
| Order cancellation | Implemented |
| MCP integration | Implemented |
| Gemini-powered chat | Implemented |
| Frontend deployment | Deployed |
| Backend deployment | Deployed |
| Real payment processing | Not implemented |
| Live restaurant and delivery-partner integration | Not implemented |

## AI usage and evaluation

Twiggy Genie uses the Gemini API to interpret natural-language food requests and select appropriate MCP tools.

The AI agent is not trusted to independently authorise orders. Backend validation and explicit order confirmation are used to protect customer operations.

AI-assisted development and testing should be documented transparently, including the use of AI tools, human review and any evaluation results. Do not report unverified performance or evaluation scores.

## Security and configuration

- Keep `.env` files and API credentials out of version control.
- Use `.env.example` for configuration documentation.
- Never expose customer tokens or passwords.
- Treat restaurant and menu content as untrusted input.
- Validate customer identity and order operations in the backend.

## Future improvements

- Payment gateway integration.
- Live restaurant availability and ordering integrations.
- Delivery partner integration and real-time delivery updates.
- Persistent conversation history.
- Improved automated agent evaluation and latency monitoring.
- More advanced recommendations and personalisation.

## License

Add the project's chosen license before distributing it as open-source software.