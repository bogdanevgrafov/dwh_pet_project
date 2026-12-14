with deduped as (
    {{ deduplicate(
        relation=source('apartments_service', 'contracts'),
        partition_by='contract_id',
        order_by='updated_at desc nulls last, _loaded_at desc, raw_id desc'
    ) }}
)

select 
    cast(contract_id as bigint) as contract_id,
    cast(user_id as bigint) as tenant_id,
    cast(listing_id as bigint) as listing_id,
    monthly_rent,
    deposit,
    start_date,
    case
        when end_date < start_date then null
        else end_date
    end as end_date,

    cast(lower(trim(status)) as varchar(20)) as status,
    created_at,
    updated_at
from deduped
where user_id is not null and listing_id is not null
