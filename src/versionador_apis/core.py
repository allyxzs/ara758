"""Núcleo do ARA 758 — diff de specs de API, classificação e bump semver.

Formato de spec aceito (JSON):
  {"nome": "loja", "versao": "1.4.2",
   "rotas": {"/pedidos": {"get": {
       "descricao": "...", "depreciado": false,
       "parametros": [{"nome": "limite", "tipo": "integer", "obrigatorio": false}],
       "resposta": {"campos": {"id": "integer", "total": "number"}},
       "status": [200]}}}}
Também aceita o subconjunto OpenAPI com "paths" (parameters/responses).
Tudo local e determinístico: mesma entrada, mesma saída, byte a byte.
"""
import copy
import re

METODOS = ("get", "post", "put", "patch", "delete", "head", "options")
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$")


def parse_semver(texto):
    m = SEMVER_RE.match(str(texto).strip().lstrip("v"))
    if not m:
        raise ValueError(f"versão semver inválida: {texto!r} (esperado X.Y.Z)")
    return tuple(int(m.group(i)) for i in (1, 2, 3))


def aplicar_bump(versao, bump):
    """Semver: breaking em 0.x sobe o minor (a API ainda não estabilizou)."""
    maior, menor, patch = parse_semver(versao)
    if bump == "major":
        return f"0.{menor + 1}.0" if maior == 0 else f"{maior + 1}.0.0"
    if bump == "minor":
        return f"{maior}.{menor + 1}.0"
    if bump == "patch":
        return f"{maior}.{menor}.{patch + 1}"
    return f"{maior}.{menor}.{patch}"


def _params(brutos):
    """Lista ou dict de parâmetros -> dict nome -> {tipo, obrigatorio}."""
    saida = {}
    if isinstance(brutos, dict):
        itens = [{"nome": k, **(v if isinstance(v, dict) else {"tipo": v})}
                 for k, v in brutos.items()]
    else:
        itens = brutos or []
    for p in itens:
        if not isinstance(p, dict) or "nome" not in p and "name" not in p:
            raise ValueError(f"parâmetro sem nome: {p!r}")
        nome = p.get("nome", p.get("name"))
        tipo = p.get("tipo") or (p.get("schema") or {}).get("type") or "string"
        saida[nome] = {"tipo": str(tipo),
                       "obrigatorio": bool(p.get("obrigatorio", p.get("required", False)))}
    return saida


def _campos(brutos):
    if isinstance(brutos, dict):
        return {k: str(v.get("type", "string") if isinstance(v, dict) else v)
                for k, v in brutos.items()}
    return {c["nome"]: str(c.get("tipo", "string")) for c in (brutos or [])}


def _operacao(bruta):
    bruta = bruta or {}
    resposta = bruta.get("resposta") or {}
    campos = _campos(resposta.get("campos") if isinstance(resposta, dict) else None)
    status = [int(s) for s in (bruta.get("status") or [])]
    # Subconjunto OpenAPI: responses {"200": {"content": {..: {"schema": {"properties": {..}}}}}}
    for codigo, resp in (bruta.get("responses") or {}).items():
        status.append(int(codigo))
        for midia in ((resp or {}).get("content") or {}).values():
            props = ((midia or {}).get("schema") or {}).get("properties") or {}
            campos.update(_campos(props))
    return {
        "descricao": str(bruta.get("descricao", bruta.get("summary", ""))),
        "depreciado": bool(bruta.get("depreciado", bruta.get("deprecated", False))),
        "parametros": _params(bruta.get("parametros", bruta.get("parameters"))),
        "campos": campos,
        "status": sorted(set(status)),
    }


def normalizar(spec):
    if not isinstance(spec, dict):
        raise ValueError("spec precisa ser um objeto JSON")
    rotas_brutas = spec.get("rotas") or spec.get("paths")
    if not isinstance(rotas_brutas, dict) or not rotas_brutas:
        raise ValueError("spec sem 'rotas' (ou 'paths' OpenAPI) — nada para comparar")
    versao = str(spec.get("versao") or (spec.get("info") or {}).get("version") or "0.1.0")
    parse_semver(versao)
    rotas = {}
    for caminho, metodos in rotas_brutas.items():
        if not isinstance(metodos, dict):
            raise ValueError(f"rota {caminho!r} precisa mapear métodos")
        rotas[str(caminho)] = {m.lower(): _operacao(op)
                               for m, op in metodos.items() if m.lower() in METODOS}
    return {"nome": str(spec.get("nome") or (spec.get("info") or {}).get("title") or "api"),
            "versao": versao, "rotas": rotas}


def _mudanca(lista, categoria, tipo, rota, metodo, detalhe):
    lista.append({"categoria": categoria, "tipo": tipo, "rota": rota,
                  "metodo": metodo.upper() if metodo else None, "detalhe": detalhe})


