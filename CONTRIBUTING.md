# Contribuindo com o GeoLume

Obrigado pelo interesse em contribuir.

## Antes de começar

1. Leia `AGENTS.md` e a documentação relevante.
2. Não inclua senhas, tokens, arquivos `.env.local` ou dados de clientes.
3. Preserve fixtures, jobs e resultados existentes.
4. Não altere contratos de API, formatos de PDF ou autenticação sem atualizar os testes e a documentação correspondente.

## Branches e preservação do trabalho

Estas regras seguem o `AGENTS.md`; se houver diferença, vale o `AGENTS.md`.

- Trabalhe somente na branch `main`. Não crie nem troque de branch, worktree ou PR.
- Preserve todas as alterações locais, rastreadas e não rastreadas. Não use reset, stash, limpeza ou remoção de arquivos para resolver conflitos sem autorização.
- Não faça stage, commit, push, deploy ou publicação sem autorização explícita do responsável pelo projeto para aquela ação.
- Não altere arquivos do frontend nem interfira no trabalho da equipe de frontend sem coordenação e autorização explícitas.
- Não execute `git pull` ou comandos que possam sobrescrever ou misturar trabalho remoto sem autorização explícita.

## Ambiente local

O ambiente de desenvolvimento usa Docker Compose:

```powershell
docker compose up -d api redis celery postgis
Invoke-RestMethod http://localhost:8000/health
```

Para o worker:

```powershell
docker compose build worker
docker compose run --rm worker
```

## Testes web

Com Node 24, Chrome e o stack local em execução:

```powershell
cd tests-web
npm run test:unit
npm run test:e2e
```

## Ao apresentar uma mudança

- Explique o problema e a solução;
- Liste os testes executados;
- Inclua capturas ou artefatos quando houver mudança visual ou de PDF;
- Mantenha o escopo pequeno;
- Atualize a documentação relevante quando houver mudança de contrato ou decisão do projeto.
