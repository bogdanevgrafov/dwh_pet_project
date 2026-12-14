select 
    sl.dbt_scd_id as listing_sk,
    sl.listing_id,
    sl.apartment_id,
    sl.monthly_price,
    sl.deposit as deposit_amount,
    sl.status,
    sl.created_at as published_at,
    sl.closed_at,
    sl.dbt_valid_from as valid_from,
    coalesce(sl.dbt_valid_to, timestamp '9999-12-31') as valid_to,
    case 
        when sl.dbt_valid_to is null then true
        else false
    end as is_current
from {{ ref('snap_listings') }} sl