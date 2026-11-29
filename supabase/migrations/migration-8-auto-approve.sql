-- ============================================================================
-- THE BROKER INDEX — migration 8: safe automatic claim approval
-- Paste into Supabase → SQL Editor → New query → Run. Safe to re-run.
--
-- Fixes: the earlier auto_approve_claim() tripped guard_broker_owner_update(),
-- so a qualifying claim raised "only an admin can change ownership" and the
-- whole claim insert failed. System code (security definer functions, running
-- as the table owner) is now allowed through the guard; end users still aren't.
--
-- A claim is auto-approved only when ALL of these hold:
--   1. the claimant's sign-in email is confirmed (proves inbox control)
--   2. it is not a free-mail address (gmail, yahoo, outlook, ...)
--   3. its domain matches the broker's website domain (or a subdomain of it)
--   4. the part before @ contains the broker's last name (letters only)
--   5. the broker page is not already claimed
-- Anything else stays 'pending' for an admin, exactly as before.
-- ============================================================================

create or replace function public.guard_broker_owner_update()
returns trigger language plpgsql as $$
begin
  -- current_user is 'authenticated'/'anon' for direct user writes; inside a
  -- security definer function (claim approval) it is the owner role.
  if auth.uid() is not null and not public.is_admin() and current_user in ('authenticated','anon') then
    if new.claimed_by is distinct from old.claimed_by or new.rank_pin is distinct from old.rank_pin
       or new.slug is distinct from old.slug or new.source is distinct from old.source
       or new.id is distinct from old.id or new.created_at is distinct from old.created_at then
      raise exception 'only an admin can change ownership, slug, rank pin or source';
    end if;
    if length(new.name) < 2 or length(new.name) > 80 or length(new.firm) > 80 or length(new.city) > 60
       or length(new.state) > 2 or length(new.specialty) > 200 or length(new.bio) > 1200
       or length(new.website) > 200 or length(new.linkedin) > 200 or length(new.photo) > 300
       or length(new.logo) > 300 or length(new.phone) > 30 then
      raise exception 'field too long';
    end if;
    if new.website <> '' and new.website !~* '^https?://' then raise exception 'website must start with http(s)://'; end if;
    if new.linkedin <> '' and new.linkedin !~* '^https?://' then raise exception 'LinkedIn must start with http(s)://'; end if;
  end if;
  return new;
end $$;

create or replace function public.broker_last_name(full_name text)
returns text language sql immutable as $$
  -- last word that isn't a suffix, letters only, lowercase
  select coalesce((
    select regexp_replace(lower(w), '[^a-z]', '', 'g')
    from unnest(regexp_split_to_array(trim(coalesce(full_name,'')), '\s+')) with ordinality as t(w, i)
    where regexp_replace(lower(w), '[^a-z]', '', 'g') not in ('jr','sr','ii','iii','iv','cbi','mba','cpa','cfa','mami','')
    order by i desc limit 1), '')
$$;

create or replace function public.auto_approve_claim()
returns trigger language plpgsql security definer set search_path = public as $$
declare
  auth_email text; confirmed timestamptz; site text; dom text; local text;
  b_name text; b_owner uuid; last text;
begin
  select lower(coalesce(u.email,'')), u.email_confirmed_at into auth_email, confirmed
    from auth.users u where u.id = new.user_id;
  select lower(coalesce(b.website,'')), b.name, b.claimed_by into site, b_name, b_owner
    from public.brokers b where b.id = new.broker_id;

  if confirmed is null or b_owner is not null then return null; end if;

  site  := split_part(regexp_replace(site, '^https?://(www\.)?', '', 'i'), '/', 1);
  dom   := split_part(auth_email, '@', 2);
  local := regexp_replace(split_part(auth_email, '@', 1), '[^a-z]', '', 'g');
  last  := public.broker_last_name(b_name);

  if dom in ('gmail.com','googlemail.com','yahoo.com','outlook.com','hotmail.com','aol.com','icloud.com',
             'me.com','proton.me','protonmail.com','msn.com','live.com','comcast.net','att.net','verizon.net') then
    return null;
  end if;

  if dom <> '' and site <> '' and length(last) >= 3
     and (site = dom or site like '%.' || dom or dom like '%.' || site)
     and position(last in local) > 0 then
    update public.broker_claims set status = 'approved' where id = new.id and status = 'pending';
    -- broker_claims_apply then sets brokers.claimed_by and notifies the owner
  end if;
  return null;
end $$;

drop trigger if exists broker_claims_autoapprove on public.broker_claims;
create trigger broker_claims_autoapprove after insert on public.broker_claims
  for each row execute function public.auto_approve_claim();
