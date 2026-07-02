import pandas as pd
import yfinance as yf
import streamlit as st
from groq import Groq
import datetime


def format_market_cap(value) -> str:
    """
    Converts a raw market cap integer into a human-readable string.
    e.g. 2_800_000_000_000 -> '$2.80 T'
    """
    if value is None:
        return "N/A"
    try:
        value = float(value)
        if value >= 1_000_000_000_000:
            return f"${value / 1_000_000_000_000:.2f} T"
        elif value >= 1_000_000_000:
            return f"${value / 1_000_000_000:.2f} B"
        elif value >= 1_000_000:
            return f"${value / 1_000_000:.2f} M"
        else:
            return f"${value:,.0f}"
    except (TypeError, ValueError):
        return "N/A"


def _safe_scalar(val):
    """Helper: convert numpy scalar / 1-element Series to plain Python float."""
    if val is None:
        return None
    if hasattr(val, "item"):          # numpy scalar
        return float(val.item())
    if hasattr(val, "iloc"):          # pandas Series
        return float(val.iloc[0])
    return float(val)


@st.cache_data(ttl=600)  # Cache stock data for 10 minutes to avoid API limits
def get_stock_data(symbol: str, start_date: datetime.date, end_date: datetime.date) -> pd.DataFrame:
    """
    Fetches historical stock price data from Yahoo Finance.
    """
    try:
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')

        # auto_adjust=True gives clean OHLCV without adj-close duplication
        df = yf.download(symbol, start=start_str, end=end_str, auto_adjust=True, progress=False)

        # Flatten MultiIndex columns (yfinance v2 returns (field, ticker) MultiIndex)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # Remove timezone from DatetimeIndex so strftime works everywhere
        if hasattr(df.index, "tz") and df.index.tz is not None:
            df.index = df.index.tz_localize(None)

        return df
    except Exception as e:
        st.error(f"Error fetching historical data for {symbol}: {str(e)}")
        return pd.DataFrame()


@st.cache_data(ttl=3600)  # Cache company info for 1 hour
def get_company_info(symbol: str) -> dict:
    """
    Fetches company profile information from Yahoo Finance.
    """
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info

        # Build a safe dictionary with fallbacks
        profile = {
            "name": info.get("longName", symbol),
            "sector": info.get("sector", "N/A"),
            "industry": info.get("industry", "N/A"),
            "website": info.get("website", "N/A"),
            "description": info.get("longBusinessSummary", "No description available."),
            "market_cap": info.get("marketCap", None),
            # BUG FIX: previousClose is the actual prior session close, not open
            "previous_close": info.get("previousClose", None),
            "current_price": info.get("currentPrice", info.get("regularMarketPrice", None)),
            "volume": info.get("volume", info.get("regularMarketVolume", None)),
            "currency": info.get("currency", "USD")
        }

        # Fallback if current_price is None
        if profile["current_price"] is None:
            hist = ticker.history(period="2d")  # need 2d so we can get prev close too
            if not hist.empty:
                profile["current_price"] = _safe_scalar(hist["Close"].iloc[-1])
                # BUG FIX: previous_close = actual previous session's close (not open)
                if len(hist) >= 2:
                    profile["previous_close"] = _safe_scalar(hist["Close"].iloc[-2])
                profile["volume"] = _safe_scalar(hist["Volume"].iloc[-1])

        # Normalise all numeric fields to plain Python float so callers don't get numpy types
        for key in ("current_price", "previous_close", "market_cap", "volume"):
            val = profile.get(key)
            if val is not None:
                try:
                    profile[key] = _safe_scalar(val)
                except (TypeError, ValueError):
                    profile[key] = None

        return profile
    except Exception as e:
        return {
            "name": symbol.upper(),
            "sector": "N/A",
            "industry": "N/A",
            "website": "N/A",
            "description": (
                f"Failed to retrieve metadata for symbol '{symbol}'. "
                "The symbol might be incorrect, or Yahoo Finance is throttled."
            ),
            "market_cap": None,
            "previous_close": None,
            "current_price": None,
            "volume": None,
            "currency": "N/A"
        }


