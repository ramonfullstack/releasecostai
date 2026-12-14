# Prompt de continuidade — ReleaseCost AI

Cole o conteúdo abaixo em uma sessão nova (Claude Code / Copilot) aberta no repositório.

---

## Tarefa

Finalize o deploy do **ReleaseCost AI** (Vercel + API + worker) e feche os gaps P0 do
`docs/findings-gaps.md`, sem quebrar o que já está verificado.

Repositório: `ramonfullstack/releasecostai` (monorepo pnpm + uv). Branch `main`.
Leia antes de codar: `docs/findings-gaps.md`, `docs/plan-implementation.md`,
`docs/DEPLOYMENT.md`, `docs/TESTING.md`, `docs/SECURITY.md`.

Stack: Next.js 15 em `apps/web`; FastAPI em `apps/api`; worker Python em `apps/worker`;
Postgres 16 + pgvector com RLS (role non-superuser `releasecostai_app`); migrations em
`infra/db/migrations` aplicadas por `scripts/migrate.py`.

Estado verificado no último commit (`6b0b9d6`):
- API: 68 testes passando; worker: 18; web: 5; `ruff`, `tsc`, `next build` limpos.
- Persistência real + RLS para integrations, audit, outbox, investigations, costs, approvals,
  knowledge, usage, graph, workflow. Outbox relay e workflow durável com resume funcionam.
- Ainda mock/fixture: ingestão AWS (CSV), LLM (`MockProvider`), deploy externo.

## Bloqueador 1 — Vercel `NEXT_NO_VERSION` (resolva primeiro)

O deploy falhou no commit `7a1136e` com: “No Next.js version detected”.
Causa raiz: a Vercel lê o `package.json` da **Root Directory do projeto**, que hoje é a raiz do
monorepo; o `next` está em `apps/web/package.json`. `vercel.json` **não** define Root
Directory — isso é configuração do projeto na Vercel.

Faça:
1. Confirme que o commit atual inclui `apps/web/vercel.json` e o `vercel.json` da raiz
   (API-only, `framework: null`). O commit `6b0b9d6` já traz isso.
2. Peça ao usuário (ou faça, se tiver acesso) em **Project → Settings → General → Root
   Directory**: definir `apps/web`, salvar e redeployar. Alternativa CLI: criar/linkar um
   projeto a partir de `apps/web` e rodar `vercel --prod`.
3. Não mova o app Next para a raiz sem autorização explícita.
4. Critérios de aceite: build verde sem `NEXT_NO_VERSION`; `next build` aparece no log; `/` e
   `/dashboard` respondem 200; `apps/web/.next` gerado.

## Bloqueador 2 — dashboard precisa de API e de banco

- Suba a API pelo caminho testado: container `apps/api/Dockerfile` (verificado localmente) ou,
  experimentalmente, um projeto Vercel separado com Root Directory `.` (usa `api/index.py` +
  `requirements.txt`; rewrites no `vercel.json`). Se usar Vercel Python, valide antes de
  declarar pronto.
- Banco gerenciado com pgvector (Neon/Supabase/RDS). Rodar `python scripts/migrate.py`,
  criar a role `releasecostai_app` (migration `003_app_role.sql`) e usar **essa** role em
  `APP_DATABASE_URL` (sem isso o RLS é ignorado).
- Envs mínimas da API: `APP_ENV`, `DATABASE_URL`, `APP_DATABASE_URL`, `REPOSITORY_MODE=postgres`,
  `AUTH_MODE`, `OIDC_*`, `CORS_ALLOW_ORIGINS=https://<dominio-web>`.
- Env do web: `NEXT_PUBLIC_API_BASE_URL=https://<dominio-api>` (sem isso o browser chama
  `localhost:8000`).
- Critério de aceite: criar organização, ingerir custos via `POST /v1/costs/ingest` e ver os
  números no `/dashboard` a partir do navegador (CORS já implementado e testado em
  `apps/api/tests/test_cors.py`; `*` é proibido com `APP_ENV=production`).

## Bloqueador 3 — auth de browser em produção

`AUTH_MODE=header` é recusado quando `APP_ENV=production` (`apps/api/app/main.py`). O dashboard
envia `X-Tenant-Id`/`X-Role` (`apps/web/src/lib/api.ts`), o que não existe em produção.
Implemente login OIDC Authorization Code + PKCE no web e envie `Authorization: Bearer`, **ou**
um BFF que guarda a sessão no servidor. Não habilite header auth em produção.

## Backlog priorizado (depois dos bloqueadores)

Leia `docs/findings-gaps.md` (P0–P2). Ordem acordada:
1. G7 pooling de conexões Postgres + G9 paginação keyset.
2. G6 memberships como fonte de autorização (hoje o papel vem só do token/header).
3. G1 ingestão AWS real (CUR parquet/S3 + Athena) + G5 cofre de segredos por integração.
4. G2 provider LLM real com routing/fallback, custo/tokens, structured output e run da
   investigação disparado pela API (hoje `/run` é heurística e não chama o worker).
5. G4 worker em runtime real (ECS/Fly/Cloud Run) com smoke de staging.
6. G8 quotas/entitlements, G10 reports/recomendações persistidos, G11 embeddings reais +
   GraphRAG na recuperação, G12 consumers/SQS, G13 transporte MCP.
7. G14–G18: evals no CI, E2E/load, SAST/SCA/secret scan, OTel/SLO, LGPD/retenção.

## Regras de trabalho

- Não fabrique dados, credenciais, logs ou resultados de integração. Sem acesso, pare e peça.
- Toda afirmação sobre o código cita `arquivo:linha`; separe FATO de INFERÊNCIA.
- Novo slice = testes + lint + typecheck/build rodados, com output mostrado. “Pronto” só com
  evidência.
- Tabela nova exige RLS + teste de isolamento cross-tenant.
- Nada de segredo em commit. AWS em modo read-only. Mutações passam por approval gate.
- Commits convencionais, pequenos, com push em `main` ao final de cada slice.
- Não rode `terraform apply` nem crie recursos pagos sem confirmação.

## Perguntas a fazer antes de implementar

1. IdP alvo (Auth0/Entra/Keycloak)?
2. Provedor de LLM (OpenAI/Anthropic/Bedrock) e orçamento?
3. AWS: role única da plataforma ou role ARN por tenant? CUR via S3 ou Athena?
4. Banco gerenciado: Neon, Supabase ou RDS?
5. Runtime do worker: ECS Fargate, Fly.io ou Cloud Run?

## Definition of done

- Vercel: build verde com Root Directory `apps/web`; `/` e `/dashboard` 200.
- API pública com `/health` e `/v1/status` (`database.ok=true`), migrations aplicadas.
- Dashboard lê custos/investigações/knowledge de um tenant real no navegador.
- Auth de produção funcionando (OIDC) sem header dev.
- Suítes verdes (API, worker, web) e docs (`findings-progress`, `plan-implementation`,
  `DEPLOYMENT`) atualizados com a evidência do deploy.
