with monthly as (
    select
        d.month_start,
        sum(f.price) as revenue,
        count(distinct f.order_id) as orders,
        count(distinct f.customer_key) as customers
    from mart.fct_order_items f
    join mart.dim_date d on d.date_key = f.purchase_date_key
    where d.month_start between date '2017-01-01' and date '2018-08-01'
    group by d.month_start
)
select
    to_char(month_start, 'YYYY-MM') as month,
    round(revenue, 2) as revenue,
    orders,
    customers,
    round(revenue / orders, 2) as average_order_value,
    round(100.0 * (revenue / lag(revenue) over (order by month_start) - 1), 1) as revenue_mom_pct,
    round(100.0 * (revenue / lag(revenue, 12) over (order by month_start) - 1), 1) as revenue_yoy_pct,
    round(sum(revenue) over (
        partition by extract(year from month_start)
        order by month_start
        rows between unbounded preceding and current row
    ), 2) as revenue_ytd,
    round(avg(revenue) over (order by month_start rows between 2 preceding and current row), 2) as revenue_3m_moving_avg
from monthly
order by month_start;

with category_monthly as (
    select
        p.category,
        d.year,
        sum(f.price) as revenue,
        count(distinct f.order_id) as orders
    from mart.fct_order_items f
    join mart.dim_product p on p.product_key = f.product_key
    join mart.dim_date d on d.date_key = f.purchase_date_key
    where d.month_start between date '2017-01-01' and date '2018-08-01'
    group by p.category, d.year
),
ranked as (
    select
        category,
        year,
        revenue,
        orders,
        round(revenue / orders, 2) as average_order_value,
        round(100.0 * revenue / sum(revenue) over (partition by year), 2) as revenue_share_pct,
        dense_rank() over (partition by year order by revenue desc) as revenue_rank
    from category_monthly
)
select *
from ranked
where revenue_rank <= 10
order by year, revenue_rank;