def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates moving averages (20-day and 50-day SMAs).
    """
    if df.empty or 'Close' not in df.columns:
        return df

    close = df['Close']
    # If Close is still a DataFrame (MultiIndex survived), take first column
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]

    df['SMA_20'] = close.rolling(window=20).mean()
    df['SMA_50'] = close.rolling(window=50).mean()

    return df


def get_ai_analysis(
    symbol: str,
    df: pd.DataFrame,
    company_info: dict,
    api_key: str,
    custom_prompt: str = None
) -> str:
    """
    Calls Groq Cloud API (Llama 3) to generate AI-powered analysis of the stock.
    """
    if not api_key:
        return "WARNING: Groq API key is missing. Please provide your Groq API Key in the sidebar."

    try:
        tech_status = "Neutral"

        if not df.empty:
            highest = float(df['High'].max())
            lowest = float(df['Low'].min())

            # BUG FIX: operator precedence — wrap or-chain in parens before ternary
            current_price = company_info.get('current_price') or _safe_scalar(df['Close'].iloc[-1])
            prev_close = (
                company_info.get('previous_close')
                or (_safe_scalar(df['Close'].iloc[-2]) if len(df) > 1 else current_price)
            )

            current_price = float(current_price) if current_price is not None else 0.0
            prev_close = float(prev_close) if prev_close is not None else 0.0

            price_change = ((current_price - prev_close) / prev_close * 100) if prev_close else 0.0

            # Technical evaluation using SMA crossover
            if 'SMA_20' in df.columns and 'SMA_50' in df.columns:
                last_sma20 = _safe_scalar(df['SMA_20'].dropna().iloc[-1]) if not df['SMA_20'].dropna().empty else None
                last_sma50 = _safe_scalar(df['SMA_50'].dropna().iloc[-1]) if not df['SMA_50'].dropna().empty else None
                if last_sma20 is not None and last_sma50 is not None:
                    if last_sma20 > last_sma50:
                        tech_status = "Bullish (SMA 20 > SMA 50 crossover)"
                    else:
                        tech_status = "Bearish (SMA 20 < SMA 50 crossover)"

            data_summary = (
                f"- Current Price: {current_price:.2f} ({company_info.get('currency', 'USD')})\n"
                f"- Daily Change: {price_change:+.2f}%\n"
                f"- Period High: {highest:.2f}\n"
                f"- Period Low: {lowest:.2f}\n"
                f"- Technical Trend: {tech_status}\n"
                f"- Volume: {company_info.get('volume', 'N/A')}\n"
                f"- Market Cap: {company_info.get('market_cap', 'N/A')}\n"
            )
        else:
            data_summary = "No recent price data available."
            current_price = 0.0

        system_prompt = (
            "You are a professional, objective senior financial analyst and investment strategist. "
            "Analyse the company fundamentals and recent stock indicators provided. "
            "Keep a balanced, factual, informative tone. Do not give direct buy/sell advice but offer "
            "clear, evidence-based technical and fundamental insights. Format using Markdown."
        )

        description_text = company_info.get('description') or ""

        if custom_prompt:
            prompt = (
                f"Company: {company_info.get('name')} ({symbol.upper()})\n"
                f"Sector: {company_info.get('sector')} | Industry: {company_info.get('industry')}\n"
                f"Business Summary: {description_text[:500]}...\n\n"
                f"Recent Stock Metrics:\n{data_summary}\n"
                f"User Question: {custom_prompt}\n\n"
                "Please answer the question with financial rigor, referencing the metrics where relevant."
            )
        else:
            prompt = (
                f"Please generate a comprehensive stock performance report for:\n"
                f"Company: {company_info.get('name')} ({symbol.upper()})\n"
                f"Sector: {company_info.get('sector')} | Industry: {company_info.get('industry')}\n"
                f"Business Description: {description_text[:800]}...\n\n"
                f"Recent Stock Metrics:\n{data_summary}\n"
                "Structure the report into:\n"
                "1. **Executive Summary** – overview of current performance.\n"
                "2. **Technical Analysis** – interpret SMA trends and volume.\n"
                "3. **Fundamental Analysis** – sector/industry context.\n"
                "4. **Key Risks & Opportunities** – bullet points.\n"
                "5. **Outlook** – one-sentence technical outlook.\n"
            )

        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            max_tokens=1500
        )

        return response.choices[0].message.content

    except Exception as e:
        return f"Error communicating with Groq API: {str(e)}"
