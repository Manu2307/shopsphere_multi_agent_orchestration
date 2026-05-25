#!/bin/bash
# ==============================================================================
# ShopSphere — Demo Launcher
# Starts both the backend (FastAPI on :8000) and frontend (http.server on :3000)
# ==============================================================================

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo ""
echo -e "${PURPLE}╔══════════════════════════════════════════════════════════╗${NC}"
echo -e "${PURPLE}║${NC}   🛍️  ${CYAN}ShopSphere — AI Retail Assistant Demo${NC}              ${PURPLE}║${NC}"
echo -e "${PURPLE}║${NC}   Multi-Agent Orchestration with PII Guardrails       ${PURPLE}║${NC}"
echo -e "${PURPLE}╚══════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check for .env file
if [ ! -f "$PROJECT_ROOT/.env" ]; then
    echo -e "${YELLOW}⚠  No .env file found at $PROJECT_ROOT/.env${NC}"
    echo -e "${YELLOW}   Copy .env.example and add your API keys:${NC}"
    echo -e "${YELLOW}   cp $PROJECT_ROOT/.env.example $PROJECT_ROOT/.env${NC}"
    exit 1
fi

# Cleanup function
cleanup() {
    echo ""
    echo -e "${YELLOW}🛑 Shutting down ShopSphere...${NC}"
    if [ ! -z "$BACKEND_PID" ]; then
        kill $BACKEND_PID 2>/dev/null || true
    fi
    if [ ! -z "$FRONTEND_PID" ]; then
        kill $FRONTEND_PID 2>/dev/null || true
    fi
    echo -e "${GREEN}✓ All processes stopped.${NC}"
    exit 0
}

trap cleanup SIGINT SIGTERM

# --- Start Backend ---
echo -e "${BLUE}🚀 Starting backend (FastAPI on port 8000)...${NC}"
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT" python -m uvicorn q2_shopsphere.backend.app:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
echo -e "${GREEN}   ↳ Backend PID: $BACKEND_PID${NC}"

# Give backend time to start
sleep 3

# --- Start Frontend ---
echo -e "${BLUE}🌐 Starting frontend (port 3000)...${NC}"
cd "$SCRIPT_DIR/frontend"
python -m http.server 3000 --bind 0.0.0.0 &
FRONTEND_PID=$!
echo -e "${GREEN}   ↳ Frontend PID: $FRONTEND_PID${NC}"

echo ""
echo -e "${GREEN}══════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ ShopSphere is running!${NC}"
echo -e "${GREEN}══════════════════════════════════════════════════════════${NC}"
echo ""
echo -e "  ${CYAN}🌐 Frontend  →${NC}  http://localhost:3000"
echo -e "  ${CYAN}⚡ Backend   →${NC}  http://localhost:8000"
echo -e "  ${CYAN}📄 API Docs  →${NC}  http://localhost:8000/docs"
echo -e "  ${CYAN}💚 Health    →${NC}  http://localhost:8000/api/health"
echo ""
echo -e "  ${YELLOW}Press Ctrl+C to stop both servers${NC}"
echo ""

# Wait for background processes
wait
