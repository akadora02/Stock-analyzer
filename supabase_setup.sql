create table if not exists public.scan_results (
 day text not null, code text not null, payload jsonb not null,
 primary key(day,code)
);
alter table public.scan_results enable row level security;
revoke all on public.scan_results from anon, authenticated;
