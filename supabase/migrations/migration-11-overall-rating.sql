-- THE BROKER INDEX — migration 11 (applied 2026-11-29 via SQL editor)
-- One required OVERALL rating (1-5) per new review; the six parameter ratings are optional.
-- Scores use overall when present, else the average of whatever parameters were rated.
alter table public.reviews add column if not exists overall smallint;
alter table public.reviews drop constraint if exists reviews_overall_chk;
alter table public.reviews add constraint reviews_overall_chk check (overall is null or overall between 1 and 5);
do $$
declare d text;
begin
  select pg_get_functiondef('public.validate_review'::regproc) into d;
  if position('an overall rating is required' in d) > 0 then raise notice 'already applied'; return; end if;
  d := replace(d, 'if n = 0 then raise exception ''rate at least one parameter''; end if;',
                  'if n = 0 and new.overall is null then raise exception ''give an overall rating''; end if;');
  d := replace(d, 'if n < 4 then raise exception ''rate at least four of the six parameters''; end if;',
                  'if new.overall is null then raise exception ''an overall rating is required''; end if;');
  execute d;
end $$;
