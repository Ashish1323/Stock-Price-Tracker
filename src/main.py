import time
import json
from datetime import datetime, timedelta
from jugaad_data.nse import NSELive

# Configuration
# For Indices, the symbol must match exactly, e.g., "NIFTY 50" or "NIFTY BANK"
SYMBOL = "NIFTY 50"
MARKET_CLOSE = (15, 30)  # HH, MM


def fetch_and_filter_ticks(n, symbol, window_start, window_end):
    try:
        data = n.tick_data(symbol, indices=True)
        ticks = data.get('grapthData', [])

        filtered_samples = []
        for ts_ms, price in ticks:
            dt = datetime.fromtimestamp(ts_ms / 1000.0)
            if window_start <= dt <= window_end:
                filtered_samples.append({"price": float(price), "dt": dt})
        return filtered_samples
    except Exception as e:
        print(f"[ERROR] Failed to fetch tick data: {e}")
        return []


def fetch_day_ohlc_fallback(n, symbol):
    """
    Fetches the day's OHLC from live_index when tick_data is empty post-market.
    live_index always carries open/dayHigh/dayLow/lastPrice even after 3:30 PM.
    """
    try:
        index_data = n.live_index(symbol)
        row = index_data.get("data", [{}])[0]

        open_ = row.get("open")
        high = row.get("dayHigh")
        low = row.get("dayLow")
        close = row.get("lastPrice")
        ts = row.get("lastUpdateTime") or index_data.get("timestamp")

        if None in (open_, high, low, close):
            raise ValueError(f"Missing OHLC field in live_index response: {row}")

        return {
            "name": symbol,
            "source": "live_index_day_fallback",
            "last_update_time": ts,
            "open": float(open_),
            "high": float(high),
            "low": float(low),
            "close": float(close),
        }
    except Exception as e:
        print(f"[ERROR] Post-market fallback failed: {e}")
        return None


def build_ohlc(samples, symbol, window_start, window_end):
    base_res = {
        "name": symbol,
        "source": "tick_data",
        "window_start": window_start.strftime("%Y-%m-%d %H:%M:%S"),
        "window_end": window_end.strftime("%Y-%m-%d %H:%M:%S"),
        "sample_count": len(samples),
    }

    if not samples:
        base_res.update({"open": None, "high": None, "low": None, "close": None})
        return base_res

    prices = [x["price"] for x in samples]
    base_res.update({
        "open": prices[0],
        "high": max(prices),
        "low": min(prices),
        "close": prices[-1],
    })
    return base_res


def main():
    n = NSELive()

    now = datetime.now()
    window_start = now.replace(hour=15, minute=15, second=0, microsecond=0)
    window_end = now.replace(hour=15, minute=30, second=0, microsecond=0)
    market_close = now.replace(hour=MARKET_CLOSE[0], minute=MARKET_CLOSE[1], second=0, microsecond=0)

    print(f"Fetching tick data for {SYMBOL}...")

    samples = fetch_and_filter_ticks(n, SYMBOL, window_start, window_end)

    if not samples and now >= market_close:
        print(f"[INFO] No tick data found and market is closed — using post-market fallback.")
        ohlc = fetch_day_ohlc_fallback(n, SYMBOL)
        if ohlc:
            print("\nPost-Market Day OHLC (fallback):")
            print(json.dumps(ohlc, indent=2))
        else:
            print("[ERROR] Both tick data and post-market fallback failed.")
    else:
        ohlc = build_ohlc(samples, SYMBOL, window_start, window_end)
        print("\nCalculated OHLC from tick data:")
        print(json.dumps(ohlc, indent=2))


if __name__ == "__main__":
    main()