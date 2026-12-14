"""Repassa ao Telegram os anuncios oficiais do Fortnite que caem no canal #noticias do Discord do dono
(canal que "segue" os anuncios da Epic). Texto traduzido, com as imagens e o video anexados na mensagem.
Mensagem ENCAMINHADA para o canal e teste: vai so no privado do dono.

Teste sem enviar:  python robos/discord_noticias.py teste mensagem.json
"""
import html, json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
import fortnews

TOKEN = os.environ.get("DISCORD_TOKEN", "")
CANAL_ALERTAS = os.environ.get("DISCORD_CHANNEL_ID", "")    # so serve para achar o servidor
NOME_CANAL = "noticias"
ESTADO = "estado/discord_estado.json"
UA = {"User-Agent": "DiscordBot (alertas-stw, 1.0)"}
BRT = timezone(timedelta(hours=-3))
LIMITE_MB = 49            # o bot do Telegram aceita ate 50 MB
MAX_POR_VEZ = 5
GENERICAS = {"drop", "island", "trailer", "reload", "battle", "royale", "season", "chapter", "doctor", "into"}


def api(caminho):
    req = urllib.request.Request("https://discord.com/api/v10/" + caminho,
                                 headers={**UA, "Authorization": "Bot " + TOKEN})
    return json.loads(fortnews.abrir(req, 30).decode())


def achar_canal():
    servidor = api(f"channels/{CANAL_ALERTAS}")["guild_id"]
    for c in api(f"guilds/{servidor}/channels"):
        if c.get("name") == NOME_CANAL and c.get("type") in (0, 5):
            return c["id"]
    raise RuntimeError(f"canal #{NOME_CANAL} nao encontrado no servidor")


def assunto(texto):
    """Nomes proprios do texto em ingles, para nao mandar o mesmo trailer duas vezes."""
    return sorted(fortnews.nomes_proprios(texto) - GENERICAS)


def video_ja_saiu(palavras, quando, videos):
    """True se um video do mesmo assunto ja foi enviado ha menos de 3 horas desta mensagem."""
    return any(set(palavras) & set(p) and abs(quando - datetime.fromisoformat(d)) <= timedelta(hours=3)
               for p, d in videos)


def limpar(texto):
    """Tira as marcacoes do Discord (emojis do servidor, mencoes, links) e converte os horarios."""
    def hora(m):
        d = datetime.fromtimestamp(int(m[1]), BRT)
        return f"{d:%d/%m} às {d:%Hh%M}".replace("h00", "h") + " (horário de Brasília)"
    t = re.sub(r"<t:(\d+)(?::\w)?>", hora, texto or "")
    t = re.sub(r"<a?:\w+:\d+>|<[@#][!&]?\d+>|@everyone|@here", "", t)
    t = re.sub(r"\[([^\]]+)\]\(<?https?://[^)]+\)", r"\1", t)
    t = re.sub(r"<?https?://\S+>?", "", t)
    t = re.sub(r"\*\*|__|~~|\|\||`", "", t)
    t = re.sub(r"(?m)^\s*(#{1,3}|-#|>)\s+", "", t)
    t = re.sub(r"(?m)^\s*[-*]\s+", "• ", t)
    linhas = [" ".join(l.split()) for l in t.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()


def traduzir_linhas(texto):
    """Traduz linha por linha para manter o formato. Devolve (texto, deu_certo)."""
    saida, certo = [], True
    for l in texto.split("\n"):
        marca = "• " if l.startswith("• ") else ""
        t, ok = fortnews.traduzir(l[len(marca):]) if l else ("", True)
        certo = certo and ok
        saida.append(marca + t)
    return "\n".join(saida), certo


def legenda(texto):
    rodape = "\n\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!"
    linhas = texto.split("\n")
    while len(linhas) > 1 and len("\n".join(linhas)) > 880:
        linhas.pop()
    titulo, resto = linhas[0][:200], "\n".join(linhas[1:]).strip()
    corpo = f"🚨 <b>{html.escape(titulo)}</b>" + (f"\n\n{html.escape(resto)}" if resto else "")
    return corpo + rodape


def midias(msg):
    """(url_do_video ou None, [urls das imagens]) a partir dos anexos e dos cartoes da mensagem."""
    video, imagens = None, []
    for a in msg.get("attachments", []):
        tipo = a.get("content_type") or ""
        if tipo.startswith("video/") and a.get("size", 0) <= LIMITE_MB * 1024 * 1024:
            video = video or a["url"]
        elif tipo.startswith("image/"):
            imagens.append(a["url"])
    if not imagens and not video:
        for e in msg.get("embeds", []):
            u = (e.get("image") or e.get("thumbnail") or {}).get("url")
            if u:
                imagens.append(u)
    return video, imagens[:10]


def texto_da_mensagem(msg):
    if msg.get("content"):
        return limpar(msg["content"])
    partes = [p for e in msg.get("embeds", []) for p in (e.get("title"), e.get("description")) if p]
    return limpar("\n".join(partes))


def dono():
    """Id do dono do grupo, para os testes irem so no privado dele."""
    url = (f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/getChatAdministrators"
           f"?chat_id={fortnews.TELEGRAM_CHAT_ID}")
    admins = json.loads(fortnews.abrir(urllib.request.Request(url), 30).decode())["result"]
    return next(a["user"]["id"] for a in admins if a["status"] == "creator")


def enviar(video, imagens, texto_final):
    if video:
        req = urllib.request.Request(video, headers=UA)
        fortnews.enviar_mp4(fortnews.abrir(req, 120), texto_final)
        return
    jpgs = []
    for u in imagens:
        im = fortnews.baixar(u)
        if im is not None:
            jpgs.append(fortnews.foto_limpa(im, None))
    fortnews.enviar(jpgs, texto_final)


def ler(caminho):
    try:
        return json.load(open(caminho))
    except Exception:
        return {}


def gravar(estado):
    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)


