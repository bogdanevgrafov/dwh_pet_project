with deduped as (
    {{ deduplicate( 
        relation=source('apartments_service', 'reviews'),
        partition_by='review_id',
        order_by='_loaded_at desc, raw_id desc'
    ) }}
)
select
    cast(review_id as bigint) as review_id,
    cast(author_id as bigint) as author_id,
    cast(contract_id as bigint) as contract_id,
    cast(nullif(regexp_replace(trim(comment), '\s+', ' ', 'g'), '') as text) as comment,
    case 
        when rating not between 1 and 5 then null
        else rating
    end as rating,
    created_at
from deduped
where author_id is not null and contract_id is not null