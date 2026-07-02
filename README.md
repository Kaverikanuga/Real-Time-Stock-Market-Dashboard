# Real-Time Stock Market Dashboard

A premium, interactive stock market intelligence web application built with **Python**, **Streamlit**, **Pandas**, **Plotly**, and **Groq Cloud API**. This application displays live stock prices, custom KPI metrics, technical indicators (SMA 20 & SMA 50), historical charts, and incorporates a virtual AI Financial Analyst driven by Llama 3 to generate reports and answer questions in real time.

---

## 🚀 Key Features

*   **Premium Glassmorphic Dark UI**: Custom-designed, modern dashboard with responsive elements, color-coded tickers, and visual accents.
*   **Real-time Stock Selection & Queries**: Search popular stocks (`AAPL`, `TSLA`, `TCS`, `INFY`, `RELIANCE`) or input any custom symbol globally (e.g. `MSFT`, `GOOGL`, `TATAMOTORS.NS`).
*   **Interactive Charting Tabs**:
    *   **Candlestick / Line Chart toggles** for viewing prices.
    *   **SMA 20 & SMA 50** overlays.
    *   **Volume Chart** with dynamic red/green indicators matching daily pricing trends.
    *   **Period High & Low highlights**.
*   **Company Overview Profile**: View sector, industry classification, clickable website, and corporate description.
*   **AI Financial Analyst (Groq Integration)**:
    *   **Automated Stock Report**: Instantly generate structured reports (Executive Summary, Technical Analysis, Fundamentals, Headwinds/Tailwinds) on Groq using Llama 3.
    *   **Analyst Q&A Chat**: Ask custom or pre-set questions regarding crossover indicators, stability, or outlooks.
*   **Data Exporting**: Download the selected historical data directly as a formatted `.csv` file.

---

## 📁 Project Folder Structure

```text
RealTimeStockDashboard/
│
├── app.py                  # Main Streamlit dashboard layout and frontend UI
├── utils.py                # Stock data fetching, computation of indicators, and Groq API calls
├── requirements.txt        # Specified library dependencies
├── .env                    # (Optional) Local environment file containing GROQ_API_KEY
├── data/                   # Directory for locally saved stock files
└── assets/                 # Directory for static images, logos, or additional stylesheets
```

---

## 🛠️ Installation & Setup

### Prerequisites
Make sure you have **Anaconda** or **Python 3.9+** installed on your system.

### 1. Clone or Extract the Project
Open a terminal in the folder containing these files:
```bash
cd "d:\New folder\project kaverio\REAL TIME STOCK MARKET"
```

### 2. Install Required Libraries
If using standard Python:
```bash
pip install -r requirements.txt
```

If using Anaconda:
```bash
python -m pip install -r requirements.txt
```

### 3. Add Your Groq API Key (Optional)
To use the AI-powered financial features, get a free API key from [Groq Cloud Console](https://console.groq.com).
*   **Option A**: Enter it directly into the dashboard sidebar at runtime.
*   **Option B**: Create a `.env` file in the root folder of the project with the following line:
    ```text
    GROQ_API_KEY=gsk_your_actual_key_here
    ```

---

## 🖥️ How to Run the App

Launch the application using Streamlit:

```bash
# If using Anaconda/System Python on PATH
streamlit run app.py

# Or run using Anaconda's python explicitly:
C:\Users\Kaver\anaconda3\python.exe -m streamlit run app.py
```

The app will compile and automatically launch in your default web browser (usually at `http://localhost:8501`).

---

## 📈 Technical Indicators & Calculations

*   **SMA 20**: Simple Moving Average calculated over a rolling window of 20 days. Best for short-term support and crossover analysis.
*   **SMA 50**: Simple Moving Average calculated over a rolling window of 50 days. Indicates mid-term trend directions.
*   **Bullish/Bearish Signal**: A bullish signal occurs when the 20-day SMA crosses above the 50-day SMA, indicating upward momentum. A bearish signal occurs when the 20-day SMA falls below the 50-day SMA.
