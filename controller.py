from typing import List
from fastapi.middleware.gzip import GZipMiddleware
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from contextlib import asynccontextmanager
import logging
from utils.settings import settings
from mt5_service import mt5_client
from fastapi.staticfiles import StaticFiles
from models import (
    TradeRequest, 
    TradeResponse, 
    PriceResponse, 
    BalanceResponse, 
    OrderStatusResponse,
    WebhookPayload,
    PositionResponse
)

# Configure Logging
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("API")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Connect to MT5
    if not mt5_client.initialize():
        logger.critical("Failed to connect to MT5 on startup. Exiting...")
        # In production, you might want to retry or exit process
    yield
    # Shutdown: Disconnect
    mt5_client.shutdown()

app = FastAPI(
    title="MT5 Python Backend",
    description="Production-ready API for MetaTrader 5 integration",
    version="1.0.0",
    lifespan=lifespan
)

@app.get("/api")
def health_check():
    return {"status": "running", "mt5_connected": mt5_client.connected}

# 1. Fetch Prices
@app.get("/api/price/{symbol}", response_model=PriceResponse)
def fetch_price(symbol: str):
    try:
        return mt5_client.get_price(symbol.upper())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# 2. Fetch Balance
@app.get("/api/balance", response_model=BalanceResponse)
def fetch_balance():
    try:
        return mt5_client.get_balance()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 3. Execute Trades
# @app.post("/api/trade", response_model=TradeResponse)
# def execute_trade(trade: TradeRequest):
#     """
#     Executes a Market Order (Buy/Sell).
#     """
#     try:
#         return mt5_client.execute_trade(trade)
#     except RuntimeError as e:
#         raise HTTPException(status_code=502, detail=str(e)) # 502 Bad Gateway for upstream errors
#     except ValueError as e:
#         raise HTTPException(status_code=400, detail=str(e))
#     except Exception as e:
#         logger.exception("Unexpected error executing trade")
#         raise HTTPException(status_code=500, detail="Internal Server Error")

# 4. Check Order Status
@app.get("/api/order/{ticket_id}", response_model=OrderStatusResponse)
def check_order_status(ticket_id: int):
    try:
        return mt5_client.check_order_status(ticket_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/positions", response_model=List[PositionResponse])
def fetch_positions():
    """
    Fetches all currently open positions.
    """
    try:
        return mt5_client.get_open_positions()
    except Exception as e:
        logger.error(f"Error fetching positions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Webhook Endpoint
@app.post("/api/webhook")
def webhook_signal(payload: WebhookPayload, background_tasks: BackgroundTasks):
    """
    Receives signals (e.g., from TradingView) and executes trades.
    Uses background tasks to ensure webhook responds quickly.
    """
    if payload.passphrase != "your_secret_passphrase": # Simple security check
        raise HTTPException(status_code=401, detail="Invalid passphrase")

    # Map webhook payload to internal TradeRequest
    trade_request = TradeRequest(
        symbol=payload.symbol.upper(),
        action=payload.side.upper(),
        volume=payload.qty,
        comment="Webhook Signal"
    )

    # Execute synchronously here for simplicity, or use background_tasks.add_task
    # for non-blocking execution if high throughput is needed.
    # Given MT5 is synchronous, blocking the thread is actually safer to prevent race conditions
    # unless using a proper queue system.
    try:
        result = mt5_client.execute_trade(trade_request)
        return {"status": "processed", "order_id": result.order_id}
    except Exception as e:
        logger.error(f"Webhook trade failed: {e}")
        raise HTTPException(status_code=400, detail=str(e))

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.mount("/", StaticFiles(directory="frontend", html=True), name="static")
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("controller:app", host=settings.API_HOST, port=settings.API_PORT, reload=True)