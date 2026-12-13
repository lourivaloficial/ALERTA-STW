import json, os, sys, time, html
from concurrent.futures import ThreadPoolExecutor
import loja                      # reaproveita o visual e o envio da loja
import marca

ESTADO = "ultima_chance_estado.json"
CONTATO_URL = loja.CONTATO_URL
TEXTO_BOTAO = loja.TEXTO_BOTAO
APAGAR_ANTERIOR = True


def ler_estado():
    try:
        d = json.load(open(ESTADO))
        return d.get("date", ""), d.get("ids", [])
    except Exception:
        return "", []


def legenda(sec):
    n = len(sec["entradas"])
    linhas = [marca.emojis("🚨", {"🚨": "ultima_chance"}) + f" <b>ÚLTIMA CHANCE: {html.escape(sec['nome'])}</b>"]
    nm, resto = loja.nomes_legenda(sec)
    if nm:
        nomes = ", ".join(nm[:-1]) + " e " + nm[-1] if len(nm) > 1 else nm[0]
        if resto:
            nomes = ", ".join(nm) + f" e mais {resto}"
        linhas.append(html.escape(nomes))
    linhas.append(f"{n} item" if n == 1 else f"{n} itens")
    linhas.append("🚨 Sai da Loja às 21h (horário de Brasília)")
    return "\n".join(linhas)


def main():
    forcar = bool(os.environ.get("FORCAR"))
    dados = loja.buscar_loja()
    data_loja = dados["date"][:10]
    ult_data, ult_ids = ler_estado()
    if ult_data == data_loja and not forcar:
        print("ultima chance de hoje ja enviada"); return
    secoes = loja.marcar_secoes(loja.agrupar_secoes(dados["entries"]), data_loja)
    saindo = [s for s in secoes if s.get("ultimo")][:loja.MAX_QUADROS]
    print(f"loja de {data_loja}: {len(secoes)} secoes, {len(saindo)} saindo")
    if not saindo:
        print("nenhuma secao sai hoje; nada a postar"); return
    urls = set()
    for sec in saindo:
        for c in loja.montar_cartoes(sec["entradas"]):
            if c["img"]:
                urls.add(c["img"])
        urls |= {u for _, u in loja.artes_da_secao(sec["entradas"], 1)}
    urls = list(urls)
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(loja.baixar, urls))
    imagens = dict(zip(urls, res))
    vb = loja.baixar(dados.get("vbuckIcon") or "https://fortnite-api.com/images/vbuck.png")
    data = loja.data_brasilia(dados)
    logo = loja.carregar_logo_capa(160)
    quadros = []
    for sec in saindo:
        try:
            quadros.append((sec, loja.quadros_secao(sec, data, imagens, vb, logo), legenda(sec)))
        except Exception as e:
            print("falha ao montar", sec.get("nome"), ":", e)
    if not quadros:
        return
    ids = [loja.enviar_texto(f"🚨🚨 <b>ÚLTIMA CHANCE | Loja de {data}</b> 🚨🚨\n\n"
                             f"{len(quadros)} " + ("coleção sai" if len(quadros) == 1 else "coleções saem") +
                             " da Loja às 21h. Quem quer, é agora! 👇")]
    ids += loja.enviar_quadros(quadros)
    try:
        ids.append(loja.enviar_texto("💎 Quer garantir antes de sair? Compre seus V-Bucks comigo 👇",
                                     botao=(TEXTO_BOTAO, CONTATO_URL)))
    except Exception as e:
        print("falha no botao final:", e)
    json.dump({"date": data_loja, "ids": ids}, open(ESTADO, "w"))
    print("ultima chance enviada:", len(quadros), "colecoes,", len(ids), "mensagens")
    if APAGAR_ANTERIOR and ult_ids:
        loja.apagar_mensagens(ult_ids)


if __name__ == "__main__":
    main()
