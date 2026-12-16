![demo](assets/demo.gif)

# ARA 758 — Versionador de APIs

<img src="assets/logo.svg" width="120" alt="logo: garrafas v1 e v2 na prateleira">

> **Mudanças sem quebrar consumidores.** Um almoxarifado de versões: cada safra
> da sua API é uma garrafa rotulada na prateleira, e o almoxarife confere
> garrafa por garrafa o que quebra, o que é compatível e qual bump carimbar.

Local e privado: roda só em `127.0.0.1:7580`, Python stdlib puro, zero
dependências, sem rede externa, sem CDN, sem telemetria. Suas specs nunca
saem da máquina.

## O que faz

Compara duas specs de API (JSON) e classifica **cada mudança**:

| Categoria | Exemplos |
|---|---|
| **QUEBRA** (breaking) | rota/método removido, parâmetro obrigatório novo ou que virou obrigatório, tipo de parâmetro/campo mudou, campo de resposta removido, status removido, parâmetro removido |
| **OK** (compatível) | rota/método novo, parâmetro opcional novo, parâmetro que deixou de ser obrigatório, campo de resposta novo, status novo |
| **AJUSTE** | descrição atualizada, operação marcada como depreciada |

A partir da classificação, sugere o **bump semver** — quebra → `major`,
novidade compatível → `minor`, só ajuste → `patch` (em `0.x`, quebra sobe o
`minor`, como manda o semver) —, um índice de compatibilidade (100 menos 12
por quebra) e gera o **changelog em Markdown** agrupado, pronto para colar
na release.

Aceita o formato próprio abaixo e também o subconjunto OpenAPI com `paths`
(`parameters`, `responses` com `schema.properties`, `info.version`).

```json
{"nome": "loja", "versao": "1.4.2",
  "rotas": {"/pedidos": {"get": {
    "descricao": "Lista pedidos",
    "parametros": [{"nome": "limite", "tipo": "integer", "obrigatorio": false}],
    "resposta": {"campos": {"id": "integer", "total": "number"}},
    "status": [200]}}}}
```

## Demo (saída real)

A demo compara a API fictícia da loja: declarada como `1.5.0`, mas com 5
quebras escondidas — o carimbo correto é **major → 2.0.0**.

```console
$ ./bin/ara758 demo
ARA 758 — Versionador de APIs · loja
Contrato 1.4.2 → declarado 1.5.0 · bump sugerido: major → 2.0.0
Breaking: 5 · Compatíveis: 5 · Ajustes: 1 · compatibilidade 40%
Veredito: QUEBRA consumidores — suba o major e avise antes

[QUEBRA  ] GET /pedidos: campo de resposta 'cupom' (string) removido
[QUEBRA  ] POST /pedidos: parâmetro obrigatório novo 'idempotencia' (string) — quem não enviar quebra
[QUEBRA  ] POST /pedidos: parâmetro 'cliente_id' mudou de integer para string
[QUEBRA  ] DELETE /pedidos/{id} removido
[QUEBRA  ] Rota /relatorio-legado removida por inteiro
[OK      ] Rota nova /cupons (GET)
[OK      ] GET /pedidos: campo de resposta novo 'moeda' (string)
[OK      ] GET /pedidos: parâmetro opcional novo 'cursor' (string)
[OK      ] POST /pedidos: status novo 409
[OK      ] GET /pedidos/{id}: campo de resposta novo 'itens' (array)
[AJUSTE  ] GET /pedidos: descrição atualizada

Changelog gerado:

## 2.0.0 — loja

### ⚠ Quebras (breaking)

- GET /pedidos: campo de resposta 'cupom' (string) removido
- POST /pedidos: parâmetro obrigatório novo 'idempotencia' (string) — quem não enviar quebra
- POST /pedidos: parâmetro 'cliente_id' mudou de integer para string
- DELETE /pedidos/{id} removido
- Rota /relatorio-legado removida por inteiro

### Novidades compatíveis

- Rota nova /cupons (GET)
- GET /pedidos: campo de resposta novo 'moeda' (string)
- GET /pedidos: parâmetro opcional novo 'cursor' (string)
- POST /pedidos: status novo 409
- GET /pedidos/{id}: campo de resposta novo 'itens' (array)

### Ajustes

- GET /pedidos: descrição atualizada

_Bump sugerido: **major** (1.4.2 → 2.0.0)._
```

![print do almoxarifado](assets/print.png)

![gráfico da prateleira](assets/grafico.svg)

## Como rodar

```bash
./bin/ara758 demo                                      # conferência de exemplo
./bin/ara758 comparar exemplo/antiga.json exemplo/nova.json
./bin/ara758 comparar exemplo/antiga.json exemplo/nova.json --json
./bin/ara758 grafico assets/grafico.svg                # SVG determinístico
./bin/ara758 serve                                     # http://127.0.0.1:7580
./bin/ara758 --version
make check                                             # testes + gráfico + exemplo
```

Na página web, as fichas das duas safras já vêm preenchidas com a demo:
edite os JSONs e aperte **CONFERIR O ESTOQUE**.

## API JSON

| Rota | Resposta |
|---|---|
| `GET /api/health` | `{"ok": true, "agente": "ara758", "porta": 7580}` |
| `GET /api/demo` | relatório completo da demo |
| `POST /api/comparar` | corpo `{"antiga": {...}, "nova": {...}}` → relatório com `mudancas`, `contagens`, `bump_sugerido`, `versao_sugerida`, `compatibilidade_pct` e `changelog` |

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Cobrem o núcleo (cada regra de classificação, bump major/minor/patch/0.x,
changelog, OpenAPI `paths`, spec inválida), determinismo da demo e do
gráfico, CLI e o servidor (health, demo, POST, página, erros 400/404).

## Privacidade

Tudo local: servidor só em `127.0.0.1`, nenhum dado enviado para fora,
nenhuma dependência além da biblioteca padrão do Python 3.

## Licença

MIT © 2026 allyxzs — veja [LICENSE](LICENSE).
