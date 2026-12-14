{{ config(
    materialized='incremental',
    unique_key='payment_id',
    incremental_strategy='delete+insert'
) }}

select
    p.payment_id,
    c.apartment_id,
    c.owner_id,
    c.tenant_id,
    d.date_id,
    p.contract_id,
    p.payment_type,
    p.status,
    p.amount,
    p.updated_at,
    case
        when p.paid_at is not null then greatest(p.paid_at::date - p.due_date, 0)
        when p.due_date < current_date then current_date - p.due_date
        else 0
    end as overdue_days,
    case 
        when p.status='overdue' or p.paid_at::date > p.due_date then 1
        else 0
    end as is_overdue
from {{ ref('stg_payments') }} p
left join {{ ref('fct_contracts') }} c
    on p.contract_id = c.contract_id
left join {{ ref('dim_date') }} d
    on coalesce(p.paid_at::date, p.due_date) = d.full_date

{% if is_incremental() %}
    where p.updated_at >= (
        select coalesce(max(updated_at), timestamp '1900-01-01') - interval '2 days'
        from {{ this }}
    )
{% endif %}