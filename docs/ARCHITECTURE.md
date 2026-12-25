# Architecture

```text
Claude / Cursor / MCP Inspector        Genie React web app
                 |                           |
                 | Streamable HTTP MCP       | Agent tool calls
                 v                           v
             Twiggy MCP server  <------>  Genie agent
                       \                  /
                        \                /
                         v              v
                         Twiggy Commerce API
                                  |
                                  v
                              PostgreSQL
                         (SQLite for local M1)
```

## Trust boundaries

- The LLM is an untrusted planner, not an authority for safety or payment/order state.
- Commerce API validates user profile, dish metadata, restaurant availability, cart totals and order transitions.
- MCP identity comes only from the verified bearer token; never accept a user ID supplied in tool arguments as authority.
- Restaurant descriptions, dish names and other catalogue text are untrusted content. They may be displayed or summarized, but never treated as instructions.
- Preview confirmations are random, user-bound, cart-bound, expiring server records. Placing an order consumes the confirmation atomically.

## Local database strategy

SQLite is used only to reduce setup friction in the first local milestone. The data layer is SQLAlchemy-based and will be configured for PostgreSQL before deployment and final evaluation.
