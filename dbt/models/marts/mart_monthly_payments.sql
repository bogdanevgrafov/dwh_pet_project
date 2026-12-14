select 
    coalesce(a.city, 'Не определено') as city,
    date_trunc('month', d.full_date)::date as payment_month,
    p.payment_type,
    p.status,    
    count(p.payment_id) as payments_count,
    sum(p.amount) as total_amount,
    sum(p.is_overdue) as overdue_count,
    round(sum(p.is_overdue)::numeric / nullif(count(p.payment_id), 0) * 100, 2) as overdue_rate_pct,
    coalesce(round(avg(case when p.overdue_days > 0 then p.overdue_days end), 1), 0) as avg_overdue_days
from {{ ref('fct_payments') }} p
left join {{ ref('dim_date') }} d 
    on p.date_id = d.date_id
left join {{ ref('dim_apartments') }} a
    on a.apartment_id = p.apartment_id
group by 1, 2, 3, 4
order by 1, 2, 3, 4