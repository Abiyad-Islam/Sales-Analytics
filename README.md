# Revenue Lens

Automatic insights from raw sales data: KPIs, forecast, RFM segments, cohorts and anomalies, in a Streamlit dashboard.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app opens with a sample dataset (`data/sample_sales.csv`, a made-up coffee-gear shop). Upload your own CSV, Excel or JSON export in the sidebar, or paste rows, to analyze your own sales. Columns are detected automatically and can be remapped under **Column mapping**.

## Project layout

```
app.py              Streamlit entry point
revenue_lens/       analysis package (loading, column detection, analysis, insights, charts, theme)
data/               sample dataset
assets/             logo / page icon
```
