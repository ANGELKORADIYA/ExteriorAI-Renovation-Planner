-- Optional Supabase Free Tier Table for Cross-Device Project Persistence
-- Run once in Supabase SQL Editor if you want cloud save/share links (/project/{id})

create table if not exists public.renovation_projects (
  id text primary key,
  updated_at bigint not null,
  data jsonb not null
);

alter table public.renovation_projects enable row level security;

-- Public prototype policy (anonymous project links via unguessable UUID)
create policy "Allow anonymous read/write prototype projects"
  on public.renovation_projects
  for all
  using (true)
  with check (true);
