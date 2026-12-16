-- Staging: 1:1 cleanup of raw purchase lines (goods intake).
-- One row per purchase line. English names, recalculated cost, discount vs list price.
with source as (
    select * from {{ source('topm', 'purchases_raw') }}
),

cleaned as (
    select
        -- keys
        purchase_line_id,
        delivery_key,
        staff_key,
        cast(ean as varchar(20))                     as ean,

        -- when and where
        purchase_date,
        source                                       as purchase_channel,
        nullif(trim(location), '')                   as storage_location,

        -- product attributes as recorded on the purchase line
        upper(trim(brand))                           as brand,
        trim(size)                                   as size_label,
        {{ translate_season('season') }}             as season,

        -- quantities and prices
        quantity,
        ek                                           as purchase_price,
        kb_price                                     as list_price,     -- manufacturer's gross list price (KB price)

        -- recalculated from the rounded unit price so totals always reconcile
        quantity * ek                                as purchase_cost,

        -- discount vs list price; null when either price is unknown
        case
            when kb_price > 0 and ek is not null
            then cast(1 - ek / kb_price as decimal(6, 4))
        end                                          as discount_rate
    from source
)

select * from cleaned