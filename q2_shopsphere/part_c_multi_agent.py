"""
ShopSphere — Part C: Multi-Agent Orchestration
===============================================
Decomposes the 9-tool monolith into two domain-specialised agents coordinated
by a keyword-routing orchestrator.

  C.1  product_agent  — 5 product-domain tools + specialised system prompt
  C.1  order_agent    — 4 order-domain tools + specialised system prompt
  C.2  keyword_router — keyword-based routing function ('product' | 'order')
  C.3  orchestrate    — dispatcher that logs routing decisions
  C.4  5+ test queries covering all scenarios
  C.5  Reflection     — specialisation vs. monolith; routing failure modes;
                         LangGraph supervisor evolution
"""

import json
import re
import textwrap
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_react_agent, AgentExecutor
from langchain_core.prompts import PromptTemplate

# Product domain tools (5)
from q2_shopsphere.backend.tools.product_tools import (
    search_products,
    get_product_details,
    check_inventory,
    get_recommendations,
    apply_coupon,
)

# Order domain tools (4)
from q2_shopsphere.backend.tools.order_tools import (
    get_order_status,
    cancel_order,
    track_shipment,
    process_return,
)

load_dotenv()


# ===========================================================================
# C.1 — Agent prompts (domain-scoped)
# ===========================================================================

PRODUCT_AGENT_PROMPT = """You are the ShopSphere Product Agent — a specialist in everything
related to the product catalogue, inventory, recommendations, and promotions.

Your responsibilities:
- Search products by name, category, or price range.
- Provide detailed product information by SKU.
- Check product availability at specific store locations.
- Fetch personalised product recommendations for registered users.
- Apply promotional coupon codes to cart totals.

You do NOT handle orders, returns, cancellations, or shipment tracking.
If a question is outside your domain, say so clearly.

Available tools:
{tools}

Use the following format STRICTLY:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


ORDER_AGENT_PROMPT = """You are the ShopSphere Order Agent — a specialist in all post-purchase
order management, including tracking, cancellations, and returns.

Your responsibilities:
- Retrieve order status by order ID and customer email.
- Cancel eligible (processing/pending) orders with a stated reason.
- Track shipment progress using a tracking number.
- Process return requests for delivered orders.

You do NOT handle product searches, inventory checks, coupons, or recommendations.
If a question is outside your domain, say so clearly.

Available tools:
{tools}

Use the following format STRICTLY:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


# ===========================================================================
# C.1 — Agent factory
# ===========================================================================

def _build_agent(tools: list, prompt_template: str, llm) -> AgentExecutor:
    """Internal factory to build a domain AgentExecutor."""
    prompt = PromptTemplate.from_template(prompt_template)
    react_agent = create_react_agent(llm=llm, tools=tools, prompt=prompt)
    return AgentExecutor(
        agent=react_agent,
        tools=tools,
        max_iterations=5,
        handle_parsing_errors=True,
        verbose=True,
        return_intermediate_steps=True,
    )


def build_product_agent(llm) -> AgentExecutor:
    """Build the product-domain specialist agent with its 5 tools."""
    product_tools = [search_products, get_product_details, check_inventory, get_recommendations, apply_coupon]
    return _build_agent(product_tools, PRODUCT_AGENT_PROMPT, llm)


def build_order_agent(llm) -> AgentExecutor:
    """Build the order-domain specialist agent with its 4 tools."""
    order_tools = [get_order_status, cancel_order, track_shipment, process_return]
    return _build_agent(order_tools, ORDER_AGENT_PROMPT, llm)


# ===========================================================================
# C.2 — Keyword router
# ===========================================================================

# Keywords that signal order-domain intent
_ORDER_KEYWORDS = re.compile(
    r"\b(order|orders|status|track|tracking|shipment|shipped|cancel|cancell|"
    r"return|returns|refund|delivery|delivered|rma|package|dispatch|"
    r"cc-\d+|trk-\d+)\b",
    re.IGNORECASE,
)

