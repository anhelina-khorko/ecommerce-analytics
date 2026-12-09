with customer_months as (
    select distinct
        c.customer_key,
        c.cohort_month,
        f.months_since_first_purchase
    from mart.fct_order_items f
    join mart.dim_customer c on c.customer_key = f.customer_key
    where c.cohort_month between date '2017-01-01' and date '2018-08-01'
),
cohort_size as (
    select cohort_month, count(*) as customers
    from customer_months
    where months_since_first_purchase = 0
    group by cohort_month
)
select
    to_char(m.cohort_month, 'YYYY-MM') as cohort,
    s.customers as cohort_customers,
    m.months_since_first_purchase,
    count(distinct m.customer_key) as active_customers,
    round(100.0 * count(distinct m.customer_key) / s.customers, 2) as retention_pct
from customer_months m
join cohort_size s on s.cohort_month = m.cohort_month
where m.months_since_first_purchase between 0 and 12
group by m.cohort_month, s.customers, m.months_since_first_purchase
order by m.cohort_month, m.months_since_first_purchase;

with customer_orders as (
    select customer_key, count(distinct order_id) as orders
    from mart.fct_order_items
    group by customer_key
)
select
    count(*) as customers,
    count(*) filter (where orders > 1) as repeat_customers,
    round(100.0 * count(*) filter (where orders > 1) / count(*), 2) as repeat_customer_rate_pct,
    round(avg(orders), 3) as orders_per_customer,
    max(orders) as max_orders_per_customer
from customer_orders;

with first_orders as (
    select
        c.customer_key,
        c.first_purchase_at,
        min(d.date) filter (where f.months_since_first_purchase >= 0 and d.date > c.first_purchase_at::date) as second_purchase_date
    from mart.dim_customer c
    join mart.fct_order_items f on f.customer_key = c.customer_key
    join mart.dim_date d on d.date_key = f.purchase_date_key
    group by c.customer_key, c.first_purchase_at
)
select
    width_bucket(second_purchase_date - first_purchase_at::date, array[0, 31, 91, 181, 366]) as bucket,
    case width_bucket(second_purchase_date - first_purchase_at::date, array[0, 31, 91, 181, 366])
        when 1 then '1-30 days'
        when 2 then '31-90 days'
        when 3 then '91-180 days'
        when 4 then '181-365 days'
        else 'over 365 days'
    end as time_to_second_purchase,
    count(*) as customers
from first_orders
where second_purchase_date is not null
group by 1, 2
order by 1;
