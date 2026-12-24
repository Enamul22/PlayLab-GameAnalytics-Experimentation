select 'duplicate player day' reason from {{ ref('player_day') }} group by player_id,day having count(*)<>1
union all
select 'lost assignment' from raw.assignments a left join {{ ref('experiment_player') }} b using(player_id) where b.player_id is null
union all
select 'invalid playtime' from {{ ref('player_day') }} where measured_seconds<0 or unmeasured_sessions>sessions
union all
select 'assignment not first entry' from raw.assignments a join raw.players p using(player_id) where a.assigned_at<>p.installed_at
union all
select 'event timestamp' from {{ ref('stg_events') }} e join raw.players p using(player_id) where e.event_at<p.installed_at or e.ingested_at<e.event_at
union all
select 'invalid duration' from {{ ref('stg_events') }} where duration_seconds<0 or duration_seconds>1800
union all
select 'player day future' from {{ ref('player_day') }} where day>cast('{{ var("cutoff") }}' as date)
union all
select 'missing assignment' from raw.players p left join raw.assignments a using(player_id) where a.player_id is null
union all
select 'unknown experiment' from raw.assignments where experiment_id not in ('PL-01','PL-02','PL-03')
union all
select 'duplicate assignment' from raw.assignments group by player_id having count(*)<>1
union all
select 'source country' from raw.players where country not in ('Finland','Sweden','Germany','Canada') or platform not in ('Android','iOS') or device not in ('Low','Mid','High')
union all
select 'duration timestamp mismatch' from {{ ref('stg_events') }} e
join (select session_id,min(event_at) started from {{ ref('stg_events') }} where event_name='session_start' group by 1) s using(session_id)
where e.event_name in ('session_end','crash') and e.duration_seconds is not null
and abs(date_diff('millisecond',s.started,e.event_at)/1000.0-e.duration_seconds)>1
