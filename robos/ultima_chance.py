import io, json, os, html
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageOps
import estudio
import loja                      # reaproveita os quadros e o envio da loja
import marca

ESTADO = "estado/ultima_chance_estado.json"
APAGAR_ANTERIOR = True

# Uma imagem so, em grade, cinza com topo vermelho: assim nao se confunde com a loja (azul)
W, PAD, GAP = 1280, 24, 12
CAB = 250                                   # altura do topo vermelho
CINZA_CLARO, CINZA = (112, 116, 124), (42, 44, 50)
QUADRO = (78, 82, 90)
DEGRADE = (14, 15, 18)                      # escurece o pe de cada quadro e faz a sombra
VERMELHO = (200, 28, 40)


def ler_estado():
    try:
        d = json.load(open(ESTADO))
        return d.get("date", ""), d.get("ids", [])
    except Exception:
        return "", []


def fundo(h):
    g = Image.radial_gradient("L").resize((W, h), Image.BICUBIC)
    return ImageOps.colorize(g, CINZA_CLARO, CINZA).convert("RGBA")


def grade(cartoes, imagens, vb, data):
    n = len(cartoes)
    cols = 3 if n <= 9 else 4 if n <= 16 else 5 if n <= 30 else 6 if n <= 48 else 7
    w = (W - 2 * PAD - (cols - 1) * GAP) // cols
    linhas = (n + cols - 1) // cols
    H = CAB + linhas * (w + GAP) - GAP + PAD + 70
    im = fundo(H)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, CAB - 24], fill=VERMELHO)
    d.rectangle([0, CAB - 30, W, CAB - 24], fill=marca.DESTAQUE)
    cx = W // 2
    logo = marca.logo(280, 170)
    if logo is not None:
        y = (CAB - 30 - logo.height) // 2
        marca.sombra_de(im, logo, PAD, y)
        im.alpha_composite(logo, (PAD, y))
        cx = (PAD + logo.width + W) // 2
    d = ImageDraw.Draw(im)
    mes, dia = loja.dia_mes(data)
    d.text((cx, 78), "ÚLTIMA CHANCE", font=loja.fonte_titulo(110), fill="white", anchor="mm")
    d.text((cx, 170), f"SAI ÀS 21H  •  LOJA DE {mes} {dia}", font=loja.fonte_titulo(46), fill=marca.DESTAQUE, anchor="mm")

    caixas = []
    for i in range(n):
        lin, col = divmod(i, cols)
        na_linha = min(cols, n - lin * cols)
        x0 = (W - (na_linha * w + (na_linha - 1) * GAP)) // 2      # ultima linha centralizada
        caixas.append((x0 + col * (w + GAP), CAB + lin * (w + GAP), w, w))
    marca.sombra_quadros(im, caixas, cor=DEGRADE)
    for c, (x, y, _, _) in zip(cartoes, caixas):
        loja.tile_quadro(im, c, x, y, w, w, QUADRO, imagens.get(c["img"]), vb, False,
                         degrade=DEGRADE, selo_cor=(30, 32, 38), riscado=(185, 188, 195))
    d = ImageDraw.Draw(im)
    d.text((W // 2, H - 36), "USE O CÓDIGO LORIVAS", font=loja.fonte_titulo(34), fill=marca.DESTAQUE, anchor="mm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


CHAMADA = "💎 Quer garantir antes de sair? Compre seus V-Bucks comigo 👇"


def legenda(secoes, n, data, chamada=True):
    nomes = [s["nome"] for s in secoes]
    if len(nomes) > 8:
        nomes = nomes[:8] + [f"mais {len(nomes) - 8}"]
    texto = ", ".join(nomes[:-1]) + " e " + nomes[-1] if len(nomes) > 1 else nomes[0]
    itens = f"{n} item sai" if n == 1 else f"{n} itens saem"
    return (marca.emojis("🚨", {"🚨": "alarm"}) + f" <b>Última chance | Loja de {data}</b>\n\n"
            f"{html.escape(texto)}\n"
            f"{itens} às 21h (horário de Brasília)"
            + (f"\n\n{CHAMADA}" if chamada else ""))


SLIDES = []                      # as imagens que foram ao Telegram (para o Drive)


def enviar(cartoes, imagens, vb, data, saindo):
    """Album com os slides da arte nova (robos/estudio.py) e o botao logo abaixo; se falhar, a imagem unica antiga."""
    botao = (loja.TEXTO_BOTAO, loja.CONTATO_URL)
    if not os.environ.get("ARTE_ANTIGA"):
        try:
            mes, dia = loja.dia_mes(data)
            slides = estudio.ultima_chance(cartoes, mes, dia, imagens, vb, loja.eh_largo, loja.preco)
            SLIDES[:] = slides
            if len(slides) == 1:
                return [loja.enviar_foto(slides[0], legenda(saindo, len(cartoes), data), botao=botao)]
            ids = loja.enviar_album(slides, legenda(saindo, len(cartoes), data, chamada=False))
            if not ids:
                raise RuntimeError("o Telegram nao aceitou o album")
        except Exception as e:
            print("arte nova falhou (uso a antiga):", repr(e))
        else:
            try:
                ids.append(loja.enviar_texto(CHAMADA, botao=botao, mudo=True))
            except Exception as e:
                print("o album foi, mas a mensagem do botao falhou:", repr(e))
            return ids
    antiga = grade(cartoes, imagens, vb, data)
    SLIDES[:] = [antiga]
    return [loja.enviar_foto(antiga, legenda(saindo, len(cartoes), data), botao=botao)]


def main():
    forcar = bool(os.environ.get("FORCAR"))
    dados = loja.buscar_loja()
    data_loja = dados["date"][:10]
    ult_data, ult_ids = ler_estado()
    if ult_data == data_loja and not forcar:
        print("ultima chance de hoje ja enviada"); return
    secoes = loja.marcar_secoes(loja.agrupar_secoes(dados["entries"]), data_loja)
    saindo = [s for s in secoes if s.get("ultimo")]
    cartoes = [c for s in saindo for c in loja.montar_cartoes(s["entradas"])]
    print(f"loja de {data_loja}: {len(secoes)} secoes, {len(saindo)} saindo, {len(cartoes)} itens")
    if not cartoes:
        print("nenhuma secao sai hoje; nada a postar"); return
    urls = list({c["img"] for c in cartoes if c["img"]})
    with ThreadPoolExecutor(16) as ex:
        imagens = dict(zip(urls, ex.map(loja.baixar, urls)))
    vb = loja.baixar(dados.get("vbuckIcon") or "https://fortnite-api.com/images/vbuck.png")
    data = loja.data_brasilia(dados)
    ids = enviar(cartoes, imagens, vb, data, saindo)
    json.dump({"date": data_loja, "ids": ids}, open(ESTADO, "w"))
    try:
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import entrega
        dia_br = f"{data_loja[8:10]}-{data_loja[5:7]}-{data_loja[:4]}"
        entrega.guardar(("Lorivas", "Loja Fortnite", dia_br, "Ultima chance Telegram"),
                        [(f"{i:02d}.jpg", j) for i, j in enumerate(SLIDES, 1)],
                        entrega.limpo(legenda(saindo, len(cartoes), data, chamada=False)))
    except Exception as e:
        print("ATENCAO: ultima chance nao foi para o Drive:", repr(e))
    print("ultima chance enviada:", len(saindo), "colecoes em", len(ids), "mensagens")
    if APAGAR_ANTERIOR and ult_ids:
        loja.apagar_mensagens(ult_ids)


if __name__ == "__main__":
    main()
