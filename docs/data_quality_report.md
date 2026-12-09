# Data quality report

**Dataset:** Brazilian E-Commerce Public Dataset by Olist (9 CSV files, about 1.55M rows in total)
**Checked by:** 60 SQL checks in `sql/checks/`, run with `python scripts/run_checks.py`
**Result:** 0 failed checks, 22 warnings. Every warning is explained below together with the fix or the decision taken.

## How the checks work

Each check is a SQL query that counts the rows breaking one rule. A check has a severity:

- **error**: the rule must hold in the modeled data (`mart` schema). A non-zero count fails the run (exit code 1).
- **warn**: a known issue in the source data. It is counted, documented and handled in the staging layer.

The checks are grouped in five files:

| File | What it checks |
|---|---|
| `01_primary_keys.sql` | Keys are unique and not null in raw and mart tables |
| `02_referential_integrity.sql` | Every foreign key has a matching row (no orphans) |
| `03_accepted_values.sql` | Status codes, payment types, scores, state codes, zip codes, coordinates |
| `04_business_rules.sql` | Date order, positive prices, payments vs items, late-delivery flags, revenue reconciliation |
| `05_duplicates_and_missing.sql` | Duplicate reviews and geolocation rows, missing categories, AI classification coverage |

## Source tables

| Table | Rows | Key |
|---|---:|---|
| orders | 99,441 | order_id |
| order_items | 112,650 | order_id + order_item_id |
| order_payments | 103,886 | order_id + payment_sequential |
| order_reviews | 99,224 | review_id + order_id |
| customers | 99,441 | customer_id |
| sellers | 3,095 | seller_id |
| products | 32,951 | product_id |
| geolocation | 1,000,163 | none (many rows per zip code prefix) |
| product_category_name_translation | 71 | product_category_name |

## Issues found and how they were handled

| # | Issue | Rows | Handling |
|---:|---|---:|---|
| 1 | Exact duplicate rows in geolocation | 261,831 | Staging aggregates geolocation to one row per zip code prefix (average latitude and longitude, most common city and state). |
| 2 | Geolocation points outside Brazil | 42 | Excluded by a bounding box (latitude -34 to 6, longitude -74 to -34) before aggregation. |
| 3 | Customer zip codes missing from geolocation | 278 | Kept; location fields stay empty for these customers. State always comes from the customer table, so no state-level metric is affected. |
| 4 | Seller city names need cleaning (accents, "city / state" suffixes, e-mail addresses or numbers instead of a city) | 27 | `staging.clean_city()` removes accents, lower-cases, cuts suffixes and sets invalid values to null. The same function is used for customers and geolocation. |
| 5 | Carrier hand-over date earlier than the purchase date | 166 | Impossible timestamps; set to null in `stg_orders`. The staging check confirms 0 remain. |
| 6 | Order status "delivered" without a delivery date | 8 | Treated as not delivered (`is_delivered` requires both the status and the date), so they never enter delivery-time metrics. |
| 7 | Not-delivered orders that have a delivery date | 6 | Status wins: they are not counted as delivered. |
| 8 | Orders without any item | 775 | 767 are canceled or unavailable, 8 are stuck in created, invoiced or shipped. They have no revenue and no product or seller, so they are not in `fct_order_items`. Their reviews stay in `fct_reviews` with an empty seller (759 reviews, see the next row). |
| 9 | Reviews whose order has no item, so no seller | 759 | Kept in `fct_reviews` for satisfaction totals; excluded automatically from any seller or category breakdown. |
| 10 | Orders without a payment | 1 | Revenue is defined from item prices, not payments, so the order is still counted. |
| 11 | Payment type "not_defined" | 3 | Kept as its own value; it does not affect revenue. |
| 12 | Payment value not positive | 9 | 6 zero-value vouchers and the 3 "not_defined" payments; kept, payments are not used for revenue. |
| 13 | Payments do not match items plus freight (tolerance R$ 0.05) | 260 | Mostly installment interest and vouchers. **Decision:** revenue = sum of item prices of non-canceled orders, which is stable and reconciles exactly with staging (error check passes with 0 differences). |
| 14 | review_id not unique in raw reviews | 814 | The same review_id is reused for several orders (789 cases): one review covered a multi-order purchase. The key is (review_id, order_id), which is unique. |
| 15 | Orders with more than one review | 547 | `is_latest_for_order` keeps the latest answered review, so every order has exactly one review score in `fct_order_items` (error check passes). |
| 16 | Orders without a review | 768 | Review metrics (average score, % 1-2 stars) are computed over reviewed orders only. |
| 17 | Products without a category name | 610 | Category set to "unknown" (shown as "Unknown" in reports). |
| 18 | Categories without an English translation | 2 | Added manually in `stg_category_translation`: pc_gamer and portable_kitchen_food_preparers. The mart check confirms every product has an English category. |
| 19 | Products without weight or dimensions | 2 | Kept as nulls; these fields are not used in metrics. |
| 20 | customer_unique_id with several customer_id values | 2,997 | Not an error: Olist creates a new customer_id for every order. Customers are counted by customer_unique_id, which is the key of `dim_customer`. |
| 21 | Review texts shorter than 3 characters | 294 | Kept. The AI step classifies them, and they usually end up as "Other". |
| 22 | Canceled and unavailable orders | 1,234 | Not an error, but a definition: they are excluded from revenue and order counts, and kept in the data with their status. |

