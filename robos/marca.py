"""Cores e logo da marca Lorivas (azul e branco), usadas por todos os robos."""
import html
import json
import os
import re
import unicodedata
from PIL import Image, ImageDraw, ImageFilter, ImageOps

PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte")   # imagens e fontes

# Desde 18/12/2026 a sala de Noticias so recebe o que o Muse deixou pronto (postar.txt, pelo postador.py).
# Os robos antigos de noticia continuam coletando (estado e copia no Drive), mas nao postam direto no grupo.
# Para religar de emergencia: variavel NOTICIA_DIRETA=1 no workflow.
NOTICIA_DIRETA = os.environ.get("NOTICIA_DIRETA") == "1"


def sem_post_direto(o_que=""):
    """True quando o robo NAO pode postar noticia direto no grupo (e avisa no log)."""
    if NOTICIA_DIRETA:
        return False
    print("post direto desligado (so o postador do Muse posta na sala de Noticias):", o_que[:80])
    return True

AZUL_CLARO = (0, 178, 250)     # meio do fundo
AZUL = (0, 62, 216)            # bordas do fundo
MARINHO = (0, 28, 100)         # contorno das letras e texto sobre branco
CARTAO = (0, 38, 134)          # quadros escuros
CARTAO_CLARO = (0, 50, 165)    # linhas dos alertas
BRANCO = (255, 255, 255)
GELO = (222, 239, 255)         # texto secundario
APAGADO = (165, 200, 245)      # preco riscado, fonte da materia
CIANO = (130, 235, 255)        # V-Bucks e classe (o azul antigo sumiria no fundo)
DESTAQUE = (255, 200, 40)      # amarelo de sempre


