create table if not exists public.cafe_playlists(user_id text not null,name text not null,query text not null,primary key(user_id,name,query));
create table if not exists public.cafe_status(guild_id text primary key, title text, artist text, artwork text, paused boolean, volume integer, queue jsonb, updated_at timestamptz default now());
create table if not exists public.cafe_commands(id bigint generated always as identity primary key,guild_id text not null, action text not null, value integer, created_at timestamptz default now());
alter table public.cafe_playlists enable row level security;
alter table public.cafe_status enable row level security;
alter table public.cafe_commands enable row level security;
revoke all on public.cafe_playlists,public.cafe_status,public.cafe_commands from anon,authenticated;
