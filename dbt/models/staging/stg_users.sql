with deduped as (
    {{ deduplicate(
        relation=source('apartments_service', 'users'),
        partition_by='user_id',
        order_by='updated_at desc nulls last, _loaded_at desc, raw_id desc'
    ) }}
)

select
    cast(user_id as bigint) as user_id,
    cast(regexp_replace(trim(full_name), '\s+', ' ', 'g') as text) as full_name,
    case
        when trim(email) like '%@%.%' and trim(email) not like '% %'
            then lower(trim(email))
        else null
    end as email,
    cast(birth_date as date) as birth_date,
    cast({{ clean_city('city') }} as text) as city,
    cast(registration_address as text) as registration_address,
    cast(created_at as timestamp) as created_at,
    cast(updated_at as timestamp) as updated_at
from deduped