def _diff_operacao(mudancas, rota, metodo, velha, nova):
    rotulo = f"{metodo.upper()} {rota}"
    pv, pn = velha["parametros"], nova["parametros"]
    for nome in sorted(pn.keys() - pv.keys()):
        if pn[nome]["obrigatorio"]:
            _mudanca(mudancas, "breaking", "parametro_obrigatorio_novo", rota, metodo,
                     f"{rotulo}: parâmetro obrigatório novo '{nome}' ({pn[nome]['tipo']}) — "
                     "quem não enviar quebra")
        else:
            _mudanca(mudancas, "compativel", "parametro_opcional_novo", rota, metodo,
                     f"{rotulo}: parâmetro opcional novo '{nome}' ({pn[nome]['tipo']})")
    for nome in sorted(pv.keys() - pn.keys()):
        _mudanca(mudancas, "breaking", "parametro_removido", rota, metodo,
                 f"{rotulo}: parâmetro '{nome}' removido — consumidores que o enviam perdem o efeito")
    for nome in sorted(pv.keys() & pn.keys()):
        if pv[nome]["tipo"] != pn[nome]["tipo"]:
            _mudanca(mudancas, "breaking", "tipo_parametro_mudou", rota, metodo,
                     f"{rotulo}: parâmetro '{nome}' mudou de {pv[nome]['tipo']} para {pn[nome]['tipo']}")
        if not pv[nome]["obrigatorio"] and pn[nome]["obrigatorio"]:
            _mudanca(mudancas, "breaking", "parametro_virou_obrigatorio", rota, metodo,
                     f"{rotulo}: parâmetro '{nome}' era opcional e virou obrigatório")
        elif pv[nome]["obrigatorio"] and not pn[nome]["obrigatorio"]:
            _mudanca(mudancas, "compativel", "parametro_virou_opcional", rota, metodo,
                     f"{rotulo}: parâmetro '{nome}' deixou de ser obrigatório")
    cv, cn = velha["campos"], nova["campos"]
    for nome in sorted(cv.keys() - cn.keys()):
        _mudanca(mudancas, "breaking", "campo_resposta_removido", rota, metodo,
                 f"{rotulo}: campo de resposta '{nome}' ({cv[nome]}) removido")
    for nome in sorted(cn.keys() - cv.keys()):
        _mudanca(mudancas, "compativel", "campo_resposta_novo", rota, metodo,
                 f"{rotulo}: campo de resposta novo '{nome}' ({cn[nome]})")
    for nome in sorted(cv.keys() & cn.keys()):
        if cv[nome] != cn[nome]:
            _mudanca(mudancas, "breaking", "tipo_campo_mudou", rota, metodo,
                     f"{rotulo}: campo '{nome}' mudou de {cv[nome]} para {cn[nome]}")
    for codigo in sorted(set(velha["status"]) - set(nova["status"])):
        _mudanca(mudancas, "breaking", "status_removido", rota, metodo,
                 f"{rotulo}: status {codigo} não é mais retornado")
    for codigo in sorted(set(nova["status"]) - set(velha["status"])):
        _mudanca(mudancas, "compativel", "status_novo", rota, metodo,
                 f"{rotulo}: status novo {codigo}")
    if nova["depreciado"] and not velha["depreciado"]:
        _mudanca(mudancas, "ajuste", "depreciado", rota, metodo,
                 f"{rotulo}: marcado como depreciado (avise os consumidores)")
    if velha["descricao"] != nova["descricao"]:
        _mudanca(mudancas, "ajuste", "descricao_mudou", rota, metodo,
                 f"{rotulo}: descrição atualizada")


