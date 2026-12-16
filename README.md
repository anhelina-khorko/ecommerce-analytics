# E-commerce Analytics: from Raw Orders to Business Decisions

> SQL · PostgreSQL · Power BI · Excel · Python · Statistics · AI review classification

An end-to-end analysis of about 100k orders from Olist, a Brazilian e-commerce marketplace. Raw CSV files are loaded
into PostgreSQL, checked with 60 data quality rules, modeled into a star schema with SQL, analyzed with SQL and Python,
and presented in a Power BI report and an Excel report for managers. An AI step tags 42k Portuguese review texts by
topic, and its accuracy is measured against hand-labeled reviews.

![Power BI: delivery and customer satisfaction](powerbi/screenshots/02_delivery_and_reviews.png)

## Key findings

| Question | Answer |
|---|---|
| How do revenue and orders develop? | R$ 13.45M from 97,905 orders (Jan 2017 - Aug 2018). Jan-Aug 2018 revenue is 2.4x the same months of 2017, driven by order count; average order value stays near R$ 137. |
| Does late delivery lower review scores? | Yes, strongly. Late orders get 1-2 stars in 62% of cases vs 9% on time (Mann-Whitney U, p < 0.001, rank-biserial r = 0.64; bootstrap 95% CI of the gap: 52-54 p.p.). |
| How many customers come back? | About 3%. Retention after one month is below 1% for every cohort, so growth comes from new customers. |
| Who generates 1-2 star reviews? | They are spread across many sellers; Bed Bath Table, Health Beauty and Computers Accessories have the most 1-2 star orders. North-East states get 12.8% late orders vs 4.5% in São Paulo. |
| What do unhappy customers complain about? | Delivery (38%) and damaged, wrong or missing items (29%). For orders that arrived on time, item problems are the top complaint. |
| What should the business do? | Honest delivery estimates by route, shorter routes to the North-East, and a packing standard for sellers. See the [insights memo](docs/insights.md). |

## Architecture

```mermaid
flowchart LR
    A[CSV files] --> B[(PostgreSQL<br/>raw schema)]
    B --> C[SQL staging<br/>+ 60 quality checks]
    C --> D[Star schema<br/>mart schema]
    D --> E[Power BI report]
    D --> G[Excel report<br/>for managers]
    D --> H[Python: EDA,<br/>statistics]
    C --> I[AI review topics<br/>ai schema]
    I --> D
```

## Repository structure

```
ecommerce-analytics/
├── data/raw/              # Olist CSV files (not committed, see "How to run")
├── scripts/
│   ├── load_raw.py        # CSV -> PostgreSQL raw schema
│   ├── run_sql.py         # runs SQL files or folders in order
│   ├── run_checks.py      # runs the data quality checks, fails on errors
│   ├── classify_reviews.py      # AI topic and sentiment classification
│   ├── make_labeling_sample.py  # stratified sample for hand labeling
│   └── build_excel_base.py      # data, formulas and charts of the Excel report
├── sql/
│   ├── models/            # 01_staging.sql, 02_dimensions.sql, 03_facts.sql
│   ├── checks/            # 5 files, 60 data quality checks
│   └── analysis/          # monthly KPIs, cohorts, delivery vs reviews, low reviews by seller and category
├── notebooks/             # eda.ipynb, stats_delivery_reviews.ipynb, review_topics.ipynb
├── powerbi/               # report.pbix, report.pdf, screenshots/, PBIP source (TMDL model + PBIR report)
├── excel/                 # stakeholder_report.xlsx
└── docs/                  # insights memo, data quality report, labeled reviews, LinkedIn post, demo script
```

## Data model (star schema)

| Table | Grain | Main columns |
|---|---|---|
| `mart.fct_order_items` | one row per order item | price, freight, delivery days, late flag, days vs estimate, review score, first-order flag, months since first purchase |
| `mart.fct_reviews` | one row per review and order | score, comment, AI topic and sentiment with scores, late flag |
| `mart.dim_customer` | one row per customer_unique_id | state, city, first purchase month (cohort) |
| `mart.dim_product` | one row per product | category in English |
| `mart.dim_seller` | one row per seller | state, cleaned city |
| `mart.dim_date` | one row per day | year, month, year-month, weekday |

Staging views clean the raw data: impossible dates set to null, city names normalized, two missing category
translations added, geolocation de-duplicated, one review per order selected. Every decision is listed in the
[data quality report](docs/data_quality_report.md).

## Data quality

`python scripts/run_checks.py` runs 60 checks (keys, referential integrity, accepted values, business rules,
duplicates and missing values). **Result: 0 errors, 22 documented warnings.** Examples: 261,831 duplicate geolocation
rows, 166 carrier dates before the purchase date, 789 review IDs reused across orders, 260 orders whose payments do not
match items plus freight. Errors make the script exit with code 1, so it can run in CI.

## Analysis and statistics

- **SQL** (`sql/analysis/`): monthly KPIs with month-over-month change and running totals (window functions), cohort
  retention by first-purchase month, delivery delay vs review score, sellers and categories with the most 1-2 star reviews.
- **EDA** ([eda.ipynb](notebooks/eda.ipynb)): coverage, trends, order value, payments, delivery time, review scores, repeat customers.
- **Hypothesis test** ([stats_delivery_reviews.ipynb](notebooks/stats_delivery_reviews.ipynb)): Mann-Whitney U test,
  rank-biserial effect size, bootstrap confidence intervals, dose-response by days late, and a robustness check inside
  each state and category. Late orders are 6.7% of delivered orders but 32.5% of their 1-2 star reviews.

