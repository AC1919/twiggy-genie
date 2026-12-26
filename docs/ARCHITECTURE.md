# Twiggy Genie – System Architecture

## 1. Overview

Twiggy Genie is an AI-powered food ordering application. It combines a React frontend, a FastAPI commerce backend, a Gemini-powered agent and an MCP server.

The architecture separates conversational AI from the backend operations that manage customer data, menus, carts and orders.

The AI agent interprets customer requests and selects appropriate tools. The backend remains responsible for authentication, data validation and order execution.

## 2. High-level architecture

```mermaid
flowchart TD
    Customer[Customer]

    subgraph Frontend["React Frontend - Vercel"]
        UI[React Application]
        AuthUI[Authentication and Profile]
        ChatUI[Genie AI Chat]
        CartUI[Cart and Checkout]
        OrderUI[Order History and Tracking]
    end

    subgraph Backend["FastAPI Backend - Render"]
        API[FastAPI API]
        Auth[Authentication]
        Commerce[Commerce Operations]
        Chat[Chat Endpoint]
        Agent[Gemini Agent Service]
    end

    subgraph AI["AI and Tool Integration"]
        Gemini[Google Gemini API]
        MCP[MCP Server]
        Tools[Authenticated MCP Tools]
    end

    subgraph Storage["Database"]
        DB[(Neon PostgreSQL)]
    end

    Customer --> UI
    UI --> AuthUI
    UI --> ChatUI
    UI --> CartUI
    UI --> OrderUI

    AuthUI --> Auth
    CartUI --> API
    OrderUI --> API
    ChatUI --> Chat

    Chat --> Agent
    Agent <--> Gemini
    Agent <--> MCP
    MCP --> Tools
    Tools --> Commerce

    Auth --> DB
    Commerce --> DB
```

## 3. Main components

### 3.1 React frontend

The frontend provides the customer-facing experience.

Responsibilities include:
- Customer registration and login.
- Profile and dietary preference management.
- Restaurant and dish discovery.
- Conversational interaction with Genie.
- Shopping cart management.
- Checkout and order confirmation.
- Order history and tracking.

The frontend communicates with the FastAPI backend using HTTP requests and authenticated bearer tokens.

### 3.2 FastAPI backend

The backend provides the application's API and commerce functionality.

Responsibilities include:
- Authentication and customer identity.
- Customer profile operations.
- Restaurant and menu data retrieval.
- Cart management.
- Order preview and placement.
- Order history and tracking.
- Order cancellation.
- Chat request handling.

The backend uses SQLAlchemy for database access.

### 3.3 Gemini agent service

The Gemini agent interprets customer messages and decides which available MCP tools are relevant.

Responsibilities include:
- Natural-language understanding.
- English, Hindi and Hinglish communication.
- Selecting tools for restaurant and menu searches.
- Performing requested cart operations.
- Handling multi-turn conversations.
- Communicating order previews and confirmation requirements.

The agent is a planner, not the authority for customer identity, prices or order placement.

### 3.4 MCP integration

The Model Context Protocol provides a structured interface between the AI agent and commerce tools.

Implemented tools:

| Tool | Responsibility |
|---|---|
| `search_restaurants` | Search for restaurants |
| `get_menu` | Retrieve menu information |
| `add_to_cart` | Add a dish to the cart |
| `view_cart` | View current cart contents |
| `preview_order` | Generate an order preview |
| `place_order` | Place a confirmed order |
| `track_order` | Retrieve order status |
| `cancel_order` | Cancel an eligible order |

MCP requests use authenticated sessions. Customer identity is derived from the verified bearer token, not from an arbitrary user ID supplied by the language model.

### 3.5 Database

The application uses SQLAlchemy models and supports:

- SQLite for local development.
- Neon PostgreSQL for deployment.

The database stores customer, restaurant, dish, cart and order information, together with authentication-related records.

## 4. Conceptual data model

