select 
    c.contract_id,
    a.apartment_id,
    l.listing_sk,
    a.owner_id,
    c.tenant_id,
    d.date_id as start_date_id,
    c.status,
    c.monthly_rent,
    l.monthly_price as listing_price,
    c.deposit as deposit_amount,
    (l.monthly_price - c.monthly_rent) as discount_amount,
    (c.start_date - l.published_at::date) as days_to_rent
from {{ ref("stg_contracts") }} c
left join {{ ref('dim_listings') }} l
    on c.listing_id = l.listing_id
    and c.created_at >= l.valid_from
    and c.created_at < l.valid_to
left join {{ ref('dim_apartments') }} a
    on l.apartment_id = a.apartment_id
left join {{ ref('dim_date') }} d 
    on c.start_date = d.full_date