with deduped as (
    {{ deduplicate(
        relation=source('apartments_service', 'listing'),
        partition_by='listing_id',
        order_by='updated_at desc nulls last, _loaded_at desc, raw_id desc'    
    ) }}
)

select 
    cast(listing_id as bigint) as listing_id,
    cast(apartments_id as bigint) as apartment_id,
    cast(lower(trim(status)) as varchar(15)) as status,
    deposit,
    monthly_price,
    created_at,
    updated_at,
    case
        when closed_at < created_at
        then null
        else closed_at
    end as closed_at
from deduped
where apartments_id is not null