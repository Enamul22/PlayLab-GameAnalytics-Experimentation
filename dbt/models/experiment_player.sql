with event_windows as (
 select a.player_id,
  min(e.event_at) filter(where e.event_name='tutorial_start' and e.event_at>=a.assigned_at and e.event_at<a.assigned_at+interval '24 hours') tutorial_started,
  min(e.event_at) filter(where e.event_name='tutorial_complete' and e.event_at>=a.assigned_at and e.event_at<a.assigned_at+interval '24 hours') tutorial_completed,
  min(e.event_at) filter(where e.event_name='level_complete' and e.level=1 and e.event_at>=a.assigned_at and e.event_at<a.assigned_at+interval '24 hours') first_level
 from raw.assignments a left join {{ ref('stg_events') }} e using(player_id) group by a.player_id
), outcomes as (
 select a.player_id,
  bool_or(d.active and d.day=cast(a.assigned_at as date)+1) d1,
  bool_or(d.active and d.day=cast(a.assigned_at as date)+7) d7,
  bool_or(d.crashed and d.day between cast(a.assigned_at as date) and cast(a.assigned_at as date)+7) crash,
  coalesce(sum(d.measured_seconds) filter(where d.day<cast(a.assigned_at as date)+7),0) playtime_seconds,
  coalesce(sum(d.unmeasured_sessions) filter(where d.day<cast(a.assigned_at as date)+7),0) unmeasured_sessions,
  count(*) filter(where d.day<=cast(a.assigned_at as date)+7 and d.source_complete) complete_days,
  count(*) filter(where d.day<cast(a.assigned_at as date)+7 and d.source_complete)=7 complete_playtime,
  count(*) filter(where d.day<=cast(a.assigned_at as date)+1 and d.source_complete)=2 complete_tutorial,
  bool_or(d.day=cast(a.assigned_at as date)+1 and d.source_complete) complete_d1
 from raw.assignments a left join {{ ref('player_day') }} d using(player_id) group by a.player_id
)
select a.*,cast(a.assigned_at as date) cohort,
 cast(a.assigned_at as date)+8+interval '48 hours' <= cast('{{ var("cutoff") }}' as timestamp) mature,
 complete_days=8 complete,
 (cast(a.assigned_at as date)+2+interval '48 hours'<=cast('{{ var("cutoff") }}' as timestamp) and complete_d1) ready_d1,
 (a.assigned_at+interval '72 hours'<=cast('{{ var("cutoff") }}' as timestamp) and complete_tutorial) ready_tutorial,
 (cast(a.assigned_at as date)+7+interval '48 hours'<=cast('{{ var("cutoff") }}' as timestamp) and complete_playtime) ready_playtime,coalesce(o.d1,false) d1,coalesce(o.d7,false) d7,
 coalesce(o.crash,false) crash,
 coalesce(w.tutorial_started>=a.assigned_at,false) tutorial_started,
 coalesce(w.tutorial_completed>=w.tutorial_started,false) tutorial,
 coalesce(w.first_level>=w.tutorial_completed and w.tutorial_completed>=w.tutorial_started,false) first_level,
 o.playtime_seconds,o.unmeasured_sessions
from raw.assignments a left join event_windows w using(player_id)
left join outcomes o using(player_id)
