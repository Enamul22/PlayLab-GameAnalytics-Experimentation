{{ config(materialized='incremental', unique_key=['player_id','day'], incremental_strategy='delete+insert') }}
with calendar as (
    select p.player_id, cast(t.day as date) as day, p.country, p.platform, p.device,
           p.game_version, p.installed_at
    from raw.players p,
    lateral generate_series(cast(p.installed_at as date),
      least(cast(p.installed_at as date)+14,cast('{{ var("cutoff") }}' as date)),interval '1 day') t(day)
    {% if is_incremental() %}
    where exists(select 1 from raw.changed_days x where x.player_id=p.player_id and x.day=cast(t.day as date))
    {% endif %}
), events as (
    select e.* from {{ ref('stg_events') }} e
    join calendar c on e.player_id=c.player_id and cast(e.event_at as date)=c.day
), sessions as (
    select player_id,session_id,cast(min(event_at) filter(where event_name='session_start') as date) as day,
           min(event_at) filter(where event_name='session_start') started,
           min(event_at) filter(where event_name in ('session_end','crash')) ended,
           arg_min(duration_seconds,event_at) filter(where event_name in ('session_end','crash')) duration
    from events where session_id is not null group by 1,2
), time as (
    select player_id,day,count(*) filter(where started is not null) sessions,
           sum(duration) filter(where started is not null) measured_seconds,
           count(*) filter(where started is not null and (ended is null or duration is null)) unmeasured_sessions
    from sessions group by 1,2
), activity as (
    select player_id,cast(event_at as date) as day,
       bool_or(event_name in ('session_start','tutorial_start','tutorial_complete','level_start','level_complete','reward_claim')) active,
       bool_or(event_name='crash') crashed,
       count(*) filter(where event_name='level_complete') levels
    from events group by 1,2
)
select c.*,coalesce(a.active,false) active,coalesce(a.crashed,false) crashed,
       coalesce(a.levels,0) levels,coalesce(t.sessions,0) sessions,
       coalesce(t.measured_seconds,0) measured_seconds,
       coalesce(t.unmeasured_sessions,0) unmeasured_sessions,
       coalesce(v.complete,false) source_complete
from calendar c
left join activity a using(player_id,day)
left join time t using(player_id,day)
left join raw.coverage v on c.day=v.day