def comparar(antiga, nova):
    """Compara duas specs e classifica cada mudança. Retorna dict serializável."""
    a, n = normalizar(antiga), normalizar(nova)
    mudancas = []
    for rota in sorted(a["rotas"].keys() - n["rotas"].keys()):
        _mudanca(mudancas, "breaking", "rota_removida", rota, None,
                 f"Rota {rota} removida por inteiro")
    for rota in sorted(n["rotas"].keys() - a["rotas"].keys()):
        metodos = ", ".join(m.upper() for m in sorted(n["rotas"][rota])) or "—"
        _mudanca(mudancas, "compativel", "rota_nova", rota, None,
                 f"Rota nova {rota} ({metodos})")
    for rota in sorted(a["rotas"].keys() & n["rotas"].keys()):
        mv, mn = a["rotas"][rota], n["rotas"][rota]
        for metodo in sorted(mv.keys() - mn.keys()):
            _mudanca(mudancas, "breaking", "metodo_removido", rota, metodo,
                     f"{metodo.upper()} {rota} removido")
        for metodo in sorted(mn.keys() - mv.keys()):
            _mudanca(mudancas, "compativel", "metodo_novo", rota, metodo,
                     f"{metodo.upper()} {rota} é novo")
        for metodo in sorted(mv.keys() & mn.keys()):
            _diff_operacao(mudancas, rota, metodo, mv[metodo], mn[metodo])
    ordem = {"breaking": 0, "compativel": 1, "ajuste": 2}
    mudancas.sort(key=lambda m: (ordem[m["categoria"]], m["rota"], m["metodo"] or "", m["tipo"]))
    contagens = {c: sum(1 for m in mudancas if m["categoria"] == c) for c in ordem}
    if contagens["breaking"]:
        bump = "major"
    elif contagens["compativel"]:
        bump = "minor"
    elif contagens["ajuste"]:
        bump = "patch"
    else:
        bump = "nenhum"
    sugerida = aplicar_bump(a["versao"], bump)
    # Índice simples e documentado: cada quebra tira 12 pontos do estoque.
    compat = max(0, 100 - 12 * contagens["breaking"])
    rel = {
        "nome": n["nome"], "versao_antiga": a["versao"],
        "versao_declarada_nova": n["versao"], "bump_sugerido": bump,
        "versao_sugerida": sugerida, "contagens": contagens,
        "compatibilidade_pct": compat,
        "veredito": ("QUEBRA consumidores — suba o major e avise antes" if contagens["breaking"]
                     else "compatível — ninguém quebra" if mudancas
                     else "sem mudanças de contrato"),
        "mudancas": mudancas,
    }
    rel["changelog"] = gerar_changelog(rel)
    return rel


def gerar_changelog(rel):
    linhas = [f"## {rel['versao_sugerida']} — {rel['nome']}", ""]
    grupos = [("breaking", "### ⚠ Quebras (breaking)"),
              ("compativel", "### Novidades compatíveis"),
              ("ajuste", "### Ajustes")]
    for categoria, titulo in grupos:
        itens = [m for m in rel["mudancas"] if m["categoria"] == categoria]
        if itens:
            linhas += [titulo, ""] + [f"- {m['detalhe']}" for m in itens] + [""]
    if not rel["mudancas"]:
        linhas += ["Sem mudanças de contrato.", ""]
    linhas.append(f"_Bump sugerido: **{rel['bump_sugerido']}** "
                  f"({rel['versao_antiga']} → {rel['versao_sugerida']})._")
    return "\n".join(linhas) + "\n"


SPEC_ANTIGA = {
    "nome": "loja", "versao": "1.4.2",
    "rotas": {
        "/pedidos": {
            "get": {"descricao": "Lista pedidos",
                    "parametros": [{"nome": "limite", "tipo": "integer", "obrigatorio": False}],
                    "resposta": {"campos": {"id": "integer", "total": "number", "cupom": "string"}},
                    "status": [200]},
            "post": {"descricao": "Cria pedido",
                     "parametros": [{"nome": "cliente_id", "tipo": "integer", "obrigatorio": True}],
                     "resposta": {"campos": {"id": "integer", "status": "string"}},
                     "status": [201, 422]},
        },
        "/pedidos/{id}": {
            "get": {"descricao": "Detalha um pedido",
                    "resposta": {"campos": {"id": "integer", "total": "number"}},
                    "status": [200, 404]},
            "delete": {"descricao": "Cancela pedido", "status": [204]},
        },
        "/relatorio-legado": {"get": {"descricao": "Relatório antigo", "status": [200]}},
    },
}

SPEC_NOVA = {
    "nome": "loja", "versao": "1.5.0",
    "rotas": {
        "/pedidos": {
            "get": {"descricao": "Lista pedidos paginados",
                    "parametros": [{"nome": "limite", "tipo": "integer", "obrigatorio": False},
                                   {"nome": "cursor", "tipo": "string", "obrigatorio": False}],
                    "resposta": {"campos": {"id": "integer", "total": "number",
                                            "moeda": "string"}},
                    "status": [200]},
            "post": {"descricao": "Cria pedido",
                     "parametros": [{"nome": "cliente_id", "tipo": "string", "obrigatorio": True},
                                    {"nome": "idempotencia", "tipo": "string", "obrigatorio": True}],
                     "resposta": {"campos": {"id": "integer", "status": "string"}},
                     "status": [201, 409, 422]},
        },
        "/pedidos/{id}": {
            "get": {"descricao": "Detalha um pedido", "depreciado": False,
                    "resposta": {"campos": {"id": "integer", "total": "number",
                                            "itens": "array"}},
                    "status": [200, 404]},
        },
        "/cupons": {"get": {"descricao": "Lista cupons ativos", "status": [200]}},
    },
}


