{% macro deduplicate(relation, partition_by, order_by) %}
    select *
    from (
        select
            *,
            row_number() over (
                partition by {{ partition_by }}
                order by {{ order_by }}
            ) as _dedup_rn
        from {{ relation }}
        where {{ partition_by }} is not null
    ) as _deduped_sub
    where _dedup_rn = 1
{% endmacro %}