-- Bofrot's free shared brain: how much each install, network and everyone together used today.
-- Only counts. Nobody can read or change this table from outside, only the server's function.

create table if not exists public.bofrot_usage (
  day date not null default current_date,
  who text not null,            -- "i:<install id>", "n:<hashed network>" or "everyone"
  kind text not null,           -- "chat" or "speech"
  n integer not null default 0,
  primary key (day, who, kind)
);

alter table public.bofrot_usage enable row level security;   -- and no policies: closed to the public
revoke all on public.bofrot_usage from anon, authenticated;

create or replace function public.bofrot_take(p_who text, p_kind text, p_cap integer)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  used integer;
begin
  insert into public.bofrot_usage as u (day, who, kind, n)
  values (current_date, p_who, p_kind, 1)
  on conflict (day, who, kind) do update set n = u.n + 1
  returning u.n into used;
  if random() < 0.01 then
    delete from public.bofrot_usage where day < current_date - 2;   -- old counts aren't needed
  end if;
  return used <= p_cap;
end;
$$;

revoke execute on function public.bofrot_take(text, text, integer) from public, anon, authenticated;
grant execute on function public.bofrot_take(text, text, integer) to service_role;