![Share of 1-2 star reviews by delivery delay](docs/images/low_reviews_by_delivery_delay.png)

## AI component: review topics with measured accuracy

- **Model:** zero-shot NLI classification with `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` (topics) and
  `cardiffnlp/twitter-xlm-roberta-base-sentiment` (sentiment). Runs locally on CPU, no paid API; 42,370 texts in about
  2 hours with 4 parallel workers.
- **Evaluation** ([review_topics.ipynb](notebooks/review_topics.ipynb)): 150 reviews drawn per star rating and labeled
  by hand **before** looking at predictions ([labeled sample](docs/labeled_reviews_sample.csv)).

| Task | Model | Baseline |
|---|---|---|
| Topic, 6 classes | 41% accuracy, macro F1 0.43 | majority class 33% / 0.08 |
| Topic, predictions with confidence > 0.9 | 72% accuracy | |
| Sentiment, 3 classes | 70% accuracy, macro F1 0.62 | star rating rule 78% / 0.68 |

The per-review accuracy is modest, so the report uses the topics for **shares**, which match the hand labels well for
the main topic (delivery 37% in both). The notebook shows the confusion matrix, five typical mistakes with explanations,
and next steps (keyword rules for clear cases, multi-label topics, a fresh labeled test set).

![Complaint topics](docs/images/complaint_topics.png)

## Power BI report

`powerbi/report.pbix` (data included) · [PDF export](powerbi/report.pdf) · source in PBIP format
(`powerbi/ecommerce_analytics.pbip`, TMDL model and PBIR report, readable in Git).

| Page | Content |
|---|---|
| Executive overview | KPI cards, revenue by month with a custom tooltip page, top categories, monthly KPI table with MoM/YoY conditional formatting |
| Delivery and reviews | late rate, share of 1-2 star reviews by days vs the promised date, late rate by state, AI complaint topics, seller table |
| Customers and cohorts | customers, repeat rate, cohort retention matrix (heatmap), new vs returning customers |
| Seller detail | drill-through page: one seller's KPIs, monthly revenue, complaint topics and review texts |

**Model:** star schema imported from PostgreSQL with parameters (`PgServer`, `PgDatabase`), one-to-many
single-direction relationships, a marked date table, hidden technical columns, and 34 measures in a separate
`Key Measures` table: Total Revenue, Orders, Average Order Value, Revenue MoM % and YoY %, Running Total Revenue,
Late Delivery Rate, Average Review Score, % 1-2 Star Reviews, Repeat Customer Rate, Cohort Retention % and others.
**Features:** drill-through, report-page tooltip, slicers synced across pages, conditional formatting, a report-level
filter for the analysis period.

| | |
|---|---|
| ![Executive overview](powerbi/screenshots/01_executive_overview.png) | ![Customers and cohorts](powerbi/screenshots/03_customers_and_cohorts.png) |
| ![Seller detail](powerbi/screenshots/04_seller_detail_drillthrough.png) | ![Month tooltip](powerbi/screenshots/05_month_tooltip.png) |

## Excel report for managers

`excel/stakeholder_report.xlsx`, built for Excel for the web:

- **Summary:** year and customer state dropdowns, KPI cells with SUMIFS/COUNTIFS/AVERAGEIFS, highlights found with
  XLOOKUP, monthly table and two charts.
- **Pivot report:** three PivotTables (by month, category and customer state) on the order table, filtered together by
  Year, Category and Customer State slicers.
- **Lookup:** seller and category lookups with XLOOKUP (by seller name or by revenue rank).
- **Data, Sellers, Categories:** Excel tables (`tblOrders`, `tblSellers`, `tblCategories`); **Definitions:** metric definitions.

`scripts/build_excel_base.py` writes the data, formulas, lookups and charts; the PivotTables and slicers were added in Excel for the web.

## How to run

Requirements: Python 3.12+, PostgreSQL 14+, Power BI Desktop (Windows) for the report.

1. Download the [Olist dataset from Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and unzip it into `data/raw/`.
2. Create the environment and the connection settings:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
   Then set your PostgreSQL password in `.env`.
3. Load the raw data and build the models:
   ```
   python scripts/load_raw.py
   python scripts/run_sql.py sql/models
   ```
4. Classify the review texts (about 2 hours on a CPU; resumable; run several workers with `--shard` and `--shards`),
   then rebuild the facts and run the checks:
   ```
   python scripts/classify_reviews.py --shard 0 --shards 4
   python scripts/run_sql.py sql/models/03_facts.sql
   python scripts/run_checks.py
   ```
5. Run the notebooks in `notebooks/`.
6. Open `powerbi/report.pbix` (or `powerbi/ecommerce_analytics.pbip`), set the `PgServer` and `PgDatabase`
   parameters if needed, and refresh.
7. Build the Excel base workbook with `python scripts/build_excel_base.py --output excel/new_report.xlsx`.

## Dataset and license

Brazilian E-Commerce Public Dataset by Olist, published on Kaggle under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The data is used here for non-commercial,
educational purposes; seller and customer identifiers are anonymized by Olist. Raw files are not included in this repository. Code is under the MIT License (see LICENSE). Derived data in this repository (the Power BI file powerbi/report.pbix, the Excel report excel/stakeholder_report.xlsx and the hand-labeled reviews in docs/) comes from the Olist dataset and is shared under the same CC BY-NC-SA 4.0 license.
