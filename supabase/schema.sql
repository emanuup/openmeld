-- Esquema de OpenForge AI para Supabase (PostgreSQL).
-- Estado: `projects` y `project_events` YA se usan si el backend tiene SUPABASE_URL y
-- SUPABASE_SERVICE_ROLE_KEY (ver backend/app/store.py). Las demás tablas son el diseño para normalizar
-- después; hoy esos datos viajan dentro de projects.documento.
-- Cómo aplicarlo: Supabase → SQL Editor → pegar este archivo → Run.
-- Las credenciales nunca se guardan en texto plano: van cifradas con Supabase Vault (vault.secrets)
-- y la tabla solo guarda el id del secreto.

create extension if not exists pgcrypto;

create table users (
  id uuid primary key default gen_random_uuid(),
  auth_id uuid unique references auth.users (id) on delete cascade,
  nombre text,
  creado timestamptz not null default now()
);

create table projects (
  id text primary key,                         -- aleatorio, también es la llave de acceso sin cuenta
  user_id uuid references users (id) on delete cascade,
  descripcion text not null,
  categoria text,
  modo text not null default 'comercial' check (modo in ('personal', 'comercial')),
  status text not null,                        -- trabajando | entrevista | esperando_aprobacion | listo | error
  error text,
  uso_tokens jsonb not null default '{}',
  documento jsonb,                             -- el proyecto completo tal como lo devuelve GET /api/projects/{id}
  creado timestamptz not null default now()
);

create table project_events (                   -- historial de lo que hizo cada agente
  id bigint generated always as identity primary key,
  project_id text not null references projects (id) on delete cascade,
  agente text not null,
  estado text not null,
  mensaje text not null,
  datos jsonb,
  creado timestamptz not null default now()
);

create table requirements (
  project_id text primary key references projects (id) on delete cascade,
  preguntas jsonb not null default '[]',
  respuestas jsonb not null default '{}',
  requisitos jsonb
);

create table repository_candidates (
  id bigint generated always as identity primary key,
  project_id text not null references projects (id) on delete cascade,
  repo text not null,
  licencia text,
  puntos int,
  excluido boolean not null default false,
  razon_exclusion text,
  ficha jsonb not null,                          -- criterios, riesgos, estrellas, constructor…
  elegido boolean not null default false,
  unique (project_id, repo)
);

create table builds (
  id bigint generated always as identity primary key,
  project_id text not null references projects (id) on delete cascade,
  repo text not null,
  cambios jsonb not null default '[]',           -- registro de modificaciones del Adaptador
  aislamiento text not null,
  vista_previa text,
  entrega_path text,
  creado timestamptz not null default now()
);

create table test_reports (
  id bigint generated always as identity primary key,
  build_id bigint not null references builds (id) on delete cascade,
  veredicto text not null check (veredicto in ('funciona', 'funciona_con_avisos', 'no_funciona')),
  resultados jsonb not null,                     -- una fila por herramienta: ok | aviso | fallo | omitida
  informe jsonb not null,
  creado timestamptz not null default now()
);

create table deployments (
  id bigint generated always as identity primary key,
  build_id bigint not null references builds (id) on delete cascade,
  proveedor text not null,                       -- vercel | render | netlify
  estado text not null,
  url text,
  creado timestamptz not null default now()
);

create table ai_connections (
  id bigint generated always as identity primary key,
  user_id uuid not null references users (id) on delete cascade,
  proveedor text not null,                       -- claude | openai | gemini
  secreto_id uuid not null,                      -- id en vault.secrets; nunca la clave
  modelo text,
  creado timestamptz not null default now(),
  unique (user_id, proveedor)
);

-- Seguridad: todo cerrado por defecto; el backend usa la service role.
alter table users enable row level security;
alter table projects enable row level security;
alter table project_events enable row level security;
alter table requirements enable row level security;
alter table repository_candidates enable row level security;
alter table builds enable row level security;
alter table test_reports enable row level security;
alter table deployments enable row level security;
alter table ai_connections enable row level security;
