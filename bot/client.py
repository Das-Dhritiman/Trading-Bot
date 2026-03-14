import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

logger = logging.getLogger(__name__)

import os
from dotenv import load_dotenv

load_dotenv()

API_KEY    = os.environ.get("BINANCE_API_KEY", "")
API_SECRET = os.environ.get("BINANCE_API_SECRET", "")

BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5000  


class BinanceClientError(Exception):
    def __init__(self, message: str, code: Optional[int] = None, response_text: str = ""):
        super().__init__(message)
        self.code = code
        self.response_text = response_text


class BinanceFuturesClient:

    def __init__(self, api_key: str = API_KEY, api_secret: str = API_SECRET):
        if api_key == "YOUR_TESTNET_API_KEY" or api_secret == "YOUR_TESTNET_API_SECRET":
            raise BinanceClientError(
                "API credentials not set. Open bot/client.py and replace "
                "API_KEY / API_SECRET with your Testnet credentials."
            )
        self.api_key = api_key
        self.api_secret = api_secret
        self.session = requests.Session()
        self.session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.debug("BinanceFuturesClient initialised (base_url=%s)", BASE_URL)

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = True,
    ) -> Dict[str, Any]:
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{BASE_URL}{endpoint}"
        safe_params = {k: v for k, v in params.items() if k != "signature"}
        logger.info("→ %s %s  params=%s", method.upper(), endpoint, safe_params)

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params if method.upper() == "GET" else None,
                data=params if method.upper() == "POST" else None,
                timeout=10,
            )
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error reaching %s: %s", url, exc)
            raise BinanceClientError(f"Network error: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s", exc)
            raise BinanceClientError("Request timed out.") from exc

        logger.debug("← HTTP %s  body=%s", response.status_code, response.text[:500])

        # Parse JSON
        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response: %s", response.text[:300])
            raise BinanceClientError(
                f"Unexpected non-JSON response (HTTP {response.status_code}).",
                response_text=response.text,
            )

        # Binance error payloads always contain a "code" key (negative integer)
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            msg = data.get("msg", "Unknown API error")
            code = data["code"]
            logger.error("Binance API error code=%s msg=%s", code, msg)
            raise BinanceClientError(f"Binance API error [{code}]: {msg}", code=code)

        if not response.ok:
            logger.error("HTTP %s – %s", response.status_code, response.text[:300])
            raise BinanceClientError(
                f"HTTP {response.status_code}: {response.text[:200]}",
                response_text=response.text,
            )

        logger.info("← %s %s  status=%s", method.upper(), endpoint, response.status_code)
        return data

    # ─ public API methods 

    def get_server_time(self) -> int:
        data = self._request("GET", "/fapi/v1/time", signed=False)
        return data["serverTime"]

    def get_exchange_info(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v1/exchangeInfo", signed=False)

    def place_order(self, **kwargs) -> Dict[str, Any]:
        return self._request("POST", "/fapi/v1/order", params=kwargs, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        params = {"symbol": symbol, "orderId": order_id}
        return self._request("GET", "/fapi/v1/order", params=params, signed=True)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        params = {"symbol": symbol, "orderId": order_id}
        return self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)

    def get_account(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v2/account", signed=True)