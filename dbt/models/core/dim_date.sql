with dates as (
    select
        generate_series('2018-01-01'::date, '2027-12-31'::date, '1 day'::interval)::date as full_date
)

select
    to_char(full_date, 'YYYYMMDD')::int as date_id,
    full_date,
    extract(year from full_date)::int as year,
    extract(quarter from full_date)::int as quarter,
    extract(month from full_date)::int as month,
    to_char(full_date, 'FMMonth') as month_name,
    extract(isodow from full_date)::int as day_of_week,
    case 
        when extract(isodow from full_date) in (6, 7) then true
        else false
    end as is_weekend
from dates