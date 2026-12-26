"""Prepara o que e fixo na aba Diarias do site. Rodar depois de mudar docs/alertas/diarias.json ou uma foto:
python ferramentas/gerar_diarias.py
1) grava no index.html o guia "onde achar" (o Google le sem rodar a pagina; o diarias.js redesenha);
2) faz as miniaturas 4:3 dos blocos em img/diarias/mini/ (precisa do Pillow)."""
import html, json, os, re

from PIL import Image

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "alertas")
GRUPOS = {"destruicao": "Destruição", "vigilancia": "Vigilância", "exterminio": "Extermínio",
          "especialista": "Especialista", "outras": "Outras"}
# onde fica o objeto na foto (x, y de 0 a 1) e quanto aproximar, para o recorte do bloco
FOCO = {"destroy-seesaws": (0.47, 0.55, 1.0), "destroy-tvs": (0.55, 0.3, 1.25), "destroy-server-racks": (0.5, 0.46, 1.0),
        "destroy-teddy": (0.45, 0.55, 1.35), "destroy-gnomes": (0.5, 0.5, 1.0), "husk-ninja": (0.5, 0.2, 1.0), "husk-constructor": (0.5, 0.2, 1.0),
        "husk-soldier": (0.5, 0.2, 1.0), "husk-outlander": (0.5, 0.2, 1.0),
        **{f"specialist-{c}": (0.5, 0.2, 1.0) for c in ("ninja", "constructor", "soldier", "outlander")}, "destroy-propane": (0.46, 0.5, 1.0), "destroy-fire-trucks": (0.62, 0.5, 1.0)}


def miniatura(d):
    im = Image.open(os.path.join(PASTA, "img", "diarias", d["foto"])).convert("RGB")
    x, y, zoom = FOCO.get(d["id"], (0.5, 0.5, 1.0))
    larg = min(im.width, im.height * 4 / 3) / zoom
    alt = larg * 3 / 4
    esq = min(max(im.width * x - larg / 2, 0), im.width - larg)
    topo = min(max(im.height * y - alt / 2, 0), im.height - alt)
    im.crop((round(esq), round(topo), round(esq + larg), round(topo + alt))).resize((400, 300), Image.LANCZOS).save(
        os.path.join(PASTA, "img", "diarias", "mini", d["id"] + ".webp"), quality=80, method=6)


def main():
    D = json.load(open(os.path.join(PASTA, "diarias.json"), encoding="utf-8"))
    os.makedirs(os.path.join(PASTA, "img", "diarias", "mini"), exist_ok=True)
    for d in D:
        if d["foto"]:
            miniatura(d)
    t = lambda s: html.escape(str(s), quote=False)
    h = ""
    for g, nome in GRUPOS.items():
        h += f"<h4>{nome}</h4>" + "".join(f'<p><b>{t(d["nome_pt"])}</b>: {t(d["pede"])}. {t(d["onde"])} {t(d.get("dica", ""))}</p>'
                                          for d in D if d["grupo"] == g)
    caminho = os.path.join(PASTA, "index.html")
    with open(caminho, encoding="utf-8", newline="") as f:
        antigo = f.read()
    novo, n = re.subn(r"(<!--diarias:ini-->).*?(<!--diarias:fim-->)", lambda m: m[1] + h + m[2], antigo, flags=re.S)
    assert n == 1, "marcadores das diarias nao encontrados"
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        f.write(novo)
    print(len(D), "diarias gravadas")


if __name__ == "__main__":
    main()
