select 
    c.contract_id,
    c.status,
    d.full_date as start_date,
    date_trunc('month', d.full_date)::date as contract_month,
    a.city,
    a.rooms,
    a.area_sqm,
    a.avg_rating,
    u.age_group,
    c.monthly_rent,
    c.listing_price,
    c.discount_amount,
    c.deposit_amount,
    c.days_to_rent,
    round(c.monthly_rent / nullif(a.area_sqm, 0), 2) as price_per_sqm
from {{ ref("fct_contracts") }} c
left join {{ ref('dim_apartments') }} a 
    on c.apartment_id = a.apartment_id
left join {{ ref('dim_users') }} u
    on u.user_id = c.tenant_id
left join {{ ref('dim_date') }} d
    on c.start_date_id = d.date_id
