select 'order_status has only known values' as check_name, 'error' as severity, count(*) as failed_rows
from staging.stg_orders
where order_status not in ('created', 'approved', 'invoiced', 'processing', 'shipped', 'delivered', 'canceled', 'unavailable')
union all
select 'payment_type has only known values', 'error', count(*)
from staging.stg_order_payments
where payment_type not in ('credit_card', 'boleto', 'voucher', 'debit_card', 'not_defined')
union all
select 'payment_type is defined', 'warn', count(*)
from staging.stg_order_payments
where payment_type = 'not_defined'
union all
select 'review_score is between 1 and 5', 'error', count(*)
from staging.stg_order_reviews
where review_score not between 1 and 5 or review_score is null
union all
select 'customer state is a valid Brazilian UF code', 'error', count(*)
from staging.stg_customers
where state not in (
    'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA',
    'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'
)
union all
select 'seller state is a valid Brazilian UF code', 'error', count(*)
from staging.stg_sellers
where state not in (
    'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA',
    'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'
)
union all
select 'zip code prefix has 5 digits', 'error', count(*)
from (
    select zip_code_prefix from staging.stg_customers
    union all
    select zip_code_prefix from staging.stg_sellers
) z
where zip_code_prefix !~ '^\d{5}$'
union all
select 'seller city needs no cleaning (accents, state suffixes, invalid values)', 'warn', count(*)
from raw.sellers
where staging.clean_city(seller_city) is distinct from lower(trim(seller_city))
union all
select 'geolocation point lies inside Brazil', 'warn', count(*)
from raw.geolocation
where geolocation_lat::numeric not between -34 and 6
   or geolocation_lng::numeric not between -74 and -34;
