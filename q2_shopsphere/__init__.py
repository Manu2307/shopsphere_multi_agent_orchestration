"""
ShopSphere — Intelligent Retail Assistant Platform
==================================================
Q2 Assignment: Agent / Deep Agent / Multi-Agent with Tools

Package structure:
  q2_shopsphere/
    backend/
      tools/
        product_tools.py   — 5 product-domain @tool functions
        order_tools.py     — 4 order-domain @tool functions
        store_tools.py     — get_store_hours @tool function
        __init__.py        — tool exports
      agent_service.py     — Multi-agent orchestrator for the API
      app.py               — FastAPI server with guardrails
      guardrails.py        — PII & security input/output filters
    frontend/
      index.html           — Chat UI
      styles.css           — Styling
      app.js               — Frontend logic
    part_a_basic_agent.py  — Tool definitions, inspection, basic ReAct agent
    part_b_deep_agent.py   — Deep agent with Tavily web search
    part_c_multi_agent.py  — Multi-agent orchestration
    start.sh               — Demo launcher (backend + frontend)
    __init__.py
"""
