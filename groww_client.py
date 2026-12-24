
import os

class GrowwClient:
    def __init__(self):
        try:
            from growwapi import GrowwAPI
        except ImportError as exc:
            raise RuntimeError(
                "Groww SDK is not installed. Run start_windows.bat again."
            ) from exc

        api_key = os.getenv("GROWW_API_KEY")
        api_secret = os.getenv("GROWW_API_SECRET")

        if not api_key or not api_secret:
            raise RuntimeError(
                "API Key or Secret missing in local .env file."
            )

        token = GrowwAPI.get_access_token(
            api_key=api_key,
            secret=api_secret
        )
        self.api = GrowwAPI(token)

    def test_connection(self):
        try:
            profile = self.api.get_user_profile()
            return {
                "success": True,
                "message": "Groww API Connected Successfully",
                "profile": profile
            }
        except Exception as exc:
            return {
                "success": False,
                "message": str(exc)
            }

    def place_order(self, order):
        g = self.api
        return g.place_order(
            trading_symbol=order["symbol"],
            quantity=order["quantity"],
            validity=g.VALIDITY_DAY,
            exchange=getattr(g, f"EXCHANGE_{order['exchange']}"),
            segment=getattr(g, f"SEGMENT_{order['segment']}"),
            product=g.PRODUCT_CNC if order["segment"] == "CASH" else g.PRODUCT_MIS,
            order_type=g.ORDER_TYPE_LIMIT if order["order_type"] == "LIMIT" else g.ORDER_TYPE_MARKET,
            transaction_type=g.TRANSACTION_TYPE_BUY if order["side"] == "BUY" else g.TRANSACTION_TYPE_SELL,
            price=order["price"] if order["order_type"] == "LIMIT" else 0,
        )
