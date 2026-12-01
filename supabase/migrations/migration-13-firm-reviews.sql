-- ============================================================================
-- THE BROKER INDEX — migration 13: brokerage (firm) reviews
-- Paste into Supabase → SQL Editor → New query → Run. Safe to re-run.
--
-- Members can now rate a brokerage directly (Transworld, Sunbelt, a local firm),
-- separately from rating the individual broker they worked with.
--   * firm_reviews: one review per member per firm, five firm-level parameters
--   * firms are identified by the slug of their generated page
--     ("transworld-business-advisors" → /transworld-business-advisors-reviews.html)
--
-- SCORE FIREWALL: firm reviews never touch a broker's score, and broker reviews
-- are unchanged. A firm's "from its brokers" rating is computed in the browser
-- from the existing broker scores.
-- ============================================================================

create table if not exists public.firm_reviews (
  id          uuid primary key default gen_random_uuid(),
  firm_slug   text not null,
  firm_name   text not null default '',
  office      text not null default '',          -- optional: which office / location
  author_id   uuid not null default auth.uid() references public.profiles(id) on delete cascade,
  side        text not null default '',
  ratings     jsonb not null default '{}'::jsonb,
  stage       text not null default '',
  industry    text not null default '',
  deal_size   text not null default '',
  text        text not null default '',
  status      text not null default 'pending' check (status in ('published','pending','removed','rejected')),
  mod_note    text not null default '',
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (firm_slug, author_id)
);
create index if not exists firm_reviews_firm on public.firm_reviews (firm_slug) where status = 'published';
create index if not exists firm_reviews_pending on public.firm_reviews (created_at) where status = 'pending';

create or replace function public.validate_firm_review()
returns trigger language plpgsql as $$
declare k text; v numeric; n int := 0;
begin
  if new.firm_slug !~ '^[a-z0-9][a-z0-9-]{1,90}$' then raise exception 'unknown brokerage'; end if;
  if jsonb_typeof(new.ratings) is distinct from 'object' then raise exception 'ratings must be an object'; end if;
  for k, v in select key, (value)::numeric from jsonb_each_text(new.ratings) loop
    if k not in ('fees','marketing','support','accountability','recommend') then
      raise exception 'unknown rating key %', k;
    end if;
    if v < 1 or v > 5 or v <> round(v) then raise exception 'rating % out of range', k; end if;
    n := n + 1;
  end loop;
  if n = 0 then raise exception 'rate at least one parameter'; end if;
  if new.side not in ('buyer','seller') then raise exception 'choose buyer or seller'; end if;
  if length(trim(new.stage)) = 0 then raise exception 'deal stage is required'; end if;
  if length(trim(new.text)) < 40 then raise exception 'tell us about your experience (at least 40 characters)'; end if;
  if length(new.text) > 1500 or length(new.firm_name) > 100 or length(new.office) > 80 or length(new.stage) > 40
     or length(new.industry) > 60 or length(new.deal_size) > 30 or length(new.mod_note) > 500 then
    raise exception 'text too long';
  end if;
  -- members can't move their review to another firm or author after the fact
  if tg_op = 'UPDATE' and not public.is_admin()
     and (new.firm_slug is distinct from old.firm_slug or new.author_id is distinct from old.author_id) then
    raise exception 'cannot change the brokerage or author of a review';
  end if;
  new.updated_at := now();
  return new;
end $$;
drop trigger if exists firm_reviews_validate on public.firm_reviews;
create trigger firm_reviews_validate before insert or update on public.firm_reviews
  for each row execute function public.validate_firm_review();

alter table public.firm_reviews enable row level security;
drop policy if exists firm_reviews_read   on public.firm_reviews;
drop policy if exists firm_reviews_insert on public.firm_reviews;
drop policy if exists firm_reviews_update on public.firm_reviews;
drop policy if exists firm_reviews_delete on public.firm_reviews;
create policy firm_reviews_read on public.firm_reviews for select
  using (status = 'published' or author_id = auth.uid() or public.is_admin());
create policy firm_reviews_insert on public.firm_reviews for insert
  with check (author_id = auth.uid() and status in ('published','pending'));
create policy firm_reviews_update on public.firm_reviews for update
  using (author_id = auth.uid() or public.is_admin())
  with check ((author_id = auth.uid() and status in ('published','pending')) or public.is_admin());
create policy firm_reviews_delete on public.firm_reviews for delete
  using (author_id = auth.uid() or public.is_admin());

grant select on public.firm_reviews to anon, authenticated;
grant insert, update, delete on public.firm_reviews to authenticated;
