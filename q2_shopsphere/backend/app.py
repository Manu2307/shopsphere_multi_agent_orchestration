"""
ShopSphere — FastAPI Backend Server
=====================================
Provides the REST API for the ShopSphere chat frontend.

Endpoints:
  POST /api/chat    — Process a user message through the agent system
  GET  /api/health  — Health check
"""

import os
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from q2_shopsphere.backend.models import Product
from q2_shopsphere.backend.product_catalog import products_from_tool_observations

# Ensure the project root is on sys.path so q2_shopsphere imports work
_project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from dotenv import load_dotenv

# Load .env from the project root
_env_path = os.path.join(_project_root, ".env")
load_dotenv(_env_path)

from q2_shopsphere.backend.agent_service import agent_service
from q2_shopsphere.backend.guardrails import check_input, sanitize_output
from q2_shopsphere.backend.auth import register_user, authenticate_user, decode_token
from q2_shopsphere.backend.database import get_db
from q2_shopsphere.backend.seed_data import run_seed


# ---------------------------------------------------------------------------
# Lifespan: initialize agents on startup
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize agent service on startup, cleanup on shutdown."""
    print("\n🚀 ShopSphere Backend starting up...")
    run_seed()
    agent_service.initialize()
    print("✅ Ready to receive queries\n")
    yield
    print("\n🛑 ShopSphere Backend shutting down...")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="ShopSphere API",
    description="Intelligent retail assistant with PII guardrails",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow frontend origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Security scheme
# ---------------------------------------------------------------------------
_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> str:
    """Extract and validate JWT from the Authorization header; returns user email."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required")

    payload = decode_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return payload["sub"]


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------
class AuthRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    success: bool
    message: str
    token: Optional[str] = None
    email: Optional[str] = None


class ChatRequest(BaseModel):
    message: str


class ProductResponse(BaseModel):
    sku: str
    name: str
    category: str
    brand: str
    price: float
    stock: int
    image_url: str


class ChatResponse(BaseModel):
    response: str
    agent: str
    routing_reason: str
    tools_used: list
    blocked: bool
    guardrail_reason: str
    processing_time_ms: float
    products: List[ProductResponse] = []


def _resolve_chat_products(db: Session, tools_used: list) -> List[ProductResponse]:
    """Build product cards for the UI from product-tool observations."""
    raw = products_from_tool_observations(db, tools_used)
    return [ProductResponse(**item) for item in raw]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/products", response_model=List[ProductResponse])
async def get_products_catalog(db: Session = Depends(get_db)):
    """List all catalog products with image URLs (public)."""
    products = db.execute(
        select(Product).options(joinedload(Product.category)).order_by(Product.sku)
    ).scalars().unique().all()
    return [
        ProductResponse(
            sku=p.sku,
            name=p.name,
            category=p.category.name,
            brand=p.brand,
            price=float(p.price),
            stock=p.stock,
            image_url=p.image_url,
        )
        for p in products
    ]


@app.get("/api/products/{sku}", response_model=ProductResponse)
async def get_product(sku: str, db: Session = Depends(get_db)):
    """Get one product by SKU including its image URL (public)."""
    product = db.execute(
        select(Product).options(joinedload(Product.category)).where(Product.sku == sku.upper())
    ).unique().scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail=f"Product '{sku}' not found")
    return ProductResponse(
        sku=product.sku,
        name=product.name,
        category=product.category.name,
        brand=product.brand,
        price=float(product.price),
        stock=product.stock,
        image_url=product.image_url,
    )


@app.get("/api/health")
async def health_check():
    """Health check endpoint (public — no auth required)."""
    return {
        "status": "healthy",
        "service": "ShopSphere API",
        "version": "1.0.0",
    }


# ---------------------------------------------------------------------------
# Auth endpoints (public)
# ---------------------------------------------------------------------------
@app.post("/api/auth/register", response_model=AuthResponse)
async def register(request: AuthRequest, db: Session = Depends(get_db)):
    """Register a new user account."""
    result = register_user(db, request.email, request.password)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)
    return AuthResponse(
        success=True,
        message=result.message,
        token=result.token,
        email=result.email,
    )


@app.post("/api/auth/login", response_model=AuthResponse)
async def login(request: AuthRequest, db: Session = Depends(get_db)):
    """Authenticate and receive a JWT token."""
    result = authenticate_user(db, request.email, request.password)
    if not result.success:
        raise HTTPException(status_code=401, detail=result.message)
    return AuthResponse(
        success=True,
        message=result.message,
        token=result.token,
        email=result.email,
    )


@app.get("/api/auth/verify")
async def verify_token(email: str = Depends(get_current_user)):
    """Verify that the current token is still valid."""
    return {"valid": True, "email": email}


# ---------------------------------------------------------------------------
# Chat endpoint (protected)
# ---------------------------------------------------------------------------
@app.post("/api/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    email: str = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Process a user message through the guardrail + agent pipeline.

    Pipeline:
      1. Input guardrail check (block PII extraction attempts)
      2. Agent processing (route to product/order agent)
      3. Output guardrail check (redact any leaked PII)
    """
    _ = email  # authenticated user (available for future per-user features)
    message = request.message.strip()

    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    start_time = time.time()

    # --- Step 1: Input guardrail ---
    input_check = check_input(message)
    if input_check.is_blocked:
        elapsed = (time.time() - start_time) * 1000
        print(f"[Guardrail] ⛔ BLOCKED input: {input_check.reason}")
        return ChatResponse(
            response=input_check.sanitized_text,
            agent="guardrail",
            routing_reason="blocked_by_input_guardrail",
            tools_used=[],
            blocked=True,
            guardrail_reason=input_check.reason,
            processing_time_ms=round(elapsed, 2),
            products=[],
        )

    # --- Step 2: Agent processing ---
    try:
        result = agent_service.process_query(message)
    except Exception as e:
        elapsed = (time.time() - start_time) * 1000
        print(f"[Agent] ❌ Error: {e}")
        return ChatResponse(
            response="I'm having trouble processing your request right now. Please try again.",
            agent="error",
            routing_reason="agent_error",
            tools_used=[],
            blocked=False,
            guardrail_reason="",
            processing_time_ms=round(elapsed, 2),
            products=[],
        )

    # --- Step 3: Output guardrail ---
    output_check = sanitize_output(result["response"])
    if output_check.reason != "Response passed output guardrail checks":
        print(f"[Guardrail] 🔒 Output redacted: {output_check.reason}")

    elapsed = (time.time() - start_time) * 1000
    tools_used = result.get("tools_used", [])

    return ChatResponse(
        response=output_check.sanitized_text,
        agent=result.get("agent", "unknown"),
        routing_reason=result.get("routing_reason", ""),
        tools_used=tools_used,
        blocked=False,
        guardrail_reason=output_check.reason,
        processing_time_ms=round(elapsed, 2),
        products=_resolve_chat_products(db, tools_used),
    )


# ---------------------------------------------------------------------------
# Run directly: python app.py
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