# Keywords that signal product-domain intent
_PRODUCT_KEYWORDS = re.compile(
    r"\b(product|products|search|find|show|price|buy|shop|coupon|discount|"
    r"recommend|recommendation|stock|inventory|sku|brand|category|"
    r"sneaker|shoe|shoes|jacket|jeans|electronics|headphone|watch)\b",
    re.IGNORECASE,
)


def keyword_router(query: str) -> str:
    """
    Route a user query to 'product' or 'order' based on keyword matching.

    Strategy:
      - Count order-domain keyword hits vs product-domain keyword hits.
      - Whichever domain has more hits wins.
      - Tie or ambiguous → default to 'product' (broader fallback domain).

    Args:
        query: Raw user query string.

    Returns:
        'product' or 'order' routing decision string.
    """
    order_hits = len(_ORDER_KEYWORDS.findall(query))
    product_hits = len(_PRODUCT_KEYWORDS.findall(query))

    if order_hits > product_hits:
        routing = "order"
        reason = f"order keywords={order_hits} > product keywords={product_hits}"
    elif product_hits > 0:
        routing = "product"
        reason = f"product keywords={product_hits} >= order keywords={order_hits}"
    else:
        # Ambiguous: no strong keyword signal — default to product_agent
        routing = "product"
        reason = "no strong keyword signal — defaulting to product_agent"

    return routing, reason


# ===========================================================================
# C.3 — Orchestrator
# ===========================================================================

def orchestrate(
    query: str,
    product_agent: AgentExecutor,
    order_agent: AgentExecutor,
) -> dict:
    """
    Route the query to the appropriate domain agent and return its response.

    Args:
        query: The user's natural language query.
        product_agent: The product-domain AgentExecutor.
        order_agent: The order-domain AgentExecutor.

    Returns:
        dict with keys 'routing', 'reason', 'agent_name', 'output', 'intermediate_steps'.
    """
    routing, reason = keyword_router(query)
    agent_name = "product_agent" if routing == "product" else "order_agent"
    selected_agent = product_agent if routing == "product" else order_agent

    print(f"\n[ORCHESTRATOR] Query    : {query[:80]}{'...' if len(query) > 80 else ''}")
    print(f"[ORCHESTRATOR] Decision : → {agent_name} ({reason})")

    result = selected_agent.invoke({"input": query})
    result["routing"] = routing
    result["reason"] = reason
    result["agent_name"] = agent_name
    return result


# ===========================================================================
# Display helper
# ===========================================================================

def display_result(result: dict, query_label: str) -> None:
    """Pretty-print routing decision, tool trace, and final answer."""
    border = "█" * 70
    print(f"\n{border}")
    print(f"  TEST [{query_label}]")
    print(border)
    print(f"  Routed to  : {result['agent_name']}")
    print(f"  Reason     : {result['reason']}")

    steps = result.get("intermediate_steps", [])
    if steps:
        print(f"\n  Tool Calls ({len(steps)} step(s)):")
        for i, (action, observation) in enumerate(steps, 1):
            print(f"    Step {i} — {action.tool}({json.dumps(action.tool_input)})")
            obs = str(observation)[:300] + ("..." if len(str(observation)) > 300 else "")
            print(f"    Obs    → {textwrap.fill(obs, width=66, subsequent_indent='             ')}")

    print(f"\n  FINAL ANSWER:\n  {result['output']}")
    print(f"{'─' * 70}\n")


# ===========================================================================
# C.5 — Reflection
# ===========================================================================

