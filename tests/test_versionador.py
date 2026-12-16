import copy
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from versionador_apis.cli import main
from versionador_apis.core import (SPEC_ANTIGA, SPEC_NOVA, aplicar_bump, comparar,
                                   grafico_svg, parse_semver, relatorio_demo)
from versionador_apis.server import criar_servidor


def base():
    return {"nome": "x", "versao": "1.2.3", "rotas": {"/a": {"get": {
        "parametros": [{"nome": "q", "tipo": "string", "obrigatorio": False}],
        "resposta": {"campos": {"id": "integer"}}, "status": [200]}}}}


def tipos(rel, categoria=None):
    return {m["tipo"] for m in rel["mudancas"]
            if categoria is None or m["categoria"] == categoria}


class TestNucleo(unittest.TestCase):
    def test_rota_removida_e_nova(self):
        nova = base(); nova["rotas"] = {"/b": {"get": {}}}
        rel = comparar(base(), nova)
        self.assertIn("rota_removida", tipos(rel, "breaking"))
        self.assertIn("rota_nova", tipos(rel, "compativel"))
        self.assertEqual(rel["bump_sugerido"], "major")
        self.assertEqual(rel["versao_sugerida"], "2.0.0")

    def test_metodo_removido_e_novo(self):
        antiga = base(); antiga["rotas"]["/a"]["delete"] = {}
        nova = base(); nova["rotas"]["/a"]["post"] = {}
        rel = comparar(antiga, nova)
        self.assertIn("metodo_removido", tipos(rel, "breaking"))
        self.assertIn("metodo_novo", tipos(rel, "compativel"))

    def test_parametro_obrigatorio_novo_quebra_opcional_nao(self):
        nova = base()
        nova["rotas"]["/a"]["get"]["parametros"] += [
            {"nome": "token", "tipo": "string", "obrigatorio": True},
            {"nome": "pagina", "tipo": "integer", "obrigatorio": False}]
        rel = comparar(base(), nova)
        self.assertIn("parametro_obrigatorio_novo", tipos(rel, "breaking"))
        self.assertIn("parametro_opcional_novo", tipos(rel, "compativel"))

    def test_parametro_virou_obrigatorio_e_tipo_mudou(self):
        nova = base()
        nova["rotas"]["/a"]["get"]["parametros"] = [
            {"nome": "q", "tipo": "integer", "obrigatorio": True}]
        rel = comparar(base(), nova)
        self.assertIn("parametro_virou_obrigatorio", tipos(rel, "breaking"))
        self.assertIn("tipo_parametro_mudou", tipos(rel, "breaking"))

    def test_campo_removido_quebra_campo_novo_compativel(self):
        nova = base()
        nova["rotas"]["/a"]["get"]["resposta"]["campos"] = {"nome": "string"}
        rel = comparar(base(), nova)
        self.assertIn("campo_resposta_removido", tipos(rel, "breaking"))
        self.assertIn("campo_resposta_novo", tipos(rel, "compativel"))

    def test_status_removido_quebra_novo_compativel(self):
        nova = base(); nova["rotas"]["/a"]["get"]["status"] = [201]
        rel = comparar(base(), nova)
        self.assertIn("status_removido", tipos(rel, "breaking"))
        self.assertIn("status_novo", tipos(rel, "compativel"))

    def test_so_novidade_compativel_bump_minor(self):
        nova = base(); nova["rotas"]["/b"] = {"get": {}}
        rel = comparar(base(), nova)
        self.assertEqual((rel["bump_sugerido"], rel["versao_sugerida"]), ("minor", "1.3.0"))
        self.assertEqual(rel["compatibilidade_pct"], 100)

    def test_so_descricao_bump_patch_e_sem_mudanca_nenhum(self):
        nova = base(); nova["rotas"]["/a"]["get"]["descricao"] = "nova"
        self.assertEqual(comparar(base(), nova)["versao_sugerida"], "1.2.4")
        rel = comparar(base(), base())
        self.assertEqual((rel["bump_sugerido"], rel["mudancas"]), ("nenhum", []))

    def test_breaking_em_zero_x_sobe_minor(self):
        antiga = base(); antiga["versao"] = "0.4.1"
        nova = base(); nova["rotas"] = {"/b": {"get": {}}}
        self.assertEqual(comparar(antiga, nova)["versao_sugerida"], "0.5.0")
        self.assertEqual(aplicar_bump("2.0.0", "major"), "3.0.0")

    def test_changelog_agrupa_e_cita_bump(self):
        rel = relatorio_demo()
        self.assertIn("## 2.0.0", rel["changelog"])
        self.assertIn("Quebras (breaking)", rel["changelog"])
        self.assertIn("Novidades compatíveis", rel["changelog"])

    def test_demo_contagens_e_determinismo(self):
        a, b = relatorio_demo(), relatorio_demo()
        self.assertEqual(a, b)
        self.assertEqual(a["contagens"], {"breaking": 5, "compativel": 5, "ajuste": 1})
        self.assertEqual(a["compatibilidade_pct"], 40)

    def test_grafico_deterministico_com_rotulos(self):
        svg = grafico_svg()
        self.assertEqual(svg, grafico_svg())
        self.assertIn("v1.4.2", svg); self.assertIn("v2.0.0", svg)

    def test_openapi_paths_aceito(self):
        antiga = {"info": {"title": "loja", "version": "1.0.0"}, "paths": {"/a": {"get": {
            "parameters": [{"name": "q", "required": False, "schema": {"type": "string"}}],
            "responses": {"200": {"content": {"application/json": {"schema": {
                "properties": {"id": {"type": "integer"}}}}}}}}}}}
        nova = copy.deepcopy(antiga)
        nova["paths"]["/a"]["get"]["responses"]["200"]["content"][
            "application/json"]["schema"]["properties"] = {}
        rel = comparar(antiga, nova)
        self.assertIn("campo_resposta_removido", tipos(rel, "breaking"))

    def test_spec_invalida_e_semver_invalido(self):
        with self.assertRaises(ValueError):
            comparar({}, base())
        with self.assertRaises(ValueError):
            parse_semver("versao-um")

    def test_cli_comparar_json_e_erro(self):
        with tempfile.TemporaryDirectory() as d:
            pa, pn = os.path.join(d, "a.json"), os.path.join(d, "n.json")
            json.dump(SPEC_ANTIGA, open(pa, "w")); json.dump(SPEC_NOVA, open(pn, "w"))
            self.assertEqual(main(["comparar", pa, pn, "--json"]), 0)
            self.assertEqual(main(["comparar", pa]), 2)
            self.assertEqual(main(["comparar", pa, "/nao/existe.json"]), 2)
            self.assertEqual(main(["--version"]), 0)


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = criar_servidor(0)
        cls.porta = cls.servidor.server_address[1]
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _get(self, caminho):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.porta}{caminho}") as r:
            return r.status, r.read().decode()

    def test_health_exato(self):
        _, corpo = self._get("/api/health")
        self.assertEqual(json.loads(corpo),
                         {"ok": True, "agente": "ara758", "porta": 7580})

    def test_demo_e_pagina(self):
        _, corpo = self._get("/api/demo")
        self.assertEqual(json.loads(corpo)["versao_sugerida"], "2.0.0")
        _, pagina = self._get("/")
        self.assertIn("ALMOXARIFADO DE VERSÕES", pagina)

    def test_post_comparar_e_erros(self):
        dados = json.dumps({"antiga": SPEC_ANTIGA, "nova": SPEC_NOVA}).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{self.porta}/api/comparar",
                                     data=dados, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            self.assertEqual(json.loads(r.read())["contagens"]["breaking"], 5)
        ruim = urllib.request.Request(f"http://127.0.0.1:{self.porta}/api/comparar",
                                      data=b'{"antiga":{}}',
                                      headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(ruim)
        self.assertEqual(ctx.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/nada")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