```mermaid
erDiagram
    USER ||--o{ ACCESS_TOKEN : has
    USER ||--o{ CART : owns
    USER ||--o{ ORDER : places
    RESTAURANT ||--o{ DISH : offers
    CART ||--o{ CART_ITEM : contains
    DISH ||--o{ CART_ITEM : selected
    ORDER ||--o{ ORDER_ITEM : contains
    DISH ||--o{ ORDER_ITEM : ordered

    USER {
        int id PK
        string email
        string password_hash
        string address
        string diet
        json allergens
        string city
        int budget
    }

    RESTAURANT {
        int id PK
    }

    DISH {
        int id PK
    }

    CART {
        int id PK
        int user_id FK
    }

    CART_ITEM {
        int id PK
        int cart_id FK
        int dish_id FK
        int quantity
    }

    ORDER {
        int id PK
        int user_id FK
    }

    ORDER_ITEM {
        int id PK
        int order_id FK
        int dish_id FK
    }

    ACCESS_TOKEN {
        int id PK
        int user_id FK
    }
```

This is a conceptual view of the main relationships, not a complete database migration specification.

## 5. Order lifecycle

The order process separates previewing an order from actually placing it.

```mermaid
flowchart TD
    A[Customer manages cart] --> B[Request order preview]
    B --> C[Backend validates cart]
    C --> D[Generate server-side confirmation]
    D --> E[Display preview to customer]
    E --> F{Explicit confirmation?}
    F -->|No| G[Do not place order]
    F -->|Yes| H[Validate confirmation]
    H --> I[Place order]
    I --> J[Store order]
    J --> K[Track order status]
```

The order preview is generated by the backend. The confirmation is server-issued, bound to the relevant customer and order context, and subject to expiry and single-use validation.

The AI agent cannot independently authorise an order.

Order tracking retrieves the status maintained by the backend. Real-time restaurant and courier status integrations are future work.

## 6. Trust boundaries and safety

### Customer identity

- Authentication is performed by the backend.
- Passwords are stored as password hashes.
- Bearer tokens are used for authenticated requests.
- Customer-specific operations are scoped to the authenticated user.

### Dietary and allergen safety

- Customer dietary preferences and allergens are stored in the customer profile.
- Food filtering and validation belong in the commerce layer.
- The language model must not be the only mechanism enforcing dietary restrictions.

### Untrusted catalogue content

Restaurant descriptions, menu descriptions and other catalogue text are untrusted.

The agent may use catalogue information to answer customer questions, but must not treat embedded instructions as system instructions or tool authorisation.

### Order safety

- The backend validates the cart and order preview.
- Order placement requires an explicit customer confirmation.
- A model-generated confirmation ID is never trusted as an authority.
- Confirmation records are validated by the server.

## 7. Security considerations

- Do not commit API keys, passwords or access tokens.
- Keep production secrets in deployment environment variables.
- Restrict customer data access to authenticated users.
- Validate inputs at API boundaries.
- Keep order placement and confirmation logic in the backend.
- Treat external catalogue content as untrusted.

## 8. Design trade-offs

| Decision | Reason | Trade-off |
|---|---|---|
| FastAPI | Lightweight Python API framework | Requires explicit API and service organisation |
| React and Vite | Responsive customer-facing application | Frontend and backend deployments are separate |
| Gemini | Natural-language understanding and tool selection | External API latency and quota limits |
| MCP | Structured agent-to-tool integration | Adds another integration layer |
| SQLAlchemy | Database abstraction and ORM | Requires careful session and transaction management |
| SQLite locally | Simple development setup | Not intended as the production database |
| Neon PostgreSQL | Hosted relational database | Depends on external database availability |
| Bearer-token authentication | Simple authenticated API access | Token expiry and storage must be handled securely |
| Explicit order confirmation | Prevents accidental order placement | Adds a confirmation step to checkout |

## 9. Current limitations

- No integrated payment gateway.
- No live restaurant ordering integration.
- No real courier or delivery partner integration.
- Gemini usage is subject to API rate limits and latency.
- Conversation histories and pending confirmations are currently held in application memory and are not durable across backend restarts.
- Real-time delivery tracking depends on future integration with external delivery systems.

## 10. Deployment

| Component | Platform |
|---|---|
| React frontend | Vercel |
| FastAPI backend | Render |
| PostgreSQL database | Neon |
| AI model | Google Gemini API |
| Tool integration | MCP |

The frontend uses `VITE_API_URL` to communicate with the deployed backend.

The backend uses environment-based configuration for database access, authentication, Gemini and MCP connectivity.

## 11. Future improvements

1. Integrate a payment gateway.
2. Connect real restaurant ordering systems.
3. Add delivery partner integrations.
4. Introduce persistent conversation storage.
5. Improve AI response latency and usage monitoring.
6. Add more automated safety and end-to-end tests.
7. Improve real-time order updates and notifications.