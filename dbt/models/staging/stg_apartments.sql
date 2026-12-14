with deduped as (
    {{ deduplicate(
        relation=source('apartments_service', 'apartments'),
        partition_by='apartments_id',
        order_by='_loaded_at desc, raw_id desc'
    ) }}
)

select
    cast(apartments_id as bigint) as apartment_id,
    cast({{ clean_city('city') }} as text) as city,
    trim(regexp_replace(address, '\s+', ' ', 'g')) as address,
    cast(owner_id as bigint) as owner_id,
    case 
        when rooms_count <= 0 then null 
        else cast(rooms_count as smallint)
    end as rooms_count,
    case
        when area <= 0 then null
        else cast(area as numeric(6, 2))
    end as area_sqm
from deduped
where owner_id is not null