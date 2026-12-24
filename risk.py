def validate_order(o, capital, max_risk):
    if not o["symbol"]:
        return "Trading symbol ఖాళీగా ఉండకూడదు."
    if o["quantity"] < 1:
        return "Quantity కనీసం 1 ఉండాలి."
    if o["order_type"] == "LIMIT" and o["price"] <= 0:
        return "LIMIT order కోసం సరైన limit price ఇవ్వండి."
    if o["entry"] <= 0 or o["stop"] <= 0 or o["target"] <= 0:
        return "Entry, Stop-loss, Target ధరలు ఇవ్వాలి."
    if o["side"] == "BUY" and not (o["stop"] < o["entry"] < o["target"]):
        return "BUY కోసం Stop-loss < Entry < Target ఉండాలి."
    if o["side"] == "SELL" and not (o["target"] < o["entry"] < o["stop"]):
        return "SELL కోసం Target < Entry < Stop-loss ఉండాలి."
    ref_price = o["price"] if o["order_type"] == "LIMIT" else o["entry"]
    estimated_value = ref_price * o["quantity"]
    if estimated_value > capital:
        return f"Order విలువ ₹{estimated_value:.2f}; capital limit ₹{capital:.2f} మించకూడదు."
    risk = abs(o["entry"] - o["stop"]) * o["quantity"]
    if risk > max_risk:
        return f"Estimated risk ₹{risk:.2f}; per-trade risk limit ₹{max_risk:.2f} మించుతోంది."
    return None
