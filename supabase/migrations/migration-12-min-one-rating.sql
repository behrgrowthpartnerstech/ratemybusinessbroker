-- THE BROKER INDEX — migration 12 (applied 2026-11-29 via SQL editor)
-- Reviews need at least ONE of the six parameter ratings (was four, originally six).
-- validate_review() already has "if n = 0 then raise exception 'rate at least one parameter'"; this drops the four-rule.
do $$
declare d text;
begin
  select pg_get_functiondef('public.validate_review'::regproc) into d;
  if position('if n < 4 then raise exception ''rate at least four of the six parameters''; end if;' in d) = 0 then
    raise notice 'already applied'; return;
  end if;
  d := replace(d, 'if n < 4 then raise exception ''rate at least four of the six parameters''; end if;', '');
  execute d;
end $$;