def main():
    if not TOKEN or not CANAL_ALERTAS:
        print("sem as chaves do Discord")
        return
    estado = ler(ESTADO)
    if not estado:                       # primeira vez: marca onde esta e nao envia o que ja passou
        canal = achar_canal()
        ultimas = api(f"channels/{canal}/messages?limit=1")
        gravar({"canal": canal, "ultimo": ultimas[0]["id"] if ultimas else "0"})
        print("canal encontrado; a partir de agora os anuncios novos serao enviados")
        return
    msgs = api(f"channels/{estado['canal']}/messages?limit=20&after={estado['ultimo']}")
    do_youtube = ler(fortnews.ESTADO).get("video_titulos", [])
    for msg in sorted(msgs, key=lambda m: int(m["id"]))[:MAX_POR_VEZ]:
        teste = bool(msg.get("message_snapshots"))   # encaminhada a mao no Discord = teste, vai so no privado
        if teste:
            msg = {**msg["message_snapshots"][0]["message"], "id": msg["id"], "timestamp": msg["timestamp"]}
        original = texto_da_mensagem(msg)
        video, imagens = midias(msg)
        quando = datetime.fromisoformat(msg["timestamp"])
        if not original and not video and not imagens:
            print("mensagem vazia (confira a permissao Message Content Intent do bot):", msg["id"])
        elif video and not teste and video_ja_saiu(assunto(original), quando, do_youtube):
            print("o trailer ja saiu pelo YouTube:", msg["id"])
        else:
            texto, ok = traduzir_linhas(original or "Novidade no Fortnite")
            if not ok:
                falhas = estado.setdefault("tentativas", {})
                falhas[msg["id"]] = falhas.get(msg["id"], 0) + 1
                if falhas[msg["id"]] < 3:
                    gravar(estado)
                    print("sem traducao, tento na proxima vez:", msg["id"])
                    return
            grupo = fortnews.TELEGRAM_CHAT_ID
            if teste:
                fortnews.TELEGRAM_CHAT_ID = dono()
            try:
                enviar(video, imagens, legenda(texto))    # se falhar, o estado nao anda e tenta de novo
            finally:
                fortnews.TELEGRAM_CHAT_ID = grupo
            if video and not teste:
                estado["videos"] = (estado.get("videos", []) + [[assunto(original), msg["timestamp"]]])[-30:]
            print("anuncio enviado:", msg["id"])
        estado["ultimo"] = msg["id"]
        estado.pop("tentativas", None)
        gravar(estado)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "teste":
        sys.stdout.reconfigure(encoding="utf-8")
        m = json.load(open(sys.argv[2], encoding="utf-8"))
        print(midias(m), assunto(texto_da_mensagem(m)))
        print(legenda(traduzir_linhas(texto_da_mensagem(m))[0]))
    else:
        main()
