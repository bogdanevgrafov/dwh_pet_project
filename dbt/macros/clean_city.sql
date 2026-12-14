{% macro clean_city(column_name) %}
    CASE 
        WHEN REGEXP_REPLACE(LOWER(TRIM({{ column_name }})), '^г\.?\s*', '') IN ('спб', 'питер')
            THEN 'Санкт-Петербург'
        ELSE INITCAP(REGEXP_REPLACE(LOWER(TRIM({{ column_name }})), '^г\.?\s*', ''))
    END
{% endmacro %}

