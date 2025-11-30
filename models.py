from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime

class TradeRequest(BaseModel):
    symbol: str
    action: Literal["BUY", "SELL"]
    volume: float = Field(..., gt=0.0, description="Lot size")
    sl: Optional[float] = Field(None, description="Stop Loss price")
    tp: Optional[float] = Field(None, description="Take Profit price")
    deviation: int = Field(20, description="Max deviation in points")
    comment: str = "FastAPI Order"

class TradeResponse(BaseModel):
    order_id: int
    volume: float
    price: float
    status: str
    comment: str

class PriceResponse(BaseModel):
    symbol: str
    bid: float
    ask: float
    time: datetime

class BalanceResponse(BaseModel):
    login: int
    balance: float
    equity: float
    profit: float
    currency: str

class OrderStatusResponse(BaseModel):
    ticket: int
    symbol: str
    type: str
    state: str
    volume_initial: float
    volume_current: float
    price_open: float
    time_setup: datetime

class PositionResponse(BaseModel):
    ticket: int
    symbol: str
    type: str
    volume: float
    price_open: float
    price_current: float
    sl: float
    tp: float
    profit: float
    swap: float
    comment: str
    time: datetime
    
class WebhookPayload(BaseModel):
    """
    Generic payload for receiving signals from TradingView or other sources.
    """
    passphrase: str
    symbol: str
    side: Literal["buy", "sell"]
    qty: float