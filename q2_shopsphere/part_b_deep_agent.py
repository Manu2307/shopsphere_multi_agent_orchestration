"""
ShopSphere — Part B: Deep Agent with Tavily Web Search
=======================================================
Demonstrates:
  B.1 TavilySearchResults integrated as a 5th tool (max_results=3, retail domains)
  B.2 Local-only query  → get_order_status (no web search)
  B.3 Internet-only     → TavilySearchResults for trending brands
  B.4 Compound query    → Tavily → search_products → apply_coupon chain
  B.5 Reflection        → When to prefer local vs. web search, risks, policies
"""

import json
import textwrap
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain.agents import create_react_agent, AgentExecutor
from langchain_core.prompts import PromptTemplate

from q2_shopsphere.backend.tools.product_tools import search_products, apply_coupon
from q2_shopsphere.backend.tools.order_tools import get_order_status
from q2_shopsphere.backend.tools.store_tools import get_store_hours

load_dotenv()


# ---------------------------------------------------------------------------
# B.1 — Configure TavilySearchResults
# ---------------------------------------------------------------------------
def build_tavily_tool() -> TavilySearchResults:
    """
    Create a Tavily web-search tool scoped to retail contexts.

    Configuration rationale:
      - max_results=3 : limits API cost while giving enough diversity.
      - include_domains: focuses results on high-quality retail/fashion sources.
      - exclude_domains: avoids low-quality aggregators and ad-heavy pages.

    Tavily vs. Static Knowledge Base
    ---------------------------------
    A static knowledge base (e.g. product catalogue DB) is fast, consistent, and
    deterministic — ideal for first-party data. Tavily queries the live internet,
    returning real-time information that no static DB can hold: trending products,
    breaking news, competitor pricing, user-generated reviews, etc. The trade-off
    is latency (~1–3 s), cost (API credits), and synthesis risk (LLM must judge
    source credibility).
    """
    return TavilySearchResults(
        max_results=3,
        include_domains=[
            "runnersworld.com",
            "sneakernews.com",
            "footwearnews.com",
            "nicekicks.com",
            "solecollector.com",
            "runner'sworld.com",
            "rei.com",
        ],
        exclude_domains=[
            "pinterest.com",
            "reddit.com",  # user posts — low reliability
            "spam-site.com",
        ],
        name="web_search",
        description=(
            "Search the internet for up-to-date retail and product information "
            "such as trending brands, new releases, reviews, and market insights. "
            "Use this ONLY when local ShopSphere tools cannot answer the question. "
            "Do NOT use this for order status, coupons, or store hours — those have "
            "dedicated local tools."
        ),
    )


# ---------------------------------------------------------------------------
# Agent prompt for the deep agent
# ---------------------------------------------------------------------------
DEEP_AGENT_SYSTEM_PROMPT = """You are ShopBot Deep, an intelligent retail assistant for ShopSphere 
with access to both local store data and live internet search.

TOOL SELECTION POLICY:
- Use local tools (search_products, get_order_status, apply_coupon, get_store_hours) 
  for all ShopSphere-specific queries (orders, coupons, store info, product search).
- Use web_search ONLY for queries requiring live internet data that local tools cannot answer 
  (e.g., trending brands, external reviews, market trends).
- For compound queries, chain tools in logical order.

Available tools:
{tools}

Use the following format STRICTLY:

Question: the input question you must answer
Thought: you should always think about what to do and WHICH tool to use
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


def create_deep_agent(tools: list, llm) -> AgentExecutor:
    """Build the deep agent with Tavily as the 5th tool."""
    prompt = PromptTemplate.from_template(DEEP_AGENT_SYSTEM_PROMPT)
    react_agent = create_react_agent(llm=llm, tools=tools, prompt=prompt)

    return AgentExecutor(
        agent=react_agent,
        tools=tools,
        max_iterations=8,
        handle_parsing_errors=True,
        verbose=True,
        return_intermediate_steps=True,
    )


# ---------------------------------------------------------------------------
# Shared display helper
# ---------------------------------------------------------------------------
def run_and_display(agent: AgentExecutor, query: str, query_label: str) -> dict:
    """Invoke the agent, print the full ReAct trace, and return raw result."""
    border = "█" * 70
    print(f"\n{border}")
    print(f"  QUERY [{query_label}]:\n  {query}")
    print(border)

    result = agent.invoke({"input": query})

    print(f"\n{'─' * 60}")
    print("  TOOL CALLS & OBSERVATIONS:")
    print(f"{'─' * 60}")
    for i, (action, observation) in enumerate(result.get("intermediate_steps", []), 1):
        print(f"\n  Step {i} — Tool: {action.tool}")
        print(f"    Input      : {json.dumps(action.tool_input, indent=6)}")
        obs_short = str(observation)[:600] + ("..." if len(str(observation)) > 600 else "")
        print(f"    Observation: {textwrap.fill(obs_short, width=68, subsequent_indent='               ')}")

    print(f"\n{'─' * 60}")
    print(f"  FINAL ANSWER:\n  {result['output']}")
    print(f"{'─' * 60}\n")
    return result


# ---------------------------------------------------------------------------
# B.5 — Reflection
# ---------------------------------------------------------------------------
REFLECTION = """
╔══════════════════════════════════════════════════════════════════════════╗
║          B.5 REFLECTION — Local Tools vs. Web Search                    ║
╚══════════════════════════════════════════════════════════════════════════╝

