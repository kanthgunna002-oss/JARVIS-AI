
def calculate_position(capital, risk_percent, entry_price, stop_loss):
    if capital <= 0:
        raise ValueError("Capital must be greater than zero")

    if not 0 < risk_percent <= 1:
        raise ValueError("Risk percent must be between 0 and 1")

    if entry_price <= 0 or stop_loss <= 0:
        raise ValueError("Prices must be greater than zero")

    risk_per_unit = abs(entry_price - stop_loss)

    if risk_per_unit == 0:
        raise ValueError("Entry and stop-loss cannot be equal")

    risk_amount = capital * (risk_percent / 100)

    quantity = int(risk_amount / risk_per_unit)

    return {
        "risk_amount": round(risk_amount, 2),
        "risk_per_unit": round(risk_per_unit, 2),
        "quantity": quantity
    }


def validate_trade(entry_price, stop_loss, signal):
    if entry_price <= 0 or stop_loss <= 0:
        return False

    if signal == "BUY" and stop_loss >= entry_price:
        return False

    if signal == "SELL" and stop_loss <= entry_price:
        return False

    return signal in ["BUY", "SELL"]
