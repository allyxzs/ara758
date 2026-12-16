import json

from .core import SPEC_ANTIGA, SPEC_NOVA

_CSS = """
*{box-sizing:border-box}body{margin:0;background:#e8dcc0;color:#4a3220;font-family:Georgia,serif}
header{background:#5d3d22;color:#f3e6c8;padding:18px 28px;border-bottom:8px solid #8a5a33}
header h1{margin:0;font-size:30px;letter-spacing:2px}header p{margin:4px 0 0;font-style:italic}
main{max-width:1180px;margin:0 auto;padding:22px}
.prateleira{background:linear-gradient(#d9c49a,#cdb384);border:3px solid #8a5a33;padding:14px 20px 0;margin-bottom:20px}
.garrafas{display:flex;gap:70px;justify-content:center;align-items:flex-end}
.garrafa{width:104px;height:190px;background:#7d8c5c;border-radius:14px 14px 6px 6px;position:relative;text-align:center}
.garrafa.nova{background:#a63a2e}.garrafa:before{content:"";position:absolute;top:-42px;left:34px;width:36px;height:46px;background:inherit;border-radius:6px 6px 0 0}
.garrafa:after{content:"";position:absolute;top:-56px;left:30px;width:44px;height:16px;background:#c9a45c;border-radius:3px}
.rotulo{position:absolute;left:8px;right:8px;top:70px;background:#f7efdb;border:1px solid #8a5a33;padding:8px 2px;font-family:monospace}
.tabua{height:18px;background:#8a5a33;margin:0 -20px;box-shadow:0 6px 0 #6e4525}
.fichas{display:grid;grid-template-columns:1fr 1fr;gap:18px}
label{font-weight:bold;letter-spacing:1px}textarea{width:100%;height:250px;margin-top:6px;background:#fbf5e4;
border:2px solid #8a5a33;padding:10px;font-family:monospace;font-size:12px;color:#4a3220}
button{margin:18px 0;background:#a63a2e;color:#fbf5e4;border:3px double #fbf5e4;padding:12px 30px;
font-family:Georgia,serif;font-size:18px;letter-spacing:2px;cursor:pointer}
#resultado{background:#fbf5e4;border:2px solid #8a5a33;padding:18px;white-space:pre-wrap;font-family:monospace;font-size:13px;min-height:90px}
.carimbo{display:inline-block;border:3px solid #a63a2e;color:#a63a2e;padding:2px 12px;transform:rotate(-3deg);font-weight:bold;letter-spacing:2px}
footer{text-align:center;padding:16px;font-style:italic;color:#6b4f30}
@media(max-width:760px){.fichas{grid-template-columns:1fr}.garrafas{gap:30px}}
"""


def pagina_html():
    antiga = json.dumps(SPEC_ANTIGA, ensure_ascii=False, indent=1)
    nova = json.dumps(SPEC_NOVA, ensure_ascii=False, indent=1)
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARA 758 — Versionador de APIs · almoxarifado</title><style>{_CSS}</style></head>
<body>
<header><h1>ALMOXARIFADO DE VERSÕES</h1>
<p>ARA 758 · Versionador de APIs — mudanças sem quebrar consumidores. Só 127.0.0.1:7580, nada sai da máquina.</p></header>
<main>
<section class="prateleira"><div class="garrafas">
<div class="garrafa"><div class="rotulo">v1.4.2<br>prateleira atual</div></div>
<div class="garrafa nova"><div class="rotulo">v2.0.0<br>nova safra</div></div>
</div><div class="tabua"></div></section>
<p>Cole as fichas das duas safras (specs JSON). O almoxarife confere garrafa por garrafa:
o que <b>quebra</b> quem já consome, o que é <b>compatível</b> e qual <b>bump semver</b> carimbar.</p>
<div class="fichas">
<div><label for="antiga">FICHA DA SAFRA ANTIGA</label><textarea id="antiga">{antiga}</textarea></div>
<div><label for="nova">FICHA DA SAFRA NOVA</label><textarea id="nova">{nova}</textarea></div>
</div>
<button id="conferir">CONFERIR O ESTOQUE</button>
<div id="resultado">Aguardando conferência… (a demo da loja já vem nas fichas)</div>
</main>
<footer>Quebra = major · novidade compatível = minor · ajuste = patch. Em 0.x, quebra sobe o minor.</footer>
<script>
const caixa=document.getElementById('resultado');
document.getElementById('conferir').onclick=async()=>{{
  let antiga,nova;
  try{{antiga=JSON.parse(document.getElementById('antiga').value);
       nova=JSON.parse(document.getElementById('nova').value);}}
  catch(e){{caixa.textContent='Ficha ilegível (JSON inválido): '+e.message;return;}}
  const r=await fetch('/api/comparar',{{method:'POST',headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{antiga,nova}})}});
  const d=await r.json();
  if(!r.ok){{caixa.textContent='Erro: '+(d.erro||r.status);return;}}
  const marca={{breaking:'QUEBRA',compativel:'OK',ajuste:'AJUSTE'}};
  caixa.innerHTML='<span class="carimbo">'+d.bump_sugerido.toUpperCase()+' → v'+d.versao_sugerida+'</span>\\n'
    +'Veredito: '+d.veredito+' · compatibilidade '+d.compatibilidade_pct+'%\\n\\n'
    +d.mudancas.map(m=>'['+marca[m.categoria]+'] '+m.detalhe).join('\\n')
    +'\\n\\n'+d.changelog;
}};
</script></body></html>
"""
