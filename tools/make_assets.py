#!/usr/bin/env python3
"""Gera logo.svg, print.png e demo.gif do almoxarifado com PIL (determinístico)."""
import os

from PIL import Image, ImageDraw, ImageFont

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ASSETS = os.path.join(RAIZ, "assets")

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 240 240">
<rect width="240" height="240" rx="28" fill="#efe3cb"/>
<path d="M55 190 L55 105 Q55 82 78 68 L78 42 L102 42 L102 68 Q125 82 125 105 L125 190 Z" fill="#7d8c5c"/>
<path d="M135 190 L135 105 Q135 82 158 68 L158 42 L182 42 L182 68 Q205 82 205 105 L205 190 Z" fill="#a63a2e"/>
<rect x="74" y="30" width="32" height="14" rx="3" fill="#c9a45c"/>
<rect x="154" y="30" width="32" height="14" rx="3" fill="#c9a45c"/>
<rect x="63" y="122" width="54" height="42" fill="#f7efdb" stroke="#8a5a33"/>
<rect x="143" y="122" width="54" height="42" fill="#f7efdb" stroke="#8a5a33"/>
<text x="90" y="149" text-anchor="middle" font-family="monospace" font-size="17" fill="#4a3220">v1</text>
<text x="170" y="149" text-anchor="middle" font-family="monospace" font-size="17" fill="#a63a2e">v2</text>
<rect x="30" y="190" width="180" height="14" fill="#8a5a33"/>
</svg>
"""


def fonte(tamanho, negrito=False):
    nomes = ["DejaVuSerif-Bold.ttf" if negrito else "DejaVuSerif.ttf",
             "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"]
    for nome in nomes:
        for pasta in ("/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/"):
            caminho = os.path.join(pasta, nome)
            if os.path.exists(caminho):
                return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def garrafa(d, x, base, cor, rotulo, sub, escala=1.0):
    w, h = int(110 * escala), int(210 * escala)
    d.rounded_rectangle([x, base - h, x + w, base], 14, fill=cor)
    d.rectangle([x + w // 3, base - h - int(48 * escala), x + 2 * w // 3, base - h + 8], fill=cor)
    d.rounded_rectangle([x + w // 3 - 5, base - h - int(64 * escala),
                         x + 2 * w // 3 + 5, base - h - int(44 * escala)], 4, fill="#c9a45c")
    d.rectangle([x + 10, base - int(130 * escala), x + w - 10, base - int(55 * escala)],
                fill="#f7efdb", outline="#8a5a33", width=2)
    d.text((x + w / 2, base - int(112 * escala)), rotulo, font=fonte(int(24 * escala), True),
           fill="#4a3220", anchor="mm")
    d.text((x + w / 2, base - int(80 * escala)), sub, font=fonte(int(15 * escala)),
           fill="#6b4f30", anchor="mm")


def cena(largura=1200, altura=750, carimbo=None, etiquetas=3):
    img = Image.new("RGB", (largura, altura), "#e8dcc0")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, largura, 104], fill="#5d3d22")
    d.text((largura / 2, 42), "ALMOXARIFADO DE VERSÕES", font=fonte(40, True),
           fill="#f3e6c8", anchor="mm")
    d.text((largura / 2, 80), "ARA 758 · Versionador de APIs — mudanças sem quebrar consumidores",
           font=fonte(20), fill="#e5d3ac", anchor="mm")
    # prateleira de cima: safras
    garrafa(d, 300, 430, "#7d8c5c", "v1.4.2", "atual")
    garrafa(d, 470, 430, "#8b9a68", "v1.5.0", "declarada")
    garrafa(d, 640, 430, "#a63a2e", "v2.0.0", "sugerida")
    d.rectangle([150, 430, 1050, 452], fill="#8a5a33")
    d.rectangle([150, 452, 1050, 460], fill="#6e4525")
    d.text((880, 300), "5 QUEBRAS\n5 compatíveis\n1 ajuste", font=fonte(26, True),
           fill="#4a3220", anchor="mm", spacing=8)
    # etiquetas penduradas
    dados = [("QUEBRA", "5", "#a63a2e"), ("COMPATÍVEL", "5", "#4c7a3f"), ("AJUSTE", "1", "#c08a2d")]
    for i, (rotulo, valor, cor) in enumerate(dados[:etiquetas]):
        x = 230 + i * 280
        d.line([x + 100, 460, x + 100, 500], fill="#6b4f30", width=3)
        d.rounded_rectangle([x, 500, x + 200, 640], 8, fill="#fbf5e4", outline=cor, width=4)
        d.ellipse([x + 90, 512, x + 110, 532], outline="#6b4f30", width=3)
        d.text((x + 100, 562), rotulo, font=fonte(21, True), fill=cor, anchor="mm")
        d.text((x + 100, 608), valor, font=fonte(40, True), fill="#4a3220", anchor="mm")
    if carimbo:
        camada = Image.new("RGBA", (520, 130), (0, 0, 0, 0))
        cd = ImageDraw.Draw(camada)
        cd.rounded_rectangle([8, 8, 512, 122], 10, outline="#a63a2e", width=7)
        cd.text((260, 65), carimbo, font=fonte(46, True), fill="#a63a2e", anchor="mm")
        camada = camada.rotate(6, expand=True, resample=Image.BICUBIC)
        img.paste(camada, (620, 520), camada)
    d.text((largura / 2, altura - 28), "127.0.0.1:7580 · local e privado · bump: major → v2.0.0",
           font=fonte(19), fill="#6b4f30", anchor="mm")
    return img


def main():
    os.makedirs(ASSETS, exist_ok=True)
    with open(os.path.join(ASSETS, "logo.svg"), "w", encoding="utf-8") as f:
        f.write(LOGO)
    cena(carimbo="MAJOR → v2.0.0").save(os.path.join(ASSETS, "print.png"))
    quadros = [cena(etiquetas=0), cena(etiquetas=1), cena(etiquetas=2),
               cena(etiquetas=3), cena(carimbo="QUEBRA!"), cena(carimbo="MAJOR → v2.0.0")]
    quadros = [q.resize((900, 562)) for q in quadros]
    quadros[0].save(os.path.join(ASSETS, "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=650, loop=0)
    print("assets gerados: logo.svg, print.png, demo.gif")


if __name__ == "__main__":
    main()
