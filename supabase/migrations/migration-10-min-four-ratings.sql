-- THE BROKER INDEX — migration 10 (applied 2026-11-29 via SQL editor)
-- New reviews need at least 4 of the 6 parameter ratings (was all 6), so a reviewer
-- can skip criteria they can't judge. Edits the live validate_review() text in place.
do $$
declare d text;
begin
  select pg_get_functiondef('public.validate_review'::regproc) into d;
  if position('if n < 6 then raise exception ''all six parameters are required''; end if;' in d) = 0 then
    raise notice 'already applied or rule changed; nothing to do'; return;
  end if;
  d := replace(d, 'if n < 6 then raise exception ''all six parameters are required''; end if;',
                  'if n < 4 then raise exception ''rate at least four of the six parameters''; end if;');
  execute d;
end $$;
