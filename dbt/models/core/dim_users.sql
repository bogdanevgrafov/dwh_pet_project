select 
    u.user_id,
    u.full_name,
    u.city,
    u.email,
    p.phone as primary_phone,
    u.birth_date,
    case
        when extract(year from age(current_date, u.birth_date)) between 0 and 17 then '0-17'
        when extract(year from age(current_date, u.birth_date)) between 18 and 25 then '18-25'
        when extract(year from age(current_date, u.birth_date)) between 26 and 35 then '26-35'
        when extract(year from age(current_date, u.birth_date)) between 36 and 50 then '36-50'
        when extract(year from age(current_date, u.birth_date)) > 50 then '50+'
        else 'Не указано'
    end as age_group,
    u.registration_address
from {{ ref('stg_users') }} u
left join {{ ref('stg_phones') }} p on p.user_id = u.user_id and p.is_primary = true