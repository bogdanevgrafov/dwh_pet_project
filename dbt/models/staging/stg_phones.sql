with deduped as (
    {{ deduplicate(
        relation=source('apartments_service', 'phones'),
        partition_by='phones_id',
        order_by='_loaded_at desc, raw_id desc'
    ) }}
),

cleaned_digits as (
    select
        cast(phones_id as bigint) as phones_id,
        cast(user_id as bigint) as user_id,
        regexp_replace(phone, '[^0-9]', '', 'g') as digits,
        cast(is_primary as boolean) as raw_is_primary
    from deduped
    where user_id is not null
)

select
    phones_id,
    user_id,
    case
        when length(digits) = 11 and left(digits, 1) in ('7', '8')
            then '7' || substring(digits, 2)
        else null
    end as phone,
    case
        when row_number() over (
            partition by user_id
            order by coalesce(raw_is_primary, false) desc, phones_id desc
        ) = 1 then true
        else false
    end as is_primary
from cleaned_digits