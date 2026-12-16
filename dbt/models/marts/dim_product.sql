-- Dimension: one row per product with its descriptive attributes.
-- Answers "what is this product?" (no numbers to sum here).
select
    ean,                                            -- primary key
    brand,
    description,
    season,
    vehicle_class,
    width,
    aspect_ratio,
    rim_diameter,
    -- human-readable size, e.g. "205/55 R16"
    concat(width, '/', aspect_ratio, ' R', rim_diameter) as size_label
from {{ ref('stg_stock') }}
