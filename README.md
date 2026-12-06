# 📊 Sales Analytics: Revenue Lens Dashboard

[![Live App](https://img.shields.io/badge/Live%20App-Open%20in%20Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://sales-analytics-geir5klxkmaf5nsqzvrrfc.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-Analysis-150458?logo=pandas&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Charts-3F4F75?logo=plotly&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

An interactive Streamlit dashboard that turns a raw sales export into KPIs, a revenue forecast, customer segments, cohorts, anomalies and plain-English insights, with no setup or column mapping needed.

![Monthly revenue and forecast](images/revenue_forecast.png)

> ### 🎯 The bottom line
> Upload any CSV, Excel or JSON sales file and the app detects the columns, cleans the data and writes a **ranked list of plain-English insights** (16 on the sample data). On the sample data it finds that **101 once-regular customers** (worth **$524K** in past revenue) have gone quiet for about 69 days, and that the **At risk** and **Can't lose them** segments together hold **34% of revenue**, making a win-back campaign the top priority.
>
> 👉 **[Try the live app](https://sales-analytics-geir5klxkmaf5nsqzvrrfc.streamlit.app/)**: explore the sample data or upload your own sales file.

---

## 📌 Business problem

Small and mid-sized businesses export sales data from Shopify, POS systems, ERPs or spreadsheets, but rarely have an analyst to read it. A manager opening that file needs fast answers to four questions:

1. **How are we doing?** Revenue, orders, margin and customers, compared with last period and last year.
2. **What is driving it?** Which products, categories, regions, channels and reps are growing or slipping.
3. **Who are our customers?** Who is loyal, who is at risk and who has gone quiet.
4. **What should we do next?** Specific, ranked actions instead of a wall of charts.

## 🧰 What's inside

| Stage | What was done |
|---|---|
| **Data loading** | Reads CSV, TSV, Excel (`.xlsx`/`.xlsm`), JSON or pasted rows. Detects delimiters, header rows, currency symbols, thousands separators and day-first vs month-first dates |
| **Column detection** | Scores every column against 14 roles (date, revenue, quantity, unit price, cost, profit, discount, order, customer, product, category, region, channel, rep). Every mapping can be overridden in the sidebar |
| **Cleaning** | Rebuilds revenue from quantity × price when needed, applies discounts, works out whether cost is per unit or per line, and reports skipped and negative rows |
| **KPIs & comparisons** | Revenue, orders, AOV, units, profit, margin and customers, with period-over-period and year-over-year change |
| **Forecasting** | Linear trend with monthly seasonality and an 80% range for the next 3 months |
| **Customer analytics** | RFM segmentation into 10 segments, monthly retention cohorts, new vs returning customers, top customers |
| **Mix & concentration** | Pareto (80/20) analysis, growth and decline by every dimension, margin by category, discount impact |
| **Anomaly detection** | Flags unusual sales days against a weekday baseline and names the product behind each spike |
| **Insight engine** | Turns the analysis into ranked, written insights with a suggested action, downloadable as a text briefing |
| **Deployment** | Streamlit app with five tabs (Overview, Products & mix, Customers, Timing, Data), filters, and light/dark themes |

## 🗂 Data

| Dataset | Source | Used for |
|---|---|---|
| Kettle & Crema sample: 10,490 order lines × 13 columns, Dec 2024 – Nov 2026 | Synthetic data for a made-up coffee-gear shop (`data/sample_sales.csv`) | Demo dataset loaded when no file is uploaded |
| Your own sales export | Upload in the sidebar | Any file with a date column and either revenue or quantity × price |

See [`data/README.md`](data/README.md) for the column list and file requirements.

## 🔍 Key insights (sample data)

![Revenue and margin by category](images/category_margin.png)

- **Revenue is growing year on year.** Sep–Nov 2026 brought in **$215.4K**, up **18.1%** on the same months of 2025 (sales were 12.3% lower than Jun–Aug 2026, which is seasonal).
- **Grinders carry the business but earn the lowest margin.** They are **42%** of revenue at a **48%** margin, compared with **64%** for Accessories.
- **Sales are diversified.** **7 of 12** products make 80% of revenue. The top 20% of products bring in **47%**, well below the usual 80/20 pattern.
- **Burr Grinder Pro is slipping.** Revenue fell **21%** (from $84.4K to $67.0K) against the previous three months, pulling the Grinders category down 14%.
- **New-customer acquisition is down 24%**, with 29 first-time buyers in Sep–Nov 2026 compared with 38 in Jun–Aug 2026.

![Product Pareto](images/product_pareto.png)

## 👥 Customer segments

![RFM segments](images/rfm_segments.png)

| Segment | Customers | Share of revenue | Suggested action |
|---|---|---|---|
| **Loyal** | 59 | 23.2% | Upsell higher-value products and invite reviews and referrals |
| **At risk** | 63 | 19.0% | Send a personal win-back offer now and ask what changed |
| **Can't lose them** | 38 | 14.7% | Call or email personally. These were top buyers who stopped |
| **Champions** | 39 | 14.5% | Reward with early access and VIP perks. Avoid unnecessary discounts |
| **Hibernating** | 62 | 7.5% | Low priority. Include in seasonal emails only and don't spend on paid win-back |

**96%** of customers have bought more than once, and on average **49%** of new customers come back the following month.

## 📅 Seasonality & forecast

![Seasonality](images/seasonality.png)

- **May is the peak month**, at **27%** above a typical month. **January is the quietest**, at **28%** below.
- **Weekends sell the most.** Saturdays average **$2,414** a day, 1.3× Mondays ($1,855).

| Forecast month | Point forecast | 80% range |
|---|---|---|
| Dec 2026 | **$95.2K** | $88.2K – $102.3K |
| Jan 2027 | $62.7K | $55.5K – $69.9K |
| Feb 2027 | $65.2K | $57.8K – $72.5K |

## ✅ Recommendations (sample data)

| Finding | Action |
|---|---|
| 101 regular customers gone quiet | Run a win-back campaign this week, starting with the *Can't lose them* group |
| Burr Grinder Pro down 21% | Check stock, competitor pricing and recent reviews |
| New customers down 24% | Review top-of-funnel spend and referral sources |
| Accessories have the best margin | Steer promotions toward Accessories and use Grinders to drive traffic, not as a discount target |
| May peak, January low | Lock in stock and staffing 6–8 weeks before May and plan a demand-builder for January |

## 🖥 Interactive app

**[▶ Open the live app](https://sales-analytics-geir5klxkmaf5nsqzvrrfc.streamlit.app/)**

**Overview:** KPIs, revenue trend with forecast, and ranked insights

![App overview](images/app_overview.png)

**Customers:** RFM map and segments with what to do for each

![App customer segments](images/app_customers.png)

The Streamlit app (`app.py`) lets a manager:
- **Upload or paste** sales data and confirm or fix the automatic column mapping.
- **Filter** by period (all time, last 12/6/3 months, year to date), category, region and channel.
- **Overview:** KPI cards with period and year-over-year change, revenue trend with forecast, and ranked insights.
- **Products & mix:** Pareto chart, growth and decline tables, margin and discount analysis.
- **Customers:** RFM segments, top customers, new vs returning, and retention cohort heatmap.
- **Timing:** daily sales with anomalies, weekday, month-of-year and hour-of-day patterns.
- **Data:** the cleaned records and loading notes.
- **Download** a plain-text briefing of every insight.

You can also run it locally with `streamlit run app.py` (see below).

## ▶️ How to run

```bash
git clone https://github.com/Abiyad-Islam/Sales-Analytics.git
cd Sales-Analytics
pip install -r requirements.txt

streamlit run app.py                           # interactive app
```

To rebuild the README charts from the sample data:

```bash
pip install -r requirements-dev.txt
python scripts/make_readme_charts.py
```

## ⚠️ Honest limitations

- The sample dataset is **synthetic**. Its figures show what the app does and are not real business results.
- The forecast is a simple trend-plus-seasonality model. It needs at least a year of history to capture seasonality and does not account for promotions, price changes or stock-outs.
- RFM segments and cohorts depend on a reliable customer ID. Guest checkouts or reused IDs will distort them.
- Column detection is rule-based. Unusual column names may need a manual fix in the **Column mapping** panel.
- Files are processed in memory and nothing is stored, so there is no saved history between sessions.

## 📁 Repository structure

```
Sales-Analytics/
├── app.py                        # Streamlit app
├── revenue_lens/                 # analysis package
│   ├── loader.py                 #   file reading and cleaning
│   ├── columns.py                #   automatic column detection
│   ├── parsing.py                #   number and date parsing
│   ├── analysis.py               #   KPIs, RFM, cohorts, Pareto, anomalies
│   ├── forecast.py               #   trend + seasonality forecast
│   ├── insights.py               #   ranked written insights
│   ├── charts.py                 #   Plotly charts
│   ├── formatting.py             #   money, percent and date labels
│   └── theme.py                  #   light/dark palette and CSS
├── data/                         # sample dataset
├── assets/                       # app icon
├── images/                       # README charts and app screenshots
├── scripts/make_readme_charts.py # rebuilds images/
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── LICENSE
└── README.md
```

## 👤 Author

**Abiyad Islam**, Master of Business Analytics, Macquarie University
[GitHub](https://github.com/Abiyad-Islam)

## 📄 License

Code released under the [MIT License](LICENSE). The sample dataset is synthetic and free to reuse.