def fundo(largura, altura, claro=0):
    """Degrade radial da foto do grupo: claro no meio, escuro nas bordas."""
    g = Image.radial_gradient("L").resize((largura, altura), Image.BICUBIC)
    if claro:        # abre o meio claro quando um desenho grande cobre o centro
        g = g.point(lambda v: max(0, v - claro) * 255 // (255 - claro))
    return ImageOps.colorize(g, AZUL_CLARO, AZUL).convert("RGBA")


def logo(largura, altura):
    """logo.png (branca, fundo transparente) no maior tamanho que couber na caixa."""
    try:
        lg = Image.open(os.path.join(PASTA, "logo.png")).convert("RGBA")
    except Exception:
        return None
    return ImageOps.contain(lg, (largura, altura), Image.LANCZOS)


def chave(nome):
    """Nome sem acento, maiuscula e pontuacao, para comparar."""
    sem = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", sem))


def arquivo_da_parceria(nome):
    """Arquivo da logo para essa colecao: mesmo nome, um apelido (apelidos.json) ou o nome dentro do outro."""
    pasta = os.path.join(PASTA, "parcerias")
    try:
        nomes = {chave(f[:-4]): f for f in os.listdir(pasta) if f.lower().endswith(".png")}
        with open(os.path.join(pasta, "apelidos.json"), encoding="utf-8") as f:
            nomes.update({chave(k): v + ".png" for k, v in json.load(f).items()})
    except (OSError, ValueError):
        if not os.path.isdir(pasta):
            return None
    alvo = chave(nome)
    achou = nomes.get(alvo)
    if not achou:                                     # "Star Wars: ..." usa a logo "Star Wars"
        dentro = [k for k in nomes if len(k) >= 4 and f" {k} " in f" {alvo} "]
        achou = nomes[max(dentro, key=len)] if dentro else None
    return os.path.join(pasta, achou) if achou else None


def logo_parceria(nome, largura, altura):
    """Logo oficial da colaboracao (arte/parcerias/), ou None se ainda nao temos."""
    try:
        lg = Image.open(arquivo_da_parceria(nome) or "").convert("RGBA")
    except OSError:
        return None
    lg = ImageOps.contain(lg, (largura, altura), Image.LANCZOS)
    colunas = list(lg.getchannel("A").resize((lg.width, 1), Image.BOX).getdata())
    meio = sum(x * v for x, v in enumerate(colunas)) / max(1, sum(colunas))
    sobra = max(-lg.width // 10, min(lg.width // 10, round(2 * meio - (lg.width - 1))))
    tela = Image.new("RGBA", (lg.width + abs(sobra), lg.height))
    tela.paste(lg, (max(0, -sobra), 0))
    return ImageOps.contain(tela, (largura, altura), Image.LANCZOS)


def mascote(nome, largura, altura):
    """Loribo pronto (pasta mascotes/, criada por mascote.py) no maior tamanho que couber na caixa."""
    try:
        m = Image.open(os.path.join(PASTA, "mascotes", nome + ".png")).convert("RGBA")
    except Exception:
        return None
    return ImageOps.contain(m, (largura, altura), Image.LANCZOS)


def sombra_de(im, figura, x, y, forca=0.4, desfoque=12, desce=10):
    """Sombra leve atras de uma imagem com fundo transparente (logo, personagem)."""
    folga = desfoque * 3
    m = Image.new("L", (figura.width + 2 * folga, figura.height + 2 * folga))
    m.paste(figura.getchannel("A"), (folga, folga))
    m = m.filter(ImageFilter.GaussianBlur(desfoque)).point(lambda v: int(v * forca))
    camada = Image.new("RGBA", im.size, (0, 0, 0, 0))
    camada.paste((0, 12, 60, 255), (x - folga, y - folga + desce), m)
    im.alpha_composite(camada)


def sombra_quadros(im, caixas, raio=16, desce=8, desfoque=10, cor=(0, 12, 60)):
    """Sombra leve embaixo de cada quadro (x, y, largura, altura), para destacar do fundo."""
    m = Image.new("L", im.size)
    d = ImageDraw.Draw(m)
    for x, y, w, h in caixas:
        d.rounded_rectangle([x, y + desce, x + w, y + h + desce], raio, fill=150)
    camada = Image.new("RGBA", im.size, cor + (0,))
    camada.putalpha(m.filter(ImageFilter.GaussianBlur(desfoque)))
    im.alpha_composite(camada)


def borda(tam):
    """Contorno azul-marinho proporcional ao tamanho da letra (usar como **borda(tam))."""
    return {"stroke_width": max(1, round(tam * 0.07)), "stroke_fill": MARINHO}


# ---------- Emojis proprios no Telegram ----------
# emoji comum -> imagem do pacote (codigos em emojis/ids.json, criados por criar_emojis.py)
TROCAS = {"🛍": "loja", "🛒": "loja", "🚨": "alerta", "🔴": "alarm", "💜": "lorivas", "🎁": "gratis",
          "🆕": "uau", "🚀": "uau", "👕": "skins", "👀": "vazamento", "🦙": "lhama",
          "🦸": "heroi", "🧍": "sobrevivente", "💎": "vbucks_vendas", "🎟": "bilhete"}


def emojis(texto, troca=None):
    """Troca emojis comuns pelos do Lorivas (texto HTML). troca muda a imagem de algum: {"🚨": "noticias"}."""
    try:
        with open(os.path.join(PASTA, "emojis", "ids.json"), encoding="utf-8") as f:
            ids = json.load(f)
    except Exception:
        return texto
    mapa = {**TROCAS, **(troca or {})}
    for simbolo in [s for s, nome in mapa.items() if nome == "noticias"]:     # o dono tirou o peixe das noticias
        texto = re.sub(simbolo + "\ufe0f? *", "", texto)
        del mapa[simbolo]
    achar = re.compile("(" + "|".join(mapa) + ")\ufe0f?")

    def novo(m):
        codigo = ids.get(mapa[m[1]])
        return f'<tg-emoji emoji-id="{codigo}">{m[0]}</tg-emoji>' if codigo else m[0]
    partes = re.split(r"(<tg-emoji.*?</tg-emoji>)", texto)          # nao troca o que ja foi trocado
    return "".join(p if p.startswith("<tg-emoji") else achar.sub(novo, p) for p in partes)


def fio(nome, chat_id=None):
    """Sala (topico) do grupo para este tipo de post: {"message_thread_id": N}, ou {} se a sala ainda nao foi
    configurada em topicos.json. So vale para o grupo (nunca para o privado do dono)."""
    try:
        with open(os.path.join(os.path.dirname(PASTA), "topicos.json"), encoding="utf-8") as f:
            numero = json.load(f).get(nome)
    except (OSError, ValueError):
        return {}
    if not numero or (chat_id is not None and str(chat_id) != os.environ.get("TELEGRAM_CHAT_ID", "")):
        return {}
    return {"message_thread_id": int(numero)}


def nos_campos(campos, troca=None):
    """Aplica emojis() no texto e nas legendas de um envio. Texto simples vira HTML (com os simbolos protegidos)."""
    saida = dict(campos)
    for chave in ("text", "caption"):
        if not saida.get(chave):
            continue
        if not saida.get("parse_mode"):
            saida[chave] = html.escape(saida[chave], quote=False)
            saida["parse_mode"] = "HTML"
        saida[chave] = emojis(saida[chave], troca)
    if saida.get("media", "").startswith("["):              # dentro do album, "media" e so o nome do arquivo
        midia = json.loads(saida["media"])
        saida["media"] = json.dumps([nos_campos(item, troca) if item.get("caption") else item for item in midia])
    return saida


def sem_caixa_alta(texto):
    """Titulo que ja chega TODO EM MAIUSCULAS vira texto normal; os outros ficam como estao."""
    if not texto.isupper():
        return texto
    texto = texto.capitalize()
    for nome in ("Fortnite", "Salve o Mundo", "V-Bucks", "Epic Games", "Epic", "LEGO", "Marvel"):
        texto = re.sub(rf"(?i)\b{re.escape(nome)}\b", nome, texto)
    return texto
