-- Run this in Supabase SQL Editor.
-- Keep RLS enabled and do not add anon/authenticated policies for these tables.
-- The Python backend uses the Supabase secret key from a trusted server-side environment only.

create extension if not exists pgcrypto;

create table if not exists public.opportunities (
    id uuid primary key default gen_random_uuid(),
    title text not null,
    organizer text not null default 'Unknown',
    category text not null,
    summary text not null default '',
    payout_text text not null,
    payout_kind text not null,
    payout_scope text not null default 'unknown',
    deadline date null,
    rolling_applications boolean not null default false,
    professionals_eligible boolean not null default false,
    india_eligible boolean not null default false,
    remote_mode text not null default 'unknown',
    event_location text not null default 'unknown',
    worldwide_remote boolean not null default false,
    source_url text not null,
    application_url text not null,
    canonical_url text not null unique,
    fit_score integer not null default 50 check (fit_score between 0 and 100),
    fit_tags text[] not null default '{}',
    evidence jsonb not null default '{}'::jsonb,
    verification_status text not null default 'verified',
    created_at timestamptz not null default now(),
    sent_at timestamptz null
);

create index if not exists opportunities_unsent_idx
    on public.opportunities (fit_score desc, created_at desc)
    where sent_at is null;

create index if not exists opportunities_category_idx
    on public.opportunities (category, created_at desc);

create table if not exists public.notification_runs (
    run_key text primary key,
    status text not null check (status in ('running', 'completed', 'failed')),
    started_at timestamptz not null default now(),
    completed_at timestamptz null,
    sent_count integer not null default 0,
    message_sids jsonb not null default '[]'::jsonb,
    error text null
);

create table if not exists public.subscribers (
    phone_number text primary key,
    opted_in boolean not null default false,
    opted_in_at timestamptz null,
    opted_out_at timestamptz null,
    updated_at timestamptz not null default now(),
    constraint whatsapp_e164_format check (phone_number like 'whatsapp:+%')
);

create or replace function public.set_subscriber_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists subscribers_updated_at on public.subscribers;
create trigger subscribers_updated_at
before update on public.subscribers
for each row execute function public.set_subscriber_updated_at();

alter table public.opportunities enable row level security;
alter table public.notification_runs enable row level security;
alter table public.subscribers enable row level security;

grant select, insert, update, delete on public.opportunities to service_role;
grant select, insert, update, delete on public.notification_runs to service_role;
grant select, insert, update, delete on public.subscribers to service_role;

-- No anon/authenticated policies are created. The backend secret key bypasses RLS;
-- never expose that key in a browser, mobile app, or public repository.
