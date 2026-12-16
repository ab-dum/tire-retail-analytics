-- Fact: current stock snapshot, one row per product.
-- Holds the measurable numbers; links to dim_product via ean.
select
    ean,                                            -- foreign key -> dim_product
    storage_location,
    last_sync_date                                  as snapshot_date,

    -- base measures
    quantity,
    purchase_price,
    sales_price,
    stock_value,                                    -- quantity * purchase_price

    -- derived business measures
    quantity * sales_price                          as potential_revenue,
    quantity * (sales_price - purchase_price)       as potential_profit,

    -- market comparison (positive = we are more expensive than market avg)
    market_avg_price,
    market_offer_count,
    sales_price - market_avg_price                  as price_gap_vs_market
from {{ ref('stg_stock') }}
