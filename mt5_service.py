from typing import List

import MetaTrader5 as mt5
import logging
from utils.settings import settings
from models import TradeRequest, TradeResponse, PriceResponse, BalanceResponse, OrderStatusResponse, PositionResponse
from datetime import datetime

logger = logging.getLogger(__name__)

class MT5Service:
    def __init__(self):
        self.connected = False

    def initialize(self) -> bool:
        """
        Initializes the connection to the MT5 terminal.
        """
        logger.info("Initializing MT5 connection...")
        
        # Initialize with specific path if provided, else default
        if settings.MT5_PATH:
            if not mt5.initialize(path=settings.MT5_PATH):
                logger.error(f"initialize() failed, error code = {mt5.last_error()}")
                return False
        else:
            if not mt5.initialize():
                logger.error(f"initialize() failed, error code = {mt5.last_error()}")
                return False

        # Login
        authorized = mt5.login(
            login=settings.MT5_LOGIN, 
            password=settings.MT5_PASSWORD, 
            server=settings.MT5_SERVER
        )
        
        if authorized:
            self.connected = True
            logger.info(f"Connected to MT5 account #{settings.MT5_LOGIN}")
        else:
            logger.error(f"Failed to connect to account #{settings.MT5_LOGIN}, error code: {mt5.last_error()}")
            self.connected = False
            
        return self.connected

    def shutdown(self):
        mt5.shutdown()
        self.connected = False
        logger.info("MT5 connection shut down.")

    def get_balance(self) -> BalanceResponse:
        if not self.connected:
            raise ConnectionError("MT5 not connected")
            
        account_info = mt5.account_info()
        if account_info is None:
            raise ValueError(f"Failed to fetch account info: {mt5.last_error()}")

        return BalanceResponse(
            login=account_info.login,
            balance=account_info.balance,
            equity=account_info.equity,
            profit=account_info.profit,
            currency=account_info.currency
        )

    def get_price(self, symbol: str) -> PriceResponse:
        if not self.connected:
            raise ConnectionError("MT5 not connected")

        # Ensure symbol is selected in Market Watch
        if not mt5.symbol_select(symbol, True):
             raise ValueError(f"Symbol {symbol} not found or couldn't be selected.")

        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            raise ValueError(f"Failed to get tick for {symbol}")

        return PriceResponse(
            symbol=symbol,
            bid=tick.bid,
            ask=tick.ask,
            time=datetime.fromtimestamp(tick.time)
        )

    def execute_trade(self, trade: TradeRequest) -> TradeResponse:
        if not self.connected:
            raise ConnectionError("MT5 not connected")

        # Check symbol
        symbol_info = mt5.symbol_info(trade.symbol)
        if symbol_info is None:
             raise ValueError(f"Symbol {trade.symbol} not found")
        
        if not symbol_info.visible:
            if not mt5.symbol_select(trade.symbol, True):
                 raise ValueError(f"Symbol {trade.symbol} not visible and cannot be selected")

        # Determine Order Type and Price
        action_type = mt5.TRADE_ACTION_DEAL
        if trade.action == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            price = mt5.symbol_info_tick(trade.symbol).ask
        else:
            order_type = mt5.ORDER_TYPE_SELL
            price = mt5.symbol_info_tick(trade.symbol).bid

        request = {
            "action": action_type,
            "symbol": trade.symbol,
            "volume": trade.volume,
            "type": order_type,
            "price": price,
            "deviation": trade.deviation,
            "magic": 234000,
            "comment": trade.comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC, # Use IOC or FOK depending on broker
        }

        if trade.sl:
            request["sl"] = trade.sl
        if trade.tp:
            request["tp"] = trade.tp

        # Send Order
        result = mt5.order_send(request)
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            raise RuntimeError(f"Order failed: {result.comment} (Retcode: {result.retcode})")

        return TradeResponse(
            order_id=result.order,
            volume=result.volume,
            price=result.price,
            status="FILLED" if result.retcode == mt5.TRADE_RETCODE_DONE else "FAILED",
            comment=result.comment
        )

    def check_order_status(self, ticket_id: int) -> OrderStatusResponse:
        if not self.connected:
            raise ConnectionError("MT5 not connected")

        # Check history (for completed/canceled orders)
        history = mt5.history_orders_get(ticket=ticket_id)
        
        if history and len(history) > 0:
            order = history[0]
            # Map state integer to string (Simplified)
            states = {0: "STARTED", 1: "PLACED", 2: "CANCELED", 3: "PARTIAL", 4: "FILLED", 5: "REJECTED", 6: "EXPIRED"}
            state_str = states.get(order.state, "UNKNOWN")
            
            # Map type integer to string
            types = {0: "BUY", 1: "SELL"}
            type_str = types.get(order.type, str(order.type))

            return OrderStatusResponse(
                ticket=order.ticket,
                symbol=order.symbol,
                type=type_str,
                state=state_str,
                volume_initial=order.volume_initial,
                volume_current=order.volume_current,
                price_open=order.price_open,
                time_setup=datetime.fromtimestamp(order.time_setup)
            )
        
        raise ValueError(f"Order {ticket_id} not found in history.")

    def get_open_positions(self) -> List[PositionResponse]:
        if not self.connected:
            raise ConnectionError("MT5 not connected")

        # Get all open positions
        positions = mt5.positions_get()

        if positions is None:
            # If there is an error (not just empty), positions is None.
            # If empty, it returns an empty tuple ().
            error_code = mt5.last_error()
            if error_code != (1, 'Success'):  # Sometimes last_error is not cleared
                logger.warning(f"positions_get returned None. Error: {error_code}")
            return []

        results = []
        for pos in positions:
            # Map type integer to string (0=BUY, 1=SELL)
            type_str = "BUY" if pos.type == 0 else "SELL"

            results.append(PositionResponse(
                ticket=pos.ticket,
                symbol=pos.symbol,
                type=type_str,
                volume=pos.volume,
                price_open=pos.price_open,
                price_current=pos.price_current,
                sl=pos.sl,
                tp=pos.tp,
                profit=pos.profit,
                swap=pos.swap,
                comment=pos.comment,
                time=datetime.fromtimestamp(pos.time)
            ))

        return results
mt5_client = MT5Service()