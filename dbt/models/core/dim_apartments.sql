with aps_rev as (
    select
        l.apartment_id, 
        round(avg(r.rating) filter(where r.rating is not null), 2) as avg_rating,
        count(r.review_id) as reviews_count 
    from {{ ref('stg_reviews') }} r
    left join {{ ref('stg_contracts') }} c on r.contract_id = c.contract_id
    left join {{ ref('stg_listing') }} l on c.listing_id = l.listing_id
    where r.author_id = c.tenant_id 
    group by l.apartment_id
)

select
    aps.apartment_id,
    aps.owner_id,
    aps.city,
    aps.address,
    aps.rooms_count as rooms,
    aps.area_sqm,
    ar.avg_rating,
    coalesce(ar.reviews_count, 0) as reviews_count
from {{ ref('stg_apartments') }} aps
left join aps_rev ar on ar.apartment_id = aps.apartment_id
