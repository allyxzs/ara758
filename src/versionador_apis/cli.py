import json
import sys

from .core import comparar, grafico_svg, relatorio_demo, resumo_texto
from .server import PORTA, servir

VERSAO = "1.0.0"
USO = f"""ARA 758 — Versionador de APIs (almoxarifado de versões)
Mudanças sem quebrar consumidores: diff de specs, breaking × compatível,
bump semver sugerido e changelog pronto. Nada sai da máquina.

Uso:
  ara758 demo                                   conferência determinística de exemplo
  ara758 comparar antiga.json nova.json         compara duas specs
  ara758 comparar antiga.json nova.json --json  relatório em JSON
  ara758 grafico [arquivo]                      gera o SVG da prateleira (ou stdout)
  ara758 serve                                  interface web em http://127.0.0.1:{PORTA}
  ara758 --version | --help
"""


def _ler_spec(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("--help", "-h", "ajuda"):
        print(USO)
        return 0
    comando, resto = args[0], args[1:]
    try:
        if comando in ("--version", "-v"):
            print("ara758", VERSAO)
        elif comando == "demo":
            print(resumo_texto(relatorio_demo()), end="")
        elif comando == "grafico":
            if resto:
                with open(resto[0], "w", encoding="utf-8") as f:
                    f.write(grafico_svg())
            else:
                print(grafico_svg(), end="")
        elif comando == "serve":
            servir()
        elif comando == "comparar":
            json_out = "--json" in resto
            arquivos = [a for a in resto if a != "--json"]
            if len(arquivos) != 2:
                print("uso: ara758 comparar antiga.json nova.json [--json]", file=sys.stderr)
                return 2
            rel = comparar(_ler_spec(arquivos[0]), _ler_spec(arquivos[1]))
            print(json.dumps(rel, ensure_ascii=False, indent=2) if json_out
                  else resumo_texto(rel), end="" if not json_out else "\n")
        else:
            print("comando desconhecido:", comando, file=sys.stderr)
            print(USO)
            return 1
    except (OSError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    return 0
