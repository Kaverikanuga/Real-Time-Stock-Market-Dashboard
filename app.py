import streamlit as st
import datetime
import pandas as pd
import plotly.graph_objects as go
import numpy as np
from dotenv import load_dotenv
import os

# Import local utilities
from utils import get_stock_data, get_company_info, calculate_indicators, get_ai_analysis, format_market_cap

# Load environment variables if present (.env)
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Real-Time Stock Market Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── Load external CSS from static/style.css ───────────────────────────────
def load_css(css_path: str) -> None:
    """Read the CSS file and inject it into the Streamlit page."""
    try:
        with open(css_path, "r", encoding="utf-8") as f:
            css_content = f.read()
        st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)
    except FileNotFoundError:
        st.warning(f"CSS file not found at: {css_path}")

# Resolve path relative to this file's directory so it works from any cwd
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_css(os.path.join(_BASE_DIR, "static", "style.css"))




def draw_kpi_card(label, value, change=None, suffix=""):
    """
    Renders a custom HTML/CSS KPI card using a flat table layout
    to avoid Streamlit stripping nested <div> closing tags.
    """
    if change is not None:
        color = "#00c853" if change >= 0 else "#ff1744"
        arrow = "&#9650;" if change >= 0 else "&#9660;"  # HTML entity arrows
        change_badge = (
            f'<span style="color:{color}; font-size:13px; font-weight:600; '
            f'margin-left:8px; white-space:nowrap;">'
            f'{arrow} {change:+.2f}%</span>'
        )
    else:
        change_badge = ""

    html = (
        '<div style="background:rgba(30,31,38,0.8);border:1px solid rgba(255,255,255,0.07);'
        'border-radius:12px;padding:18px 20px;box-shadow:0 4px 20px rgba(0,0,0,0.2);'
        'margin-bottom:12px;">'
        f'<p style="color:#8e9297;margin:0 0 6px 0;font-size:12px;font-weight:600;'
        f'text-transform:uppercase;letter-spacing:1px;">{label}</p>'
        f'<p style="color:#ffffff;margin:0;font-size:24px;font-weight:700;line-height:1.2;">'
        f'{value}{suffix}{change_badge}</p>'
        '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)



# --- HEADER ---
st.markdown('<h1 class="gradient-title">Real-Time Stock Market Dashboard</h1>', unsafe_allow_html=True)
st.markdown('<p style="color: #8e9297; font-size: 1.05rem; margin-top: -10px; margin-bottom: 25px;">Live prices, technical indicators, interactive charts, and AI-powered financial intelligence.</p>', unsafe_allow_html=True)


# --- SIDEBAR CONFIGURATION ---
st.sidebar.markdown("## 📊 Dashboard Settings")

# Popular stocks dropdown + Custom input
popular_symbols = ["AAPL", "TSLA", "TCS", "INFY", "RELIANCE"]
selected_symbol_type = st.sidebar.radio("Stock Input Mode", ["Select Popular", "Custom Search"])

if selected_symbol_type == "Select Popular":
    symbol = st.sidebar.selectbox("Choose a Stock Symbol", popular_symbols)
else:
    symbol = st.sidebar.text_input("Enter Ticker Symbol (e.g. MSFT, GOOGL, TATAMOTORS.NS)", "MSFT").strip().upper()

# Date range selection
st.sidebar.markdown("### 📅 Date Filter")
today = datetime.date.today()
six_months_ago = today - datetime.timedelta(days=180)
start_date = st.sidebar.date_input("Start Date", six_months_ago, max_value=today)
end_date = st.sidebar.date_input("End Date", today, max_value=today)

# Validate dates
if start_date >= end_date:
    st.sidebar.error("Error: Start Date must be before End Date.")

# Toggles for indicators
st.sidebar.markdown("### 📈 Technical Indicators")
show_sma20 = st.sidebar.checkbox("Simple Moving Average (20 Days)", value=True)
show_sma50 = st.sidebar.checkbox("Simple Moving Average (50 Days)", value=True)

# Chart type selectbox
chart_style = st.sidebar.selectbox("Chart Type", ["Candlestick Chart", "Line Chart"])

# Groq API configuration
st.sidebar.markdown("### 🤖 Groq AI Analyst Settings")
groq_api_key = st.sidebar.text_input(
    "Groq API Key",
    type="password",
    help="Enter your Groq API Key"
)

# Refresh button to clear cache and reload data
refresh_button = st.sidebar.button("🔄 Refresh Data")
if refresh_button:
    st.cache_data.clear()
    # BUG FIX: use st.rerun() so the success message doesn't persist on every render
    st.sidebar.success("Cache cleared! Reloading...")
    st.rerun()


# --- DATA FETCHING & COMPUTATION ---
if symbol:
    with st.spinner(f"Loading data for {symbol}..."):
        # Fetch company details
        company_info = get_company_info(symbol)
        
        # Fetch historical price data
        df = get_stock_data(symbol, start_date, end_date)
        
        # Calculate moving averages
        df = calculate_indicators(df)
        
    if df.empty:
        st.warning(f"No price data found for '{symbol}'. Please check the symbol name or select an alternative date range.")
    else:
        # Calculate daily change
        curr_price = company_info.get("current_price")
        prev_close = company_info.get("previous_close")
        
        # If current_price/previous_close aren't in metadata info, use df
        # Use .item() to safely convert numpy scalars to Python float
        if curr_price is None and not df.empty:
            raw = df["Close"].iloc[-1]
            curr_price = float(raw.item() if hasattr(raw, "item") else raw)
        if prev_close is None and len(df) > 1:
            raw = df["Close"].iloc[-2]
            prev_close = float(raw.item() if hasattr(raw, "item") else raw)
        # Also coerce from dict/Series if yfinance metadata returns nested type
        if isinstance(curr_price, dict):
            curr_price = list(curr_price.values())[0]
        if isinstance(prev_close, dict):
            prev_close = list(prev_close.values())[0]
        try:
            curr_price = float(curr_price) if curr_price is not None else None
            prev_close = float(prev_close) if prev_close is not None else None
        except (TypeError, ValueError):
            curr_price = None
            prev_close = None
            
        daily_pct_change = None
        if curr_price is not None and prev_close is not None and prev_close != 0:
            daily_pct_change = ((curr_price - prev_close) / prev_close) * 100

        # --- KPI CARDS ROW ---
        kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)
        
        with kpi_col1:
            price_str = f"{curr_price:.2f}" if curr_price is not None else "N/A"
            draw_kpi_card(
                "Current Price", 
                price_str, 
                daily_pct_change, 
                suffix=f" {company_info.get('currency', 'USD')}"
            )
            
        with kpi_col2:
            prev_close_str = f"{prev_close:.2f}" if prev_close is not None else "N/A"
            draw_kpi_card("Previous Close", prev_close_str, suffix=f" {company_info.get('currency', 'USD')}")
            
        with kpi_col3:
            market_cap_str = format_market_cap(company_info.get("market_cap"))
            draw_kpi_card("Market Capitalization", market_cap_str)
            
        with kpi_col4:
            vol_val = company_info.get("volume")
            # BUG FIX: volume from yfinance may be float — cast to int before formatting
            try:
                vol_str = f"{int(vol_val):,}" if vol_val is not None else "N/A"
            except (TypeError, ValueError):
                vol_str = "N/A"
            draw_kpi_card("Trading Volume", vol_str)

        # --- MAIN TABS LAYOUT ---
        tab_charts, tab_profile, tab_ai, tab_raw = st.tabs([
            "📈 Price & Technical Charts", 
            "🏢 Company Profile", 
            "🤖 AI Financial Analyst (Groq)", 
            "📊 Raw Data & Export"
        ])
        
        # --- TAB 1: INTERACTIVE CHARTS ---
        with tab_charts:
            st.markdown(f'<div class="section-title">{company_info.get("name")} ({symbol}) Price Action</div>', unsafe_allow_html=True)
            
            # Setup Plotly Figure
            fig = go.Figure()
            
            # Candlestick or Line Chart representation
            if chart_style == "Candlestick Chart":
                fig.add_trace(go.Candlestick(
                    x=df.index,
                    open=df['Open'],
                    high=df['High'],
                    low=df['Low'],
                    close=df['Close'],
                    name='Price Candles'
                ))
            else:
                fig.add_trace(go.Scatter(
                    x=df.index,
                    y=df['Close'],
                    mode='lines',
                    line=dict(color='#00f2fe', width=2.5),
                    name='Closing Price'
                ))
                
            # Add Technical Indicators
            if show_sma20 and 'SMA_20' in df.columns:
                fig.add_trace(go.Scatter(
                    x=df.index,
                    y=df['SMA_20'],
                    line=dict(color='#ff9100', width=1.5, dash='dash'),
                    name='SMA 20 (Short-term)'
                ))
                
            if show_sma50 and 'SMA_50' in df.columns:
                fig.add_trace(go.Scatter(
                    x=df.index,
                    y=df['SMA_50'],
                    line=dict(color='#e040fb', width=1.5, dash='dash'),
                    name='SMA 50 (Medium-term)'
                ))
                
            # Formatting Chart
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#ffffff",
                height=500,
                margin=dict(t=20, b=20, l=10, r=10),
                xaxis=dict(
                    showgrid=True,
                    gridcolor="rgba(255,255,255,0.05)",
                    rangeslider=dict(visible=False)
                ),
                yaxis=dict(
                    showgrid=True,
                    gridcolor="rgba(255,255,255,0.05)",
                    title=f"Price ({company_info.get('currency', 'USD')})"
                ),
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1
                )
            )
            st.plotly_chart(fig, use_container_width=True)
            
            # Volume Chart
            st.markdown('<div class="section-title">Trading Volume</div>', unsafe_allow_html=True)
            
            vol_fig = go.Figure()
            # Dynamic colors based on green/red day
            bar_colors = np.where(df['Close'] >= df['Open'], '#00c853', '#ff1744')
            
            vol_fig.add_trace(go.Bar(
                x=df.index,
                y=df['Volume'],
                marker_color=bar_colors,
                name='Volume'
            ))
            
            vol_fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=220,
                margin=dict(t=10, b=20, l=10, r=10),
                xaxis=dict(showgrid=False),
                yaxis=dict(
                    showgrid=True,
                    gridcolor="rgba(255,255,255,0.05)",
                    title="Volume"
                ),
                showlegend=False
            )
            st.plotly_chart(vol_fig, use_container_width=True)
            
            # Period highlights
            st.markdown('<div class="section-title">Period Extremes & Indicators</div>', unsafe_allow_html=True)
            stat_col1, stat_col2, stat_col3, stat_col4 = st.columns(4)
            with stat_col1:
                st.metric("Period High", f"{df['High'].max():.2f}")
            with stat_col2:
                st.metric("Period Low", f"{df['Low'].min():.2f}")
            with stat_col3:
                # BUG FIX: use dropna().iloc[-1] to avoid returning NaN from the tail
                sma20_clean = df['SMA_20'].dropna()
                last_sma20 = float(sma20_clean.iloc[-1]) if not sma20_clean.empty else None
                st.metric("Current SMA 20", f"{last_sma20:.2f}" if last_sma20 is not None else "N/A")
            with stat_col4:
                sma50_clean = df['SMA_50'].dropna()
                last_sma50 = float(sma50_clean.iloc[-1]) if not sma50_clean.empty else None
                st.metric("Current SMA 50", f"{last_sma50:.2f}" if last_sma50 is not None else "N/A")
                
        # --- TAB 2: COMPANY PROFILE ---
        with tab_profile:
            st.markdown('<div class="section-title">Company Metadata</div>', unsafe_allow_html=True)
            meta_col1, meta_col2, meta_col3 = st.columns(3)
            with meta_col1:
                st.markdown(f"**Name:** {company_info.get('name')}")
                st.markdown(f"**Sector:** {company_info.get('sector')}")
            with meta_col2:
                st.markdown(f"**Industry:** {company_info.get('industry')}")
                # Render website as clickable URL
                web = company_info.get('website')
                if web and web != "N/A":
                    st.markdown(f"**Website:** [{web}]({web})")
                else:
                    st.markdown(f"**Website:** {web}")
            with meta_col3:
                st.markdown(f"**Default Currency:** {company_info.get('currency', 'USD')}")
                
            st.markdown('<div class="section-title">Business Summary</div>', unsafe_allow_html=True)
            st.write(company_info.get('description'))
            
        # --- TAB 3: AI FINANCIAL ANALYST ---
        with tab_ai:
            st.markdown('<div class="section-title">AI Stock Market Insights (Powered by Groq)</div>', unsafe_allow_html=True)
            
            if not groq_api_key:
                st.info("💡 To unlock AI stock reports and interactive questions, enter your **Groq API Key** in the sidebar. Get a free key at [console.groq.com](https://console.groq.com).")
            else:
                # Sub-layout: 2 columns. Left: Automated report. Right: Custom Question Chat.
                ai_col1, ai_col2 = st.columns([1, 1])
                
                with ai_col1:
                    st.markdown("### 📋 Generate Analytical Report")
                    st.write("Click below to get a complete technical and fundamental stock report generated by Llama 3 on Groq.")
                    generate_report = st.button("📊 Run AI Analysis Report")
                    
                    if generate_report:
                        with st.spinner("Generating AI Analysis Report..."):
                            report = get_ai_analysis(symbol, df, company_info, groq_api_key)
                            st.markdown("---")
                            st.markdown(report)
                            
                with ai_col2:
                    st.markdown("### 💬 Ask Questions About This Stock")
                    st.write("Ask specific questions about indicators, company performance, or market conditions.")
                    
                    # Quick questions presets
                    quick_questions = [
                        "Is this stock showing bullish or bearish crossover indicators?",
                        "What is the company's business model and industry position?",
                        "How has the recent volume trend affected the stock's stability?"
                    ]
                    selected_quick = st.selectbox("Quick Query Presets:", ["-- Select a preset question --"] + quick_questions)
                    
                    user_prompt = st.text_input("Or enter your custom question:")
                    
                    # Determine prompt to run
                    prompt_to_run = None
                    if user_prompt:
                        prompt_to_run = user_prompt
                    elif selected_quick != "-- Select a preset question --":
                        prompt_to_run = selected_quick
                        
                    submit_question = st.button("💬 Ask Analyst")
                    
                    if submit_question and prompt_to_run:
                        with st.spinner("AI Analyst is thinking..."):
                            answer = get_ai_analysis(symbol, df, company_info, groq_api_key, custom_prompt=prompt_to_run)
                            st.markdown("---")
                            st.markdown(f"**Q:** {prompt_to_run}")
                            st.markdown(answer)
                            
        # --- TAB 4: RAW DATA & EXPORT ---
        with tab_raw:
            st.markdown('<div class="section-title">Historical Stock Price Records</div>', unsafe_allow_html=True)
            
            # Format DataFrame for viewing
            view_df = df.copy()
            # BUG FIX: strip timezone before strftime — tz-aware index raises TypeError
            if hasattr(view_df.index, 'tz') and view_df.index.tz is not None:
                view_df.index = view_df.index.tz_localize(None)
            view_df.index = view_df.index.strftime('%Y-%m-%d')
            
            st.dataframe(view_df.sort_index(ascending=False), use_container_width=True)
            
            # Export CSV button
            csv_data = df.to_csv()
            st.download_button(
                label="📥 Download Data as CSV",
                data=csv_data,
                file_name=f"{symbol}_historical_stock_data.csv",
                mime="text/csv"
            )
else:
    st.info("Please enter a stock symbol in the sidebar to load the dashboard.")
