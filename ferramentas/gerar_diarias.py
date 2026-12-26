"""Grava no index.html do site a lista fixa das diarias (o Google le sem rodar a pagina; o diarias.js redesenha).
Rodar depois de mudar docs/alertas/diarias.json: python ferramentas/gerar_diarias.py"""
import html, json, os, re

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "alertas")
GRUPOS = {"destruicao": "Destruição", "vigilancia": "Vigilância", "exterminio": "Extermínio",
          "especialista": "Especialista", "outras": "Outras"}


def main():
    D = json.load(open(os.path.join(PASTA, "diarias.json"), encoding="utf-8"))
    t = lambda s: html.escape(str(s), quote=False)
    h = ""
    for g, nome in GRUPOS.items():
        lista = [d for d in D if d["grupo"] == g]
        h += f'<h3>{nome} <span class="d-n">{len(lista)}</span></h3><div class="d-grid">'
        for d in lista:
            h += (f'<div class="d-card"><button type="button" class="d-abre" data-abre="{d["id"]}">'
                  f'<b>{t(d["nome_pt"] or d["nome_en"])}</b><span>{t(d["pede"])}</span>'
                  f'<em>{d["recompensa"]} V-Bucks (fundador) · {d["recompensa"]} bilhetes</em>'
                  f'<small>{t(d["onde"])}</small></button></div>')
        h += "</div>"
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
