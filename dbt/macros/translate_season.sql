-- Translates German season labels from the source system to English.
-- Anything else (empty, junk like 'L', or a vehicle type like 'Motorrad') -> null.
{% macro translate_season(column_name) %}
    case trim({{ column_name }})
        when 'Sommer'           then 'Summer'
        when 'Winter'           then 'Winter'
        when 'Ganzjahresreifen' then 'All-Season'
    end
{% endmacro %}