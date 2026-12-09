# Insights memo: what drives unhappy customers at Olist

**To:** Head of Marketplace Operations
**Data:** 97,905 orders, January 2017 to August 2018 (Olist, Brazil) · **Sources:** SQL analysis, statistical test,
AI review topics, Power BI report (`powerbi/report.pbix`)

Olist grew fast: 2018 revenue (January to August) is about 2.4 times the same months of 2017, and the average order
value stayed flat at about R$ 137. Customer satisfaction did not keep up. One order in seven (13.8%) gets a 1-2 star
review, and only 3% of customers ever order again, so every unhappy first-time buyer is very likely a lost customer.

## Three insights

**1. A late delivery is the strongest predictor of a bad review.**
Late orders get 1-2 stars in 62% of cases against 9% for orders delivered on time, and score 2.0 points lower on average
(Mann-Whitney U test, p < 0.001, large effect; 95% CI for the gap in 1-2 star share: 52 to 54 p.p.).
Late orders are only 6.7% of delivered orders but cause 32.5% of their 1-2 star reviews. At the on-time rate,
about 3,400 of these reviews would not have happened. Each extra day past the promised date makes it worse:
1-3 days late gives 32% 1-2 star reviews, more than a week late about 80%. Arriving very early adds almost nothing,
so customers judge against the **promised** date.

**2. Delays are a regional problem: the North-East waits for São Paulo.**
71% of orders are shipped by sellers in São Paulo state. Customers in São Paulo get 4.5% late orders;
in the nine North-East states the late rate is 12.8% (Maranhão 17.5%, Ceará 13.8%, Bahia 12.2%). These states place 9% of delivered
orders but receive 18% of all late ones. Outside the region, Rio de Janeiro (12.2%), Pará (11.3%) and Espírito Santo (10.7%)
have the same problem, while Minas Gerais and Paraná, close to São Paulo, stay near 4%.

**3. The second complaint theme is the parcel itself: damaged, wrong or missing items.**
AI topic classification of 10,943 commented 1-2 star reviews shows delivery (38%) and damaged, wrong or incomplete items (29%)
as the two big themes; product quality, customer service and price together are only 12%.
For orders that arrived **on time**, item problems are the top complaint (39% vs 22% for delivery), so better logistics
alone will not remove them. Complaints are spread across many sellers (the 100 sellers with the most 1-2 star reviews
account for 49% of them and 43% of orders), so this needs a platform-wide standard rather than action against a few sellers.

## Three recommendations

| # | Action | Why | How to measure |
|---:|---|---|---|
| 1 | **Make delivery estimates honest by route.** Add a buffer to the estimate for long routes (São Paulo sellers to North-East and Rio de Janeiro customers) and notify customers proactively when an order is at risk of missing its date. | The promise, not the speed, drives the score: orders 0-7 days early get 10% 1-2 star reviews, about the same as orders two weeks early (9%). | Late delivery rate by state (Power BI page 2); target: North-East from 12.8% to below 8% within two quarters. |
| 2 | **Shorten the long routes.** Recruit sellers and partner warehouses in the North-East for the top categories, and review carrier performance on the São Paulo → North-East lanes. | 18% of late orders go to a region with 9% of orders; a local seller base also lowers freight cost. | Share of North-East orders shipped from inside the region; average delivery days by state. |
| 3 | **Introduce a packing and order-completeness standard for sellers.** A checklist for multi-item orders and fragile goods, a photo of the packed parcel, and the share of "damaged or wrong item" complaints on every seller's dashboard (Seller detail page). | 29% of commented 1-2 star reviews are item problems, and they dominate complaints on on-time orders. | Monthly share of 1-2 star reviews tagged "Damaged or wrong item"; % 1-2 star reviews per seller. |

**Expected effect.** If late orders were reviewed like on-time ones, the share of 1-2 star reviews would fall from about 14% to
about 10%. That is the upper bound for actions 1 and 2; action 3 targets most of the remaining complaints that have a clear cause.

## Caveats

- The data is observational: the delivery effect is a strong, dose-dependent association that holds inside every large state
  and category, not a controlled experiment.
- AI topics are 41% accurate per review (150 hand-labeled reviews) but reproduce the hand-labeled topic shares well for delivery;
  item problems are likely **under**-counted. Use the topic shares for direction, not for single reviews.
- Revenue is item value without freight. Canceled and unavailable orders are excluded (see `docs/data_quality_report.md`).
