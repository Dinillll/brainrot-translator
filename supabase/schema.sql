-- Brainrot Translator: where visitors' slang suggestions are stored.
-- Paste this into Supabase: your project > SQL Editor > New query > Run.

create table if not exists public.suggestions (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  term text not null check (char_length(term) between 1 and 60),
  meaning text not null check (char_length(meaning) between 1 and 200),
  example text check (char_length(example) <= 300),
  bot_said text check (char_length(bot_said) <= 400),
  better text check (char_length(better) <= 400),
  status text not null default 'pending' check (status in ('pending', 'approved', 'rejected'))
);

-- Visitors use the public "anon" key, so lock the table down: they can add a pending
-- suggestion and nothing else. They can't read, change or delete anything.
alter table public.suggestions enable row level security;

drop policy if exists "visitors can suggest" on public.suggestions;
create policy "visitors can suggest" on public.suggestions
  for insert to anon
  with check (status = 'pending');

-- You review suggestions in the Supabase table editor, or with
-- `python -m brainrot suggestions` using your secret service key (never put that key in the page).
