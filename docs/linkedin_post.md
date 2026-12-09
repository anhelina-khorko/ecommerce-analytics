# LinkedIn post

**Image to attach:** `docs/images/low_reviews_by_delivery_delay.png`

---

One day late is enough to lose a customer.

I analysed 100k real orders from Olist, a Brazilian e-commerce marketplace, to find out what makes customers leave 1-2 star reviews.

What I found:

📦 Orders delivered on time get a 1-2 star review 9% of the time. Late orders: 62%. One week late: about 80%.
📍 Most sellers are in São Paulo, so customers in the North-East get almost 3x more late orders than customers in São Paulo.
🤖 An AI model tagged 42k Portuguese review texts by topic. After delivery, the second biggest complaint is damaged, wrong or missing items, and for orders that arrived on time it is the top one.

My three recommendations: make delivery estimates honest by route, shorten the long São Paulo to North-East routes, and give sellers a packing standard.

How I built it:
• PostgreSQL: raw data, 60 data quality checks, a star schema in SQL
• Python: EDA and a Mann-Whitney U test with bootstrap confidence intervals
• AI: zero-shot topic classification, measured against 150 reviews I labeled by hand. Honest result: 41% accuracy per review. That is good enough for topic shares, not for single reviews, and simple keyword rules did better on this sample
• Power BI: 4-page report with DAX time intelligence, drill-through to a seller page, custom tooltips and a cohort matrix
• Excel: a manager report with pivot tables, slicers and XLOOKUP

The most useful lesson: measure your AI step before you put it in a dashboard.

Code, report and memo: github.com/anhelina-khorko/ecommerce-analytics

#DataAnalytics #SQL #PowerBI #Python #DataQuality #Ecommerce
