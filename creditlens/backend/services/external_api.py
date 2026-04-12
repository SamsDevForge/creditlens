"""
External API Service — fetch_company_data()
Uses Polygon.io to fetch real company financials, details, and news.

Configuration (key.env):
  EXTERNAL_API_KEY  — your Polygon.io API key
  EXTERNAL_API_URL  — base URL (default: https://api.polygon.io)
"""
import os
from typing import Any, Dict, Optional
import httpx
import asyncio
import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), "key.env"))

# ── Config (ready for real API) ───────────────────────────────
EXTERNAL_API_URL = os.getenv("EXTERNAL_API_URL", "https://api.example.com/v1/company")
EXTERNAL_API_KEY = os.getenv("EXTERNAL_API_KEY", "")


async def fetch_company_data(
    company_name: str,
) -> Dict[str, Any]:
    """
    Fetch real company intelligence from Polygon.io.

    Raises ValueError if the API key is missing, the company cannot be found,
    or Polygon returns no financials. NEVER falls back to mock data.

    Returns:
        Dict with keys: company_name, industry, revenue, expenses, assets,
        liabilities, employees, recent_news_sentiment, legal_flags,
        monthly_transactions, years_in_operation
    """
    if not EXTERNAL_API_KEY:
        raise ValueError("EXTERNAL_API_KEY is missing. Please set it in key.env to use Polygon.io.")

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            # 1. Search Ticker
            search_url = f"{EXTERNAL_API_URL}/v3/reference/tickers?search={company_name}&active=true&apiKey={EXTERNAL_API_KEY}"
            resp = await client.get(search_url)
            resp.raise_for_status()
            data = resp.json()
            results = data.get('results', [])
            
            if not results:
                raise ValueError(f"Could not find ticker for company: {company_name}")
                
            ticker = results[0]['ticker']
            
            # 2. Get API Data (Financials, Details, and News)
            fin_url = f"{EXTERNAL_API_URL}/vX/reference/financials?ticker={ticker}&limit=1&apiKey={EXTERNAL_API_KEY}"
            details_url = f"{EXTERNAL_API_URL}/v3/reference/tickers/{ticker}?apiKey={EXTERNAL_API_KEY}"
            news_url = f"{EXTERNAL_API_URL}/v2/reference/news?ticker={ticker}&limit=5&apiKey={EXTERNAL_API_KEY}"
            
            fin_resp, det_resp, news_resp = await asyncio.gather(
                client.get(fin_url),
                client.get(details_url),
                client.get(news_url)
            )
            
            if fin_resp.status_code != 200:
                raise ValueError(f"Failed to fetch financials for {ticker}")
                
            return _map_polygon_response(ticker, company_name, fin_resp.json(), det_resp.json(), news_resp.json())
    except Exception as e:
        raise ValueError(f"Polygon API Error: {str(e)}")





def _map_polygon_response(ticker: str, name: str, fin_data: Dict, det_data: Dict, news_data: Dict) -> Dict[str, Any]:
    """Map Polygon's real API response to our unified schema."""
    det_results = det_data.get('results', {})
    fin_results = fin_data.get('results', [])
    news_results = news_data.get('results', [])
    
    if not fin_results:
        raise ValueError(f"No financials filed on Polygon for ticker {ticker}")
        
    financials = fin_results[0].get('financials', {})
    inc = financials.get('income_statement', {})
    bal = financials.get('balance_sheet', {})
    
    revenue = inc.get('revenues', {}).get('value', 0)
    expenses = inc.get('operating_expenses', {}).get('value', 0)
    assets = bal.get('assets', {}).get('value', 0)
    liabilities = bal.get('liabilities', {}).get('value', 0)
    employees = det_results.get('total_employees', 0)
    
    base_revenue = float(revenue)
    if base_revenue == 0:
        raise ValueError(f"Reported revenue is zero for ticker {ticker}")
        
    # Analyze real news titles for simple risk flags
    legal_flags = []
    news_titles = [item.get("title", "").lower() for item in news_results]
    for title in news_titles:
        if "lawsuit" in title or "sues" in title or "sued" in title:
            legal_flags.append(f"Recent litigation spotted in news: '{title.title()}'")
        if "sec" in title or "investigation" in title or "probe" in title:
            legal_flags.append(f"Regulatory activity spotted: '{title.title()}'")
    
    if not legal_flags:
        legal_flags = []
    
    list_date = det_results.get('list_date')
    years_in_op = 0
    if list_date:
        try:
            year = int(list_date.split('-')[0])
            years_in_op = datetime.date.today().year - year
        except Exception:
            years_in_op = 0
            
    industry_op = det_results.get('sic_description', 'Other')
    return {
        "company_name": det_results.get('name', name),
        "industry": industry_op,
        "revenue": base_revenue,
        "expenses": float(expenses),
        "assets": float(assets),
        "liabilities": float(liabilities),
        "employees": employees or 0,
        "recent_news_sentiment": "mixed" if legal_flags else "neutral",
        "legal_flags": list(set(legal_flags)),  # Unique values only
        "monthly_transactions": [], # Strictly empty since polygon endpoint lacks granular granular monthly streams
        "years_in_operation": years_in_op,
    }