WHEN TO PREFER LOCAL TOOLS
Local tools should always be the first choice for any query answerable from
first-party ShopSphere data: order status, coupon validation, product catalogue
search, and store hours. They are fast (milliseconds), deterministic,
cost-free (no API credits), and carry zero hallucination risk because they
return structured data directly from the database. An agent should bias
towards local tools via explicit instructions in the system prompt (a tool-
selection policy) so the LLM does not reach for web search by default.

WHEN TO USE WEB SEARCH
Web search (Tavily) is necessary when the user asks about information that
does not exist in any local system — trending products, competitor pricing,
new brand releases, real-time news, or expert reviews. In these cases,
Tavily retrieves live snippets that the agent synthesises into an answer,
providing current context that no static database can offer.

RISKS OF INTERNET ACCESS
1. Hallucination risk: The LLM must judge source credibility and synthesise
   across potentially contradictory snippets. Unverified claims may surface.
2. Latency: A Tavily call adds 1–3 seconds; multiple calls compound this.
3. Cost: Each Tavily search consumes API credits, raising operational cost.
4. Prompt injection: Malicious web content could attempt to hijack agent
   reasoning via hidden instructions in scraped pages.
5. Data freshness issues: Even "live" results may be hours old for fast-
   moving topics.

HOW TO ADD A TOOL-SELECTION POLICY
A robust policy combines three layers: (a) a system-prompt rule set that
explicitly maps query types to tool priorities; (b) a lightweight classifier
or regex pre-filter that tags the query before the agent sees it, guiding
tool choice; and (c) a confidence threshold — if all local tools return
empty results, allow web search as a fallback. This layered approach
minimises unnecessary API calls while preserving breadth of knowledge.
"""


# ---------------------------------------------------------------------------
# Main execution
# ---------------------------------------------------------------------------
def main():
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)
    tavily_tool = build_tavily_tool()

    tools = [search_products, get_order_status, apply_coupon, get_store_hours, tavily_tool]
    print(f"\nDeep Agent tools: {[t.name for t in tools]}")

    agent = create_deep_agent(tools=tools, llm=llm)

    # --- B.2: Local-only query ---
    run_and_display(
        agent,
        query="What is the status of order #CC-4821? My email is alice@example.com.",
        query_label="B.2 — Local Only (Order Status)",
    )

    # --- B.3: Internet-only query ---
    run_and_display(
        agent,
        query="What are the top trending sneaker brands right now?",
        query_label="B.3 — Internet Only (Trending Brands)",
    )

    # --- B.4: Compound multi-tool query ---
    run_and_display(
        agent,
        query=(
            "Find me trending running shoes under $150 and apply coupon SUMMER20 "
            "to a $200 cart."
        ),
        query_label="B.4 — Compound (Tavily → search_products → apply_coupon)",
    )

    # --- B.5: Print reflection ---
    print(REFLECTION)


if __name__ == "__main__":
    main()
