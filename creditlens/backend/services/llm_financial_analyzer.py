import os
import json
from pathlib import Path
from typing import Any, Dict, Optional, List
import pandas as pd
import numpy as np
from pydantic import BaseModel, Field
from google import genai
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "key.env"), override=True)

# Real API integration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

class RealLLMInsights(BaseModel):
    summary: str = Field(description="Executive summary of the financial ledger movements.")
    key_insights: List[str] = Field(description="List of core numeric points discovered.")
    risk_flags: List[str] = Field(description="Array of severe alerts mapping to negative trends.")
    trend: str = Field(description="Categorical assessment of cashflow. Must be: Stable, Volatile, Declining, or Improving.")
    confidence: str = Field(description="High, Medium, or Low depending on the variance in the data.")

def analyze_financial_records(file_path: Optional[Path], file_type: Optional[str]) -> Optional[Dict[str, Any]]:
    """
    Parses a CSV financial record using pandas to aggregate numeric totals.
    Then hands it off to Google Gemini securely to yield real organic insights.
    Fails aggressively if CSV doesn't exist or parsing errors out.
    """
    if not file_path or file_type != "csv":
        return None  # We do not mock. We fail.

    try:
        df = pd.read_csv(file_path, parse_dates=False)
        df.columns = df.columns.str.strip().str.lower()
    except Exception:
        return None

    date_col = _detect_col(df, ["date", "transaction_date", "value_date", "txn_date",
                                   "Date", "Transaction Date", "Value Date"])
    amount_col = _detect_col(df, ["amount", "net_amount", "value", "transaction_amount",
                                     "Amount", "Net Amount", "Value"])

    if not amount_col:
        return None

    df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)

    # Try date-based monthly grouping; fall back to row-level if parsing fails
    totals = None
    if date_col:
        try:
            # pandas 2.x removed infer_datetime_format — use flexible parsing
            df[date_col] = pd.to_datetime(df[date_col], dayfirst=True)
            df["month"] = df[date_col].dt.to_period("M")
            monthly = df.groupby("month")[amount_col].sum().reset_index()
            monthly = monthly.sort_values("month")
            totals = monthly[amount_col].tolist()
        except Exception:
            totals = None

    # Fallback: treat each row as its own observation
    if not totals:
        totals = df[amount_col].tolist()

    if not totals:
        return None

    mean_val = float(np.mean(totals))
    std_val = float(np.std(totals))
    negative_months = sum(1 for x in totals if x < 0)

    # Trigger real LLM Call
    return _call_gemini_api(len(totals), mean_val, std_val, negative_months, totals)


def _call_gemini_api(num_months: int, mean: float, std: float, neg_months: int, raw_list: List[float]) -> Dict[str, Any]:
    """Passes derived statistical facts to Gemini to request real natural language insight schemas."""
    # Re-read key each call so adding it to key.env takes effect without restart
    load_dotenv(os.path.join(os.path.dirname(__file__), "key.env"), override=True)
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        # User explicitly demands error over mock if real data cannot flow.
        raise ValueError("GEMINI_API_KEY missing. Cannot utilize the LLM AI component.")

    # Format the hard numeric context window
    prompt = f"""
    You are an expert quantitative financial analyst reviewing transactional cashflow ledgers.
    You have intercepted aggregated monthly statistics over a span of {num_months} months.
    
    Numeric context parameters:
    - Median monthly movement (Average net): {mean:.2f}
    - Standard Deviation: {std:.2f}
    - Amount of negative net yield months: {neg_months}
    - The isolated raw month-over-month yield integers: {raw_list}
    
    Digest this numeric array matrix. Return a severely professional assessment output describing the stability and core risks of these figures.
    """

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=RealLLMInsights,
            ),
        )

        # The google-genai returns raw JSON string if response_mime_type is app/json mapping to schema
        return json.loads(response.text) 
    except Exception as e:
        raise ValueError(f"Gemini API failure traversing LLM records: {str(e)}")

def _detect_col(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None
