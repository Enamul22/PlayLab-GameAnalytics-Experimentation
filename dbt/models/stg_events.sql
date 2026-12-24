{{ config(materialized='view') }}
select * from raw.events
where ingested_at <= cast('{{ var("cutoff") }}' as timestamp)
