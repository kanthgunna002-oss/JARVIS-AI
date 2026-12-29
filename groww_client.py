
import os
from dotenv import load_dotenv
from growwapi import GrowwAPI


class GrowwClient:
    def __init__(self):
        load_dotenv()
        self.api = None
        self.access_token = None

    def test_connection(self):
        try:
            api_key = os.getenv("GROWW_API_KEY")
            api_secret = os.getenv("GROWW_API_SECRET")

            if not api_key or not api_secret:
                return {
                    "success": False,
                    "message": "Groww API credentials missing in .env"
                }

            self.access_token = GrowwAPI.get_access_token(
                api_key=api_key,
                secret=api_secret
            )

            self.api = GrowwAPI(self.access_token)

            return {
                "success": True,
                "message": "Groww API authentication successful"
            }

        except Exception as e:
            return {
                "success": False,
                "message": str(e)
            }

    def place_order(self, order):
        if self.api is None:
            raise RuntimeError("Groww API is not connected")

        raise RuntimeError(
            "Order placement requires a separate verified safety check."
        )