def relatorio_demo():
    return comparar(copy.deepcopy(SPEC_ANTIGA), copy.deepcopy(SPEC_NOVA))


def resumo_texto(rel):
    c = rel["contagens"]
    linhas = [
        f"ARA 758 — Versionador de APIs · {rel['nome']}",
        f"Contrato {rel['versao_antiga']} → declarado {rel['versao_declarada_nova']} · "
        f"bump sugerido: {rel['bump_sugerido']} → {rel['versao_sugerida']}",
        f"Breaking: {c['breaking']} · Compatíveis: {c['compativel']} · Ajustes: {c['ajuste']} · "
        f"compatibilidade {rel['compatibilidade_pct']}%",
        f"Veredito: {rel['veredito']}",
        "",
    ]
    rotulos = {"breaking": "QUEBRA  ", "compativel": "OK      ", "ajuste": "AJUSTE  "}
    for m in rel["mudancas"]:
        linhas.append(f"[{rotulos[m['categoria']]}] {m['detalhe']}")
    linhas += ["", "Changelog gerado:", "", rel["changelog"].rstrip(), ""]
    return "\n".join(linhas)


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def grafico_svg(rel=None):
    """Prateleira do almoxarifado: garrafas v-antiga/v-nova e etiquetas por categoria."""
    rel = rel or relatorio_demo()
    c = rel["contagens"]
    maximo = max(c.values()) or 1
    barras = [("QUEBRA", c["breaking"], "#a63a2e"), ("COMPATÍVEL", c["compativel"], "#4c7a3f"),
              ("AJUSTE", c["ajuste"], "#c08a2d")]
    partes = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="520" viewBox="0 0 900 520">',
        '<rect width="900" height="520" fill="#efe3cb"/>',
        '<text x="450" y="48" text-anchor="middle" font-family="Georgia,serif" font-size="30" '
        'fill="#4a3220">Almoxarifado de versões — ' + _esc(rel["nome"]) + "</text>",
        '<text x="450" y="78" text-anchor="middle" font-family="monospace" font-size="16" '
        f'fill="#6b4f30">{rel["versao_antiga"]} → {rel["versao_sugerida"]} '
        f'(bump {rel["bump_sugerido"]}) · compatibilidade {rel["compatibilidade_pct"]}%</text>',
    ]
    # prateleira de madeira com duas garrafas rotuladas
    partes.append('<rect x="70" y="300" width="760" height="18" fill="#8a5a33"/>')
    partes.append('<rect x="70" y="318" width="760" height="6" fill="#6e4525"/>')
    for i, (rotulo, cor) in enumerate([(f"v{rel['versao_antiga']}", "#7d8c5c"),
                                       (f"v{rel['versao_sugerida']}", "#a63a2e" if c["breaking"] else "#4c7a3f")]):
        x = 180 + i * 420
        partes += [
            f'<path d="M{x} 300 L{x} 190 Q{x} 160 {x + 28} 140 L{x + 28} 105 L{x + 62} 105 '
            f'L{x + 62} 140 Q{x + 90} 160 {x + 90} 190 L{x + 90} 300 Z" fill="{cor}"/>',
            f'<rect x="{x + 22}" y="92" width="46" height="16" rx="3" fill="#c9a45c"/>',
            f'<rect x="{x + 8}" y="205" width="74" height="58" fill="#f7efdb" stroke="#8a5a33"/>',
            f'<text x="{x + 45}" y="232" text-anchor="middle" font-family="monospace" '
            f'font-size="15" fill="#4a3220">{rotulo}</text>',
            f'<text x="{x + 45}" y="252" text-anchor="middle" font-family="monospace" '
            f'font-size="11" fill="#6b4f30">{"prateleira atual" if i == 0 else "nova safra"}</text>',
        ]
    # etiquetas penduradas com as contagens
    for i, (rotulo, valor, cor) in enumerate(barras):
        x = 150 + i * 230
        largura = int(170 * valor / maximo)
        partes += [
            f'<line x1="{x + 85}" y1="324" x2="{x + 85}" y2="352" stroke="#6b4f30" stroke-width="2"/>',
            f'<rect x="{x}" y="352" width="190" height="104" rx="6" fill="#fbf5e4" stroke="{cor}" stroke-width="3"/>',
            f'<circle cx="{x + 85}" cy="366" r="6" fill="none" stroke="#6b4f30" stroke-width="2"/>',
            f'<text x="{x + 95}" y="398" text-anchor="middle" font-family="monospace" font-size="15" fill="{cor}">{rotulo}</text>',
            f'<text x="{x + 95}" y="430" text-anchor="middle" font-family="Georgia,serif" font-size="30" fill="#4a3220">{valor}</text>',
            f'<rect x="{x + 10}" y="440" width="{largura}" height="7" fill="{cor}"/>',
        ]
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
