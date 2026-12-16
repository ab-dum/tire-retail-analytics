-- Staging: 1:1 cleanup of the raw stock table.
-- One row per product (EAN). Standardize text, cast types, rename to English.
with source as (
    select * from {{ source('topm', 'stock_raw') }}
),

cleaned as (
    select
        -- keys
        cast(ean as varchar(20))                     as ean,

        -- product attributes
        upper(trim(brand))                           as brand,
        trim(description)                            as description,
                -- translate German season labels; unknown values -> null
        case trim(season)
            when 'Sommer'           then 'Summer'
            when 'Winter'           then 'Winter'
            when 'Ganzjahresreifen' then 'All-Season'
        end                                          as season,

        -- unify spelling variants and translate vehicle classes
        case trim(vehicle_class)
            when 'PKW'         then 'Passenger Car'
            when 'Offroad'     then 'SUV/4x4'
            when 'Off-Road'    then 'SUV/4x4'
            when 'LLKW'        then 'Light Truck'
            when 'LKW'         then 'Truck'
            when 'Motorrad'    then 'Motorcycle'
            when 'Reifen'      then 'Other'
            else 'Other'
        end                                          as vehicle_class,
        try_cast(width as int)                       as width,
        try_cast(aspect as int)                      as aspect_ratio,
        try_cast(rim_diameter as int)                as rim_diameter,

        -- stock & prices
        try_cast(quantity as int)                    as quantity,
        try_cast(ek as decimal(10, 2))               as purchase_price,
        try_cast(stock_value as decimal(12, 2))      as stock_value,
        try_cast(our_price_at as decimal(10, 2))     as sales_price,
        try_cast(unit_margin as decimal(10, 2))      as unit_margin,

        -- market data (competitor prices)
        try_cast(market_avg_price as decimal(10, 2)) as market_avg_price,
        try_cast(market_total_offers as int)         as market_offer_count,

        -- warehouse & timestamps
        nullif(trim(lagerort), '')                   as storage_location,
        try_cast(last_sync as date)                  as last_sync_date,
        try_cast(market_scraped_at as date)          as market_scraped_date
    from source
    where ean is not null
)

select * from cleaned
