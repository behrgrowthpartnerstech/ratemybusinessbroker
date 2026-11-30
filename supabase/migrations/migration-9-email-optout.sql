-- Migration 9: email opt-out (unsubscribe) for non-transactional emails
-- One row per address we've sent a welcome/marketing-type email to.
-- token goes in the unsubscribe link; unsubscribed_at set = never email again.
-- Only Edge Functions (service role) touch this table.

create table if not exists public.email_prefs (
  email           text primary key,
  token           uuid not null unique default gen_random_uuid(),
  unsubscribed_at timestamptz,
  created_at      timestamptz not null default now()
);

alter table public.email_prefs enable row level security;
revoke all on public.email_prefs from anon, authenticated;
grant all on public.email_prefs to service_role;
