-- Singular test: a purchase discount must be between 0% and 100%.
-- A negative value would mean we paid MORE than the list price (likely a data error).
-- dbt treats every row returned here as a failure.
select
    purchase_line_id,
    purchase_price,
    list_price,
    discount_rate
from {{ ref('stg_purchases') }}
where discount_rate < 0
   or discount_rate >= 1