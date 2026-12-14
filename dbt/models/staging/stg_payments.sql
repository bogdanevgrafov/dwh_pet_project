with deduped as (
    {{ deduplicate(
        relation=source('apartments_service', 'payments'),
        partition_by='payment_id',
        order_by='updated_at desc nulls last, _loaded_at desc, raw_id desc'
    ) }}
)

select 
    cast(payment_id as bigint) as payment_id,
    cast(contract_id as bigint) as contract_id,
    cast(amount as numeric(10, 2)) as amount,
    cast(lower(trim(status)) as varchar(15)) as status,
    cast(lower(trim(payment_type)) as varchar(20)) as payment_type,
    billing_period,
    case
        when paid_at < created_at then null
        else paid_at
    end as paid_at,
    due_date,
    created_at,
    updated_at
from deduped
where contract_id is not null