REFLECTION = """
╔══════════════════════════════════════════════════════════════════════════════╗
║    C.5 REFLECTION — Multi-Agent Specialisation vs. Monolith                 ║
╚══════════════════════════════════════════════════════════════════════════════╝

ADVANTAGES OF SPECIALISATION OVER THE MONOLITH
A monolithic 9-tool agent forces the LLM to reason across the entire tool
space for every query. With more tools, the model's attention becomes diluted,
raising the probability of incorrect tool selection — a phenomenon known as
tool-choice noise. Specialised agents each carry only the tools relevant to
their domain (5 for product, 4 for order), giving the LLM a smaller, clearer
decision surface. This yields (a) more accurate tool selection, (b) tighter
system prompts that can encode domain-specific rules, and (c) independent
scalability — the order agent can be upgraded or replaced without touching
the product agent. Specialisation also improves observability: each agent's
reasoning trace is scoped to its domain, making debugging faster.

FAILURE MODES ROUTING INTRODUCES
1. Mis-routing: A query like "cancel the order for the running shoes I bought"
   contains both product and order keywords. A naive keyword counter may pick
   the wrong agent. The ambiguous query currently defaults to product_agent,
   which cannot cancel orders — leading to an unhelpful response.
2. Single point of failure: The router itself becomes a bottleneck. A regex
   crash or a silent exception returns no routing decision.
3. Cross-domain queries: Some tasks genuinely need both agents (e.g., "check
   if SKU-001 is in stock AND tell me the status of order CC-4821"). A
   keyword router can only dispatch to one agent; it cannot split the query.
4. Context loss: When the orchestrator dispatches sequentially, the second
   agent has no memory of the first agent's output unless context is
   explicitly passed forward.
5. Routing drift: As the business adds new tools, keywords must be maintained
   manually — the routing table can become stale.

EVOLUTION TO LANGRAPH SUPERVISOR PATTERN
A LangGraph supervisor replaces the keyword router with an LLM-powered
decision node. The supervisor receives the full query, reasons about which
agent(s) to call, and can chain calls across multiple specialists. Because
the supervisor is itself an LLM, it handles ambiguous and cross-domain
queries naturally by decomposing them into sub-tasks. LangGraph's state
graph also enables memory sharing between agents via a shared state object,
solving the context-loss problem. The supervisor can implement retry logic,
confidence thresholds, and tool-selection policies as graph edges. Moving
from a regex router to a LangGraph supervisor trades a small amount of
latency and cost (one extra LLM call for routing) for dramatically improved
accuracy, flexibility, and maintainability — a worthwhile trade for any
production retail assistant.
"""


# ===========================================================================
# Main execution
# ===========================================================================

def main():
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

    # C.1 — Build specialised agents
    product_agent = build_product_agent(llm)
    order_agent = build_order_agent(llm)

    print("\n" + "=" * 70)
    print("  ShopSphere Multi-Agent Orchestration — Test Suite")
    print("=" * 70)
    print(f"  product_agent tools : {[t.name for t in product_agent.tools]}")
    print(f"  order_agent tools   : {[t.name for t in order_agent.tools]}")

    # C.4 — 5+ test queries
    test_queries = [
        # (query, label)
        (
            "Find me running shoes under $150.",
            "1 — Product Search → product_agent",
        ),
        (
            "What is the status of order #CC-4821? My email is alice@example.com.",
            "2 — Order Status → order_agent",
        ),
        (
            "I want to return the items from order CC-3300. Items: SKU-007, SKU-008.",
            "3 — Return Request → order_agent",
        ),
        (
            "Is SKU-001 available in Chicago? Also tell me the status of order CC-3300 for bob@example.com.",
            "4 — Inventory Check + Order Combo (cross-domain ambiguous)",
        ),
        (
            "What's popular in your store?",
            "5 — Ambiguous Query → defaults to product_agent",
        ),
        (
            "Apply coupon FLASH50 to my $250 cart.",
            "6 — Coupon Application → product_agent",
        ),
        (
            "Track my shipment TRK-98123.",
            "7 — Shipment Tracking → order_agent",
        ),
    ]

    results = []
    for query, label in test_queries:
        result = orchestrate(query, product_agent, order_agent)
        display_result(result, label)
        results.append((label, result["agent_name"], result["reason"]))

    # Routing summary table
    print("\n" + "=" * 70)
    print("  ROUTING SUMMARY")
    print("=" * 70)
    print(f"  {'Query Label':<50} {'Agent':<16} {'Reason'}")
    print(f"  {'─' * 48} {'─' * 14} {'─' * 30}")
    for label, agent_name, reason in results:
        short_label = label[:48]
        print(f"  {short_label:<50} {agent_name:<16} {reason[:45]}")

    # C.5 — Reflection
    print(REFLECTION)


if __name__ == "__main__":
    main()
