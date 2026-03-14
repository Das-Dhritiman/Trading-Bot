import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from bot.client import BinanceFuturesClient, BinanceClientError

logger = logging.getLogger(__name__)


@dataclass
class OrderResult:
    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    stop_price: Optional[str] = None
    time_in_force: Optional[str] = None
    error_message: Optional[str] = None
    raw_response: Dict[str, Any] = field(default_factory=dict)

    def print_summary(self) -> None:
        sep = "─" * 52
        if self.success:
            print(f"\n Order Placed Successfully")
            print(sep)
            print(f"  Order ID       : {self.order_id}")
            print(f"  Client Order ID: {self.client_order_id}")
            print(f"  Symbol         : {self.symbol}")
            print(f"  Side           : {self.side}")
            print(f"  Type           : {self.order_type}")
            print(f"  Status         : {self.status}")
            print(f"  Orig Quantity  : {self.orig_qty}")
            print(f"  Executed Qty   : {self.executed_qty}")
            if self.avg_price and float(self.avg_price) > 0:
                print(f"  Avg Fill Price : {self.avg_price}")
            if self.stop_price and float(self.stop_price) > 0:
                print(f"  Stop Price     : {self.stop_price}")
            if self.price and float(self.price) > 0:
                print(f"  Limit Price    : {self.price}")
            if self.time_in_force:
                print(f"  Time-in-Force  : {self.time_in_force}")
            print(sep)
        else:
            print(f"\n❌  Order Failed")
            print(sep)
            print(f"  Error: {self.error_message}")
            print(sep)


def _parse_response(raw: Dict[str, Any]) -> OrderResult:
    return OrderResult(
        success=True,
        order_id=raw.get("orderId"),
        client_order_id=raw.get("clientOrderId"),
        symbol=raw.get("symbol"),
        side=raw.get("side"),
        order_type=raw.get("type"),
        status=raw.get("status"),
        orig_qty=raw.get("origQty"),
        executed_qty=raw.get("executedQty"),
        avg_price=raw.get("avgPrice"),
        price=raw.get("price"),
        stop_price=raw.get("stopPrice"),
        time_in_force=raw.get("timeInForce"),
        raw_response=raw,
    )


class OrderManager:
    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    @staticmethod
    def _fmt(value: Any, decimals: int = 8) -> str:
        if isinstance(value, Decimal):
            return f"{value:.{decimals}f}".rstrip("0").rstrip(".")
        return str(value)

    def place_market_order(self, symbol, side, quantity) -> OrderResult:
        params = {"symbol": symbol, "side": side, "type": "MARKET", "quantity": self._fmt(quantity)}
        logger.info("Placing MARKET order | symbol=%s side=%s qty=%s", symbol, side, params["quantity"])
        try:
            raw = self.client.place_order(**params)
            logger.info("MARKET order accepted | orderId=%s status=%s", raw.get("orderId"), raw.get("status"))
            return _parse_response(raw)
        except BinanceClientError as exc:
            logger.error("Failed to place MARKET order: %s", exc)
            return OrderResult(success=False, error_message=str(exc))

    def place_limit_order(self, symbol, side, quantity, price, time_in_force="GTC") -> OrderResult:
        params = {
            "symbol": symbol, "side": side, "type": "LIMIT",
            "quantity": self._fmt(quantity), "price": self._fmt(price), "timeInForce": time_in_force,
        }
        logger.info("Placing LIMIT order | symbol=%s side=%s qty=%s price=%s tif=%s",
                    symbol, side, params["quantity"], params["price"], time_in_force)
        try:
            raw = self.client.place_order(**params)
            logger.info("LIMIT order accepted | orderId=%s status=%s", raw.get("orderId"), raw.get("status"))
            return _parse_response(raw)
        except BinanceClientError as exc:
            logger.error("Failed to place LIMIT order: %s", exc)
            return OrderResult(success=False, error_message=str(exc))

    def place_stop_order(self, symbol, side, quantity, stop_price, limit_price, time_in_force="GTC") -> OrderResult:

        params = {
            "symbol": symbol, "side": side, "type": "STOP",
            "quantity": self._fmt(quantity),
            "stopPrice": self._fmt(stop_price),
            "price": self._fmt(limit_price),
            "timeInForce": time_in_force,
        }
        logger.info("Placing STOP order | symbol=%s side=%s qty=%s stopPrice=%s limitPrice=%s",
                    symbol, side, params["quantity"], params["stopPrice"], params["price"])
        try:
            raw = self.client.place_order(**params)
            logger.info("STOP order accepted | orderId=%s status=%s", raw.get("orderId"), raw.get("status"))
            return _parse_response(raw)
        except BinanceClientError as exc:
            logger.error("Failed to place STOP order: %s", exc)
            return OrderResult(success=False, error_message=str(exc))

    def place_order(self, symbol, side, order_type, quantity,
                    price=None, stop_price=None, time_in_force="GTC") -> OrderResult:
        if order_type == "MARKET":
            return self.place_market_order(symbol, side, quantity)
        elif order_type == "LIMIT":
            if price is None:
                return OrderResult(success=False, error_message="Price required for LIMIT orders.")
            return self.place_limit_order(symbol, side, quantity, price, time_in_force)
        elif order_type == "STOP":
            if stop_price is None or price is None:
                return OrderResult(success=False,
                    error_message="STOP orders need both --stop-price and --price (limit price).")
            return self.place_stop_order(symbol, side, quantity, stop_price, price, time_in_force)
        else:
            msg = f"Unsupported order type: {order_type}"
            logger.error(msg)
            return OrderResult(success=False, error_message=msg)