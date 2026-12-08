# AI Data Analyst

**Upload a spreadsheet, get an instant dashboard, and ask questions in plain English, like "Which region has the highest return rate?"**

Many business owners have the data but not the time or the SQL skills to use it. This tool turns any CSV or Excel file into charts and clear answers in seconds.

![dashboard](screenshot.png)
![question](screenshot_question.png)

## What it does
- **Instant dashboard:** detects numbers, dates and categories automatically, then shows KPI tiles, a monthly trend and a breakdown by any column.
- **Ask in plain English:** "Top 5 products by revenue in Europe", "Monthly sales for the Mobile App", "Average discount by category".
- **Safe by design:** the AI never writes or runs code. It returns a small **query plan** (filters, then group, aggregate and sort), which is checked against your real columns and run with pandas. Every answer shows exactly how it was calculated.
- **Short written insight** with real numbers from the result.
- **Demo mode** (no API key): the dashboard and 4 sample questions work for free.

## How it works
```
question + column summary ──► Claude (JSON query plan, columns restricted to the real ones)
       ──► validated & executed with pandas ──► chart + table ──► Claude writes a 2-3 sentence insight
```

## Run locally
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...      # optional - demo mode without it
streamlit run app.py
python make_sample.py                    # regenerate the sample dataset
```

## Adapting it for a business
Connect it to Google Sheets, a database (Postgres, MySQL) or Shopify or Stripe exports instead of file upload. Add scheduled email reports, or embed it in an internal tool.

## Tech
Python · Claude API (structured outputs) · pandas · Altair · Streamlit

*Sample data: a fictional online store.*