## Definitions that follow from the checks

- **Revenue:** sum of item prices (freight excluded) of orders that are not canceled or unavailable.
- **Delivered order:** status "delivered" and a delivery date.
- **Late order:** delivered after the estimated delivery date shown at checkout (calendar days).
- **Review score of an order:** the latest answered review for that order.
- **Customer:** customer_unique_id.
- **Analysis period for trends:** January 2017 to August 2018. Earlier and later months have only a few hundred orders (platform start-up and the end of the extract).

## AI classification coverage

All 42,370 distinct review texts are classified by `scripts/classify_reviews.py`; the coverage check passes with 0 missing.
The accuracy of the classification is measured separately in `notebooks/review_topics.ipynb`
(topic: 41% accuracy on 150 hand labels; sentiment: 70%).

## Full check results

| File | Check | Severity | Failed rows | Status |
|---|---|---|---:|---|
| 01_primary_keys | mart.dim_date.date_key is unique and not null | error | 0 | PASS |
| 01_primary_keys | mart.dim_customer.customer_key is unique and not null | error | 0 | PASS |
| 01_primary_keys | mart.dim_customer.customer_unique_id is unique | error | 0 | PASS |
| 01_primary_keys | mart.dim_product.product_key is unique and not null | error | 0 | PASS |
| 01_primary_keys | mart.dim_seller.seller_key is unique and not null | error | 0 | PASS |
| 01_primary_keys | mart.fct_order_items (order_id, order_item_id) is unique and not null | error | 0 | PASS |
| 01_primary_keys | mart.fct_reviews.review_key is unique and not null | error | 0 | PASS |
| 01_primary_keys | raw.orders.order_id is unique and not null | error | 0 | PASS |
| 01_primary_keys | raw.order_reviews.review_id is unique | warn | 814 | WARN |
| 01_primary_keys | raw.order_reviews (review_id, order_id) is unique | error | 0 | PASS |
| 02_referential_integrity | fct_order_items.customer_key exists in dim_customer | error | 0 | PASS |
| 02_referential_integrity | fct_order_items.product_key exists in dim_product | error | 0 | PASS |
| 02_referential_integrity | fct_order_items.seller_key exists in dim_seller | error | 0 | PASS |
| 02_referential_integrity | fct_order_items.purchase_date_key exists in dim_date | error | 0 | PASS |
| 02_referential_integrity | fct_reviews.customer_key exists in dim_customer | error | 0 | PASS |
| 02_referential_integrity | fct_reviews.purchase_date_key exists in dim_date | error | 0 | PASS |
| 02_referential_integrity | fct_reviews.seller_key is set (orders without items have no seller) | warn | 759 | WARN |
| 02_referential_integrity | raw.order_items.product_id exists in raw.products | error | 0 | PASS |
| 02_referential_integrity | raw.order_items.seller_id exists in raw.sellers | error | 0 | PASS |
| 02_referential_integrity | raw.orders.customer_id exists in raw.customers | error | 0 | PASS |
| 02_referential_integrity | raw.order_reviews.order_id exists in raw.orders | error | 0 | PASS |
| 02_referential_integrity | raw.orders has at least one item | warn | 775 | WARN |
| 02_referential_integrity | raw.orders has at least one payment | warn | 1 | WARN |
| 02_referential_integrity | raw.customers.zip_code_prefix exists in raw.geolocation | warn | 278 | WARN |
| 03_accepted_values | order_status has only known values | error | 0 | PASS |
| 03_accepted_values | payment_type has only known values | error | 0 | PASS |
| 03_accepted_values | payment_type is defined | warn | 3 | WARN |
| 03_accepted_values | review_score is between 1 and 5 | error | 0 | PASS |
| 03_accepted_values | customer state is a valid Brazilian UF code | error | 0 | PASS |
| 03_accepted_values | seller state is a valid Brazilian UF code | error | 0 | PASS |
| 03_accepted_values | zip code prefix has 5 digits | error | 0 | PASS |
| 03_accepted_values | seller city needs no cleaning (accents, state suffixes, invalid values) | warn | 27 | WARN |
| 03_accepted_values | geolocation point lies inside Brazil | warn | 42 | WARN |
| 04_business_rules | delivery date is not earlier than purchase date | error | 0 | PASS |
| 04_business_rules | approval date is not earlier than purchase date | error | 0 | PASS |
| 04_business_rules | carrier hand-over date is not earlier than purchase date (raw) | warn | 166 | WARN |
| 04_business_rules | carrier hand-over date is not earlier than purchase date (staging) | error | 0 | PASS |
| 04_business_rules | delivered orders have a delivery date | warn | 8 | WARN |
| 04_business_rules | non-delivered orders have no delivery date | warn | 6 | WARN |
| 04_business_rules | price is positive | error | 0 | PASS |
| 04_business_rules | freight value is not negative | error | 0 | PASS |
| 04_business_rules | payment value is positive | warn | 9 | WARN |
| 04_business_rules | payments match items plus freight (tolerance 0.05) | warn | 260 | WARN |
| 04_business_rules | delivery_days is not negative in fct_order_items | error | 0 | PASS |
| 04_business_rules | delivered_late is set for every delivered item | error | 0 | PASS |
| 04_business_rules | months_since_first_purchase is not negative | error | 0 | PASS |
| 04_business_rules | review answer is not earlier than review creation | error | 0 | PASS |
| 04_business_rules | fct_order_items revenue equals staging revenue for valid orders | error | 0 | PASS |
| 05_duplicates_and_missing | orders with more than one review | warn | 547 | WARN |
| 05_duplicates_and_missing | review_id reused for several orders | warn | 789 | WARN |
| 05_duplicates_and_missing | fct_order_items has exactly one review score per order | error | 0 | PASS |
| 05_duplicates_and_missing | orders without a review | warn | 768 | WARN |
| 05_duplicates_and_missing | products without a category name (raw) | warn | 610 | WARN |
| 05_duplicates_and_missing | categories without an English translation (raw) | warn | 2 | WARN |
| 05_duplicates_and_missing | products without an English category (mart) | error | 0 | PASS |
| 05_duplicates_and_missing | products without weight or dimensions | warn | 2 | WARN |
| 05_duplicates_and_missing | exact duplicate rows in geolocation | warn | 261,831 | WARN |
| 05_duplicates_and_missing | customer_unique_id with several customer_id values (repeat buyers) | warn | 2,997 | WARN |
| 05_duplicates_and_missing | review texts shorter than 3 characters | warn | 294 | WARN |
| 05_duplicates_and_missing | review texts not yet classified by the AI step | warn | 0 | PASS |
