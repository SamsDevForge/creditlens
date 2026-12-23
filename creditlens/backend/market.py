"""Private, on-demand Twelve Data snapshots. Never forward provider error bodies."""
import math
import os
import secrets
import httpx
from fastapi import APIRouter, HTTPException, Query, Request

market = APIRouter()


def check_access(request: Request):
    expected = os.getenv("CREDITLENS_DEMO_CODE")
    if not expected:
        if os.getenv("VERCEL") or request.url.hostname not in ("localhost", "127.0.0.1", "testserver"):
            raise HTTPException(503, "Private demo access has not been configured.")
        return
    supplied = request.headers.get("x-demo-code", "")
    if not secrets.compare_digest(expected.encode(), supplied.encode()):
        raise HTTPException(403, "Enter your private demo code to continue.")


@market.post("/api/market")
async def snapshot(request: Request, symbol: str = Query(pattern=r"^[A-Z][A-Z0-9.-]{0,14}$")):
    check_access(request)
    key = os.getenv("TWELVE_DATA_API_KEY")
    if not key:
        raise HTTPException(503, "Twelve Data is not configured.")
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.get("https://api.twelvedata.com/time_series",
                                        headers={"Authorization": "apikey " + key},
                                        params={"symbol": symbol, "interval": "1min", "outputsize": 60,
                                                "timezone": "UTC", "order": "asc", "type": "Common Stock"})
            payload = response.json()
        code = int(payload.get("code", response.status_code))
        if code == 429:
            raise HTTPException(429, "Quote quota reached. Wait before refreshing.")
        if code in (400, 403, 404):
            raise HTTPException(422, "Ticker unavailable or outside your plan. Try AAPL or MSFT.")
        if code == 401:
            raise HTTPException(503, "Twelve Data rejected the configured key.")
        response.raise_for_status()
        meta = payload["meta"]
        points = [{"time": p["datetime"], "price": float(p["close"])} for p in payload["values"]]
        if not points or any(not math.isfinite(p["price"]) or p["price"] <= 0 for p in points):
            raise ValueError
        return {"symbol": meta["symbol"], "exchange": meta["exchange"], "currency": meta["currency"],
                "points": sorted(points, key=lambda p: p["time"])}
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        raise HTTPException(502, "No usable data returned by Twelve Data. Try again later.") from None
