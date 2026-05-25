# ShopSphere — Intelligent Retail Assistant Platform
## Q2 Assignment: Agent / Deep Agent / Multi-Agent with Tools

---

## Project Structure

```
gen-ai-assignments/
├── requirements.txt
├── .env.example              ← copy to .env and fill API keys
└── q2_shopsphere/
    ├── __init__.py
    ├── part_a_basic_agent.py   ← Part A: Tool definitions + basic ReAct agent
    ├── part_b_deep_agent.py    ← Part B: Deep agent with Tavily web search
    ├── part_c_multi_agent.py   ← Part C: Multi-agent orchestration
    └── tools/
        ├── __init__.py
        ├── product_tools.py    ← search_products, get_product_details,
        │                          check_inventory, get_recommendations, apply_coupon
        ├── order_tools.py      ← get_order_status, cancel_order,
        │                          track_shipment, process_return
        └── store_tools.py      ← get_store_hours
```

---

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API keys
```bash
cp .env.example .env
# Edit .env and set:
#   GOOGLE_API_KEY  — from Google AI Studio (https://aistudio.google.com)
#   TAVILY_API_KEY  — from Tavily (https://tavily.com) [Part B only]
```

---

## Running Each Part

Run from the **project root** (`gen-ai-assignments/`) using Python's `-m` flag so
that the `q2_shopsphere` package is correctly resolved.

```bash
# Part A — Tool definitions, metadata inspection, basic ReAct agent
python -m q2_shopsphere.part_a_basic_agent

# Part B — Deep agent with Tavily web search (requires TAVILY_API_KEY)
python -m q2_shopsphere.part_b_deep_agent

# Part C — Multi-agent orchestration with keyword router
python -m q2_shopsphere.part_c_multi_agent
```

---

## What Each Part Covers

### Part A — Basic Agent
| Task | Description |
|------|-------------|
| A.1 | Four `@tool` functions: `search_products`, `get_order_status`, `apply_coupon`, `get_store_hours` |
| A.2 | Programmatic tool metadata inspection (name, description, args_schema) |
| A.3 | `create_agent()` using `create_react_agent` + `AgentExecutor` (max_iterations=5) |
| A.4 | 3 test queries with full ReAct trace printed |

### Part B — Deep Agent
| Task | Description |
|------|-------------|
| B.1 | Tavily tool configured with retail-scoped domains |
| B.2 | Local-only query → `get_order_status` used, Tavily skipped |
| B.3 | Internet-only query → Tavily retrieves trending sneaker brands |
| B.4 | Compound query → Tavily → `search_products` → `apply_coupon` chain |
| B.5 | 200-word reflection on local vs. web search trade-offs |

### Part C — Multi-Agent
| Task | Description |
|------|-------------|
| C.1 | `product_agent` (5 tools) + `order_agent` (4 tools) with domain-scoped prompts |
| C.2 | `keyword_router(query)` returning `'product'` or `'order'` |
| C.3 | `orchestrate(query)` dispatcher with routing logs |
| C.4 | 7 test queries covering all scenarios + routing summary table |
| C.5 | 250-word reflection on specialisation, failure modes, LangGraph evolution |

---

## Tool Inventory

### Product Agent Tools (5)
| Tool | Description |
|------|-------------|
| `search_products` | Keyword + category + price filter search |
| `get_product_details` | Full product info by SKU |
| `check_inventory` | Stock count at a given store location |
| `get_recommendations` | Personalised recs for a user ID |
| `apply_coupon` | Validate & apply promo codes to cart total |

### Order Agent Tools (4)
| Tool | Description |
|------|-------------|
| `get_order_status` | Order lookup with email verification |
| `cancel_order` | Cancel processing/pending orders |
| `track_shipment` | Live tracking by tracking number |
| `process_return` | Initiate RMA for delivered orders |

### Part B Extra Tool (1)
| Tool | Description |
|------|-------------|
| `TavilySearchResults` | Live web search scoped to retail domains |

---

## LLM Used
- **Google Gemini 2.5 Flash** via `langchain-google-genai`
- Swap to OpenAI by replacing `ChatGoogleGenerativeAI` with `ChatOpenAI`
