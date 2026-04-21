import time
import json
from datetime import datetime, timedelta
from jugaad_data.nse import NSELive


POLL_INTERVAL_SECONDS = 10
WINDOW_MINUTES = 15
INDEX_NAME = "NIFTY 50"


def parse_nse_timestamp(ts: str):
    if not ts:
        return None
    try:
        clean_ts = ts.replace(" IST", "").strip()
        return datetime.strptime(clean_ts, "%d-%b-%Y %H:%M:%S")
    except Exception:
        return None


def fetch_index_ltp(n, index_name, retries=3):
    for attempt in range(retries):
        try:
            index_data = n.live_index(index_name)
            data_list = index_data.get("data", [])

            if not data_list:
                raise ValueError("No index data returned")

            row = data_list[0]

            last_price = row.get("lastPrice")
            ts = row.get("lastUpdateTime") or index_data.get("timestamp")

            if last_price is None:
                raise ValueError("lastPrice not found in index response")

            return {
                "name": row.get("symbol", index_name),
                "price": float(last_price),
                "api_timestamp": ts,
                "parsed_api_timestamp": parse_nse_timestamp(ts),
                "fetched_at_local": datetime.now(),
            }

        except Exception as e:
            print(f"[WARN] Attempt {attempt + 1} failed: {e}")
            if attempt < retries - 1:
                time.sleep(2)

    return None


def build_ohlc(samples, index_name, window_start, window_end):
    if not samples:
        return {
            "name": index_name,
            "window_start": window_start.strftime("%Y-%m-%d %H:%M:%S"),
            "window_end": window_end.strftime("%Y-%m-%d %H:%M:%S"),
            "sample_count": 0,
            "open": None,
            "high": None,
            "low": None,
            "close": None,
        }

    prices = [x["price"] for x in samples]

    return {
        "name": index_name,
        "window_start": window_start.strftime("%Y-%m-%d %H:%M:%S"),
        "window_end": window_end.strftime("%Y-%m-%d %H:%M:%S"),
        "sample_count": len(samples),
        "open": prices[0],
        "high": max(prices),
        "low": min(prices),
        "close": prices[-1],
    }


def main():
    n = NSELive()
    samples = []

    window_start = datetime.now()
    window_end = window_start + timedelta(minutes=WINDOW_MINUTES)

    print(json.dumps({
        "status": "started",
        "type": "index",
        "name": INDEX_NAME,
        "poll_interval_seconds": POLL_INTERVAL_SECONDS,
        "window_minutes": WINDOW_MINUTES,
        "window_start": window_start.strftime("%Y-%m-%d %H:%M:%S"),
        "window_end": window_end.strftime("%Y-%m-%d %H:%M:%S"),
    }, indent=2))

    while datetime.now() < window_end:
        sample = fetch_index_ltp(n, INDEX_NAME)

        if sample:
            samples.append(sample)
            print(json.dumps({
                "event": "sample_captured",
                "type": "index",
                "name": sample["name"],
                "price": sample["price"],
                "api_timestamp": sample["api_timestamp"],
                "fetched_at_local": sample["fetched_at_local"].strftime("%Y-%m-%d %H:%M:%S"),
                "samples_so_far": len(samples),
            }, indent=2))
        else:
            print(json.dumps({
                "event": "sample_failed",
                "type": "index",
                "name": INDEX_NAME,
                "fetched_at_local": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }, indent=2))

        time.sleep(POLL_INTERVAL_SECONDS)

    ohlc = build_ohlc(samples, INDEX_NAME, window_start, window_end)

    print("\nFinal 15-minute OHLC:")
    print(json.dumps(ohlc, indent=2))


if __name__ == "__main__":
    main()