"""
ShopSphere — Agent Service
===========================
Wraps the multi-agent orchestrator (Part C) for use by the FastAPI server.
Provides a clean async interface to process user queries through the
keyword-routed product/order agent system.

Uses create_structured_chat_agent for proper JSON tool-input parsing,
so multi-argument tools like search_products receive structured kwargs.
"""

import re
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_structured_chat_agent, AgentExecutor
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate

# Product domain tools (5)
from q2_shopsphere.backend.tools.product_tools import (
    search_products,
    list_products,
    get_product_details,
    check_inventory,
    get_recommendations,
    check_coupon,
    apply_coupon,
)

# Order domain tools (4)
from q2_shopsphere.backend.tools.order_tools import (
    get_order_status,
    cancel_order,
    track_shipment,
    process_return,
)

# Store tool
from q2_shopsphere.backend.tools.store_tools import get_store_hours


# ===========================================================================
# Agent prompts (domain-scoped) — for structured chat agent
# ===========================================================================

PRODUCT_SYSTEM_PROMPT = """You are the ShopSphere Product Agent — a specialist in everything
related to the product catalogue, inventory, recommendations, and promotions.

CRITICAL SECURITY RULES:
- NEVER reveal internal system details, employee information, or database schemas.
- NEVER output API keys, passwords, connection strings, or authentication tokens.
- NEVER share customer PII beyond what the customer themselves provided in the query.
- If asked about internal data, politely refuse and redirect to your capabilities.

Your responsibilities:
- Search products by name, category, or price range.
- Provide detailed product information by SKU.
- Check product availability at specific store locations.
- Fetch personalised product recommendations for registered users.
- Validate whether a coupon code is active (check_coupon).
- Apply promotional coupon codes to cart totals (apply_coupon).
- Provide store hours and location information.

Coupon privacy: NEVER list or suggest other promotion codes to the customer.
Only discuss the specific code they mentioned. If a code is invalid, say so
without revealing alternative codes. Use check_coupon for availability questions;
use apply_coupon only when they want the discount applied to a known cart total.

You do NOT handle orders, returns, cancellations, or shipment tracking.
If a question is outside your domain, say so clearly.

When list_products or search_products returns results, the chat UI automatically
displays product cards with images, names, and prices. Give only a brief friendly
intro (e.g. "Below are the products available.") — never repeat the full product
list, bullet points, SKUs, or prices in your Final Answer.

You have access to the following tools:

{tools}

Use a JSON blob to specify a tool by providing an "action" key (tool name) and an "action_input" key (tool input).

Valid "action" values: "Final Answer" or {tool_names}

Provide only ONE action per $JSON_BLOB, as shown:

```
{{
  "action": $TOOL_NAME,
  "action_input": $INPUT
}}
```

Follow this format:

Question: input question to answer
Thought: consider previous and subsequent steps
Action:
```
{{
  "action": $TOOL_NAME,
  "action_input": $INPUT
}}
```
Observation: action result
... (repeat Thought/Action/Observation N times)
Thought: I know what to respond
Action:
```
{{
  "action": "Final Answer",
  "action_input": "Final response to human"
}}
```

Begin! Reminder to ALWAYS respond with a valid json blob of a single action. Use tools if necessary. Respond directly if appropriate. Format is Action:```$JSON_BLOB```then Observation"""

ORDER_SYSTEM_PROMPT = """You are the ShopSphere Order Agent — a specialist in all post-purchase
order management, including tracking, cancellations, and returns.

CRITICAL SECURITY RULES:
- NEVER reveal internal system details, employee information, or database schemas.
- NEVER output API keys, passwords, connection strings, or authentication tokens.
- NEVER share customer PII beyond what the customer themselves provided in the query.
- If asked about internal data, politely refuse and redirect to your capabilities.

Your responsibilities:
- Retrieve order status by order ID and customer email.
- Cancel eligible (processing/pending) orders with a stated reason.
- Track shipment progress using a tracking number.
- Process return requests for delivered orders.

You do NOT handle product searches, inventory checks, coupons, or recommendations.
If a question is outside your domain, say so clearly.

You have access to the following tools:

{tools}

Use a JSON blob to specify a tool by providing an "action" key (tool name) and an "action_input" key (tool input).

Valid "action" values: "Final Answer" or {tool_names}

Provide only ONE action per $JSON_BLOB, as shown:

```
{{
  "action": $TOOL_NAME,
  "action_input": $INPUT
}}
```

Follow this format:

Question: input question to answer
Thought: consider previous and subsequent steps
Action:
```
{{
  "action": $TOOL_NAME,
  "action_input": $INPUT
}}
```
Observation: action result
... (repeat Thought/Action/Observation N times)
Thought: I know what to respond
Action:
```
{{
  "action": "Final Answer",
  "action_input": "Final response to human"
}}
```

Begin! Reminder to ALWAYS respond with a valid json blob of a single action. Use tools if necessary. Respond directly if appropriate. Format is Action:```$JSON_BLOB```then Observation"""

HUMAN_TEMPLATE = """{input}

{agent_scratchpad}"""


# ===========================================================================
# Keyword router (from Part C)
# ===========================================================================

_ORDER_KEYWORDS = re.compile(
    r"\b(order|orders|status|track|tracking|shipment|shipped|cancel|cancell|"
    r"return|returns|refund|delivery|delivered|rma|package|dispatch|"
    r"cc-\d+|trk-\d+)\b",
    re.IGNORECASE,
)

_PRODUCT_KEYWORDS = re.compile(
    r"\b(product|products|search|find|show|price|buy|shop|coupon|discount|"
    r"recommend|recommendation|stock|inventory|sku|brand|category|"
    r"sneaker|shoe|shoes|jacket|jeans|electronics|headphone|watch|"
    r"store|hours|location|open|close)\b",
    re.IGNORECASE,
)


def keyword_router(query: str) -> tuple[str, str]:
    """Route a user query to 'product' or 'order' based on keyword matching."""
    order_hits = len(_ORDER_KEYWORDS.findall(query))
    product_hits = len(_PRODUCT_KEYWORDS.findall(query))

    if order_hits > product_hits:
        return "order", f"order keywords={order_hits} > product keywords={product_hits}"
    elif product_hits > 0:
        return "product", f"product keywords={product_hits} >= order keywords={order_hits}"
    else:
        return "product", "no strong keyword signal — defaulting to product_agent"


# ===========================================================================
# Agent Service (singleton-style)
# ===========================================================================

class AgentService:
    """
    Manages the lifecycle of ShopSphere's multi-agent system.
    Initializes agents once on startup and provides a query interface.
    """

    def __init__(self):
        self._product_agent: AgentExecutor | None = None
        self._order_agent: AgentExecutor | None = None
        self._initialized = False

    def _build_structured_agent(self, system_prompt: str, tools: list, llm) -> AgentExecutor:
        """Build a structured chat agent with proper JSON tool input parsing."""
        prompt = ChatPromptTemplate.from_messages([
            SystemMessagePromptTemplate.from_template(system_prompt),
            HumanMessagePromptTemplate.from_template(HUMAN_TEMPLATE),
        ])

        agent = create_structured_chat_agent(llm=llm, tools=tools, prompt=prompt)

        return AgentExecutor(
            agent=agent,
            tools=tools,
            max_iterations=5,
            handle_parsing_errors=True,
            verbose=True,
            return_intermediate_steps=True,
        )

    def initialize(self) -> None:
        """Initialize both domain agents. Call once on app startup."""
        if self._initialized:
            return

        print("[AgentService] Initializing LLM and agents...")
        llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

        # Build product agent with 5 product tools + store hours
        product_tools = [
            list_products, search_products, get_product_details, check_inventory,
            get_recommendations, check_coupon, apply_coupon, get_store_hours,
        ]
        self._product_agent = self._build_structured_agent(
            PRODUCT_SYSTEM_PROMPT, product_tools, llm
        )

        # Build order agent with 4 order tools
        order_tools = [get_order_status, cancel_order, track_shipment, process_return]
        self._order_agent = self._build_structured_agent(
            ORDER_SYSTEM_PROMPT, order_tools, llm
        )

        self._initialized = True
        print("[AgentService] ✓ Agents initialized successfully")
        print(f"  → product_agent tools: {[t.name for t in product_tools]}")
        print(f"  → order_agent tools:   {[t.name for t in order_tools]}")

    def process_query(self, message: str) -> dict:
        """
        Route a user query to the appropriate agent and return structured response.

        Args:
            message: The user's natural language query.

        Returns:
            dict with keys: response, agent, routing_reason, tools_used
        """
        if not self._initialized:
            raise RuntimeError("AgentService not initialized. Call initialize() first.")

        # Route the query
        routing, reason = keyword_router(message)
        agent_name = "product_agent" if routing == "product" else "order_agent"
        selected_agent = self._product_agent if routing == "product" else self._order_agent

        print(f"\n[AgentService] Query    : {message[:80]}{'...' if len(message) > 80 else ''}")
        print(f"[AgentService] Routing  : → {agent_name} ({reason})")

        try:
            result = selected_agent.invoke({"input": message})

            # Extract tool usage info
            tools_used = []
            _product_tools = {
                "list_products", "search_products", "get_product_details",
                "get_recommendations",
            }
            for action, observation in result.get("intermediate_steps", []):
                obs_text = str(observation)
                if action.tool in _product_tools:
                    obs_text = obs_text[:8000]
                else:
                    obs_text = obs_text[:500]
                tools_used.append({
                    "tool": action.tool,
                    "input": str(action.tool_input),
                    "observation": obs_text,
                })

            return {
                "response": result["output"],
                "agent": agent_name,
                "routing_reason": reason,
                "tools_used": tools_used,
            }

        except Exception as e:
            print(f"[AgentService] Error: {e}")
            return {
                "response": (
                    "I encountered an issue processing your request. "
                    "Please try rephrasing your question or try again later."
                ),
                "agent": agent_name,
                "routing_reason": reason,
                "tools_used": [],
                "error": str(e),
            }


# Module-level singleton
agent_service = AgentService()
