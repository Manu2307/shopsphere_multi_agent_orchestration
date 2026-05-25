"""
ShopSphere — Part A: Tool Definitions & Basic Agent
====================================================
Demonstrates:
  A.1 Four @tool-decorated functions with full docstrings (imported from tools/)
  A.2 Programmatic inspection of tool metadata (name, description, args_schema)
  A.3 create_agent() using create_react_agent with max_iterations & system prompt
  A.4 Three test queries: product search, order status check, coupon application
"""

import json
import textwrap
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_react_agent, AgentExecutor
from langchain_core.prompts import PromptTemplate

# Import the four required tools from the backend tools package
from q2_shopsphere.backend.tools.product_tools import search_products, apply_coupon
from q2_shopsphere.backend.tools.order_tools import get_order_status
from q2_shopsphere.backend.tools.store_tools import get_store_hours

load_dotenv()


# ---------------------------------------------------------------------------
# A.2 — Helper: programmatically inspect tool metadata
# ---------------------------------------------------------------------------
def inspect_tool_metadata(tools: list) -> None:
    """Print each tool's name, description, and args_schema (fields, types, descriptions)."""
    separator = "=" * 70

    print(f"\n{separator}")
    print("  TOOL METADATA INSPECTION")
    print(separator)

    for tool in tools:
        schema = tool.args_schema.model_json_schema()
        properties = schema.get("properties", {})
        required_fields = schema.get("required", [])

        print(f"\n{'─' * 60}")
        print(f"  Tool Name   : {tool.name}")
        print(f"  Description : {textwrap.fill(tool.description, width=70, subsequent_indent='                ')}")
        print(f"  Args Schema :")

        for field_name, field_info in properties.items():
            field_type = field_info.get("type", field_info.get("anyOf", "unknown"))
            if isinstance(field_type, list):
                # anyOf / Optional
                types = [t.get("type", "?") for t in field_type if isinstance(t, dict)]
                field_type = " | ".join(types)
            field_desc = field_info.get("description", "No description")
            is_required = field_name in required_fields
            print(
                f"    • {field_name:<25} type={field_type!s:<15} "
                f"required={is_required!s:<6} desc='{field_desc[:55]}'"
            )

    print(f"\n{separator}\n")


# ---------------------------------------------------------------------------
# A.3 — create_agent() factory
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are ShopBot, the intelligent retail assistant for ShopSphere.
You help customers with product searches, order inquiries, coupon applications, 
and store information. Always be helpful, concise, and accurate.

You have access to the following tools:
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


def create_agent(tools: list, llm) -> AgentExecutor:
    """
    Build a ReAct-style AgentExecutor for ShopSphere.

    Args:
        tools: List of LangChain @tool-decorated callables.
        llm: An initialised LangChain chat model instance.

    Returns:
        Configured AgentExecutor with max_iterations=5 and error handling.
    """
    prompt = PromptTemplate.from_template(SYSTEM_PROMPT)
    react_agent = create_react_agent(llm=llm, tools=tools, prompt=prompt)

    executor = AgentExecutor(
        agent=react_agent,
        tools=tools,
        max_iterations=5,
        handle_parsing_errors=True,
        verbose=True,  # Shows full ReAct trace
        return_intermediate_steps=True,
    )
    return executor


# ---------------------------------------------------------------------------
# A.4 — Helper: print agent trace and final answer
# ---------------------------------------------------------------------------
def run_and_display(agent: AgentExecutor, query: str, query_label: str) -> None:
    """Invoke the agent, then print the full trace and final answer."""
    border = "█" * 70
    print(f"\n{border}")
    print(f"  QUERY [{query_label}]: {query}")
    print(border)

    result = agent.invoke({"input": query})

    print(f"\n{'─' * 60}")
    print("  INTERMEDIATE STEPS (Tool Calls & Observations):")
    print(f"{'─' * 60}")
    for i, (action, observation) in enumerate(result.get("intermediate_steps", []), 1):
        print(f"\n  Step {i}:")
        print(f"    Tool       : {action.tool}")
        print(f"    Tool Input : {json.dumps(action.tool_input, indent=6)}")
        print(f"    Observation: {textwrap.fill(str(observation), width=70, subsequent_indent='               ')}")

    print(f"\n{'─' * 60}")
    print(f"  FINAL ANSWER:\n  {result['output']}")
    print(f"{'─' * 60}\n")


# ---------------------------------------------------------------------------
# Main execution
# ---------------------------------------------------------------------------
def main():
    # --- LLM setup ---
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

    # --- A.1: Four tools ---
    tools = [search_products, get_order_status, apply_coupon, get_store_hours]

    # --- A.2: Inspect metadata ---
    inspect_tool_metadata(tools)

    # --- A.3: Create agent ---
    agent = create_agent(tools=tools, llm=llm)
    print("Agent created successfully.")
    print(f"  ↳ Max iterations : 5")
    print(f"  ↳ Handle parsing : True")
    print(f"  ↳ Tools wired    : {[t.name for t in tools]}\n")

    # --- A.4: Three test queries ---
    # Query 1: Product search
    run_and_display(
        agent,
        query="Find me running shoes under $150.",
        query_label="1 — Product Search",
    )

    # Query 2: Order status check
    run_and_display(
        agent,
        query="What is the status of order #CC-4821? My email is alice@example.com.",
        query_label="2 — Order Status",
    )

    # Query 3: Coupon application
    run_and_display(
        agent,
        query="Apply coupon code SUMMER20 to my cart total of $200.",
        query_label="3 — Coupon Application",
    )


if __name__ == "__main__":
    main()
