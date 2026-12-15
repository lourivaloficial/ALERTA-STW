"""Publicacao pelo privado: o dono encaminha um post ao bot (ele escreve um anuncio nosso, redator.py) ou
manda foto/video com a propria frase; o bot devolve a previa com os botoes Publicar e Descartar, e so o que ele tocar em Publicar vai para o grupo.
So obedece ao dono (criador do grupo). Fica escutando no privado.yml, para responder na hora.
"""
import json, os, re, time, urllib.request
from datetime import datetime
import assuntos
import discord_noticias as discord
import fortnews
import insta_post
import marca
import noticias
import redator
import tarja

ESTADO = "estado/privado_estado.json"
TIPOS = ["message", "callback_query"]


def botoes(extra=""):
    return {"inline_keyboard": [[{"text": "✅ Publicar", "callback_data": "publicar" + extra},
                                 {"text": "❌ Descartar", "callback_data": "descartar"}]]}


AJUDA = ("⚠️ Não publiquei nada: só aceito mensagem com imagem ou vídeo. "
         "Mande a imagem (ou encaminhe o post) com o texto como legenda; eu escrevo o anúncio e você "
         "vê a prévia antes de publicar.")


def tg(metodo, **campos):
    req = urllib.request.Request(f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/{metodo}",
                                 data=json.dumps(campos).encode(), headers={"Content-Type": "application/json"})
    return json.loads(fortnews.abrir(req, 60, tentativas=2).decode())["result"]


def tentar(metodo, **campos):
    """Para o que pode falhar sem problema (ex.: responder um toque antigo num botao)."""
    try:
        tg(metodo, **campos)
    except Exception as e:
        print(metodo, "falhou:", e)


def arrumar(texto):
    """Separa o titulo (primeira frase) do resto, se veio tudo numa linha so."""
    t = (texto or "").strip()
    if "\n" not in t:
        t = re.sub(r"(?<=[.!?:])\s+", "\n", t, count=1)
    linhas = t.split("\n")
    linhas[0] = linhas[0].rstrip(" :.")
    if len(linhas) > 1:
        linhas[1] = linhas[1][:1].upper() + linhas[1][1:]
    return "\n".join(linhas)


def baixar_foto(ident):
    caminho = tg("getFile", file_id=ident)["file_path"]
    url = f"https://api.telegram.org/file/bot{fortnews.TELEGRAM_TOKEN}/{caminho}"
    return fortnews.abrir(urllib.request.Request(url), 60, tentativas=2)


def enviar_arquivos(metodo, campos, arquivos):
    """Envio com imagens junto (as com tarja). arquivos: lista de (nome, jpg)."""
    corpo, tipo = noticias.multipart(campos, arquivos)
    req = urllib.request.Request(f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/{metodo}", data=corpo,
                                 headers={"Content-Type": tipo})
    return json.loads(fortnews.abrir(req, 120, tentativas=2).decode())["result"]


def previa(msgs, dono):
    """msgs: uma mensagem, ou todas as fotos e videos de um album (a frase vem em uma delas)."""
    midias = [("photo", m["photo"][-1]["file_id"]) if m.get("photo") else ("video", m["video"]["file_id"])
              for m in msgs if m.get("photo") or m.get("video")]
    if not midias:
        tg("sendMessage", chat_id=dono, text=AJUDA)
        return
    frase = next((m["caption"] for m in msgs if m.get("caption")), "")
    tg("sendMessage", chat_id=dono, text="⏳ Recebi! Estou preparando a prévia, aguarde.")
    fotos = [arquivo for tipo, arquivo in midias if tipo == "photo"]
    # post de outro (encaminhado) ou sem frase: o bot escreve. Frase digitada pelo dono vai como esta.
    # Post copiado (sem a marca de encaminhado) tambem: texto com @, #, link ou muito longo e de outro canal.
    de_outro = bool(re.search(r"@\w|#\w|https?://|t\.me/|www\.", frase)) or len(frase) > 400
    escrever = not frase or de_outro or any(m.get("forward_origin") for m in msgs)
    if escrever:
        if not redator.CHAVE:
            tg("sendMessage", chat_id=dono, text="Ainda não sei escrever sozinho: falta guardar a chave "
                                                  "GEMINI_KEY nos Secrets do GitHub.")
            return
        if not frase and not fotos:
            tg("sendMessage", chat_id=dono, text="Vídeo sem texto eu não consigo ler. Escreva uma frase embaixo.")
            return
        frase, era_print = redator.escrever(frase, [baixar_foto(f) for f in fotos[:3]])
        if era_print:
            tg("sendMessage", chat_id=dono, text="⚠️ Essa imagem parece um print de tela e apareceria assim "
                                                  "no grupo. O melhor é encaminhar o post ou mandar só a arte.")
    texto = arrumar(frase)
    if len(texto) > 880 or len(texto.split("\n")[0]) > 200:
        tg("sendMessage", chat_id=dono, text="Texto grande demais. Mande de novo mais curto.")
        return
    legenda = {"caption": discord.legenda(texto), "parse_mode": "HTML"}
    legenda = marca.nos_campos(legenda, {"🚨": "noticias"})
    estilo = discord.ler(ESTADO).get("publicados", 0)       # os tres estilos de tarja se revezam
    prontas = {n: tarja.fazer(baixar_foto(arquivo), estilo)     # video vai como veio
               for n, (tipo, arquivo) in enumerate(midias) if tipo == "photo"}
    if len(midias) == 1:
        tipo, arquivo = midias[0]
        if tipo == "photo":
            enviar_arquivos("sendPhoto", {"chat_id": dono, "reply_markup": json.dumps(botoes()), **legenda},
                            [("photo", prontas[0])])
        else:
            tg("sendVideo", chat_id=dono, reply_markup=botoes(), video=arquivo, **legenda)
        return
    album = [{"type": tipo, "media": f"attach://f{n}" if n in prontas else arquivo}
             for n, (tipo, arquivo) in enumerate(midias)]
    album[0].update(legenda)
    ids = [m["message_id"] for m in enviar_arquivos("sendMediaGroup", {"chat_id": dono, "media": json.dumps(album)},
                                                     [(f"f{n}", jpg) for n, jpg in prontas.items()])]
    tg("sendMessage", chat_id=dono, text="Essa é a prévia. Publicar no grupo?",      # album nao aceita botoes
       reply_to_message_id=ids[0], reply_markup=botoes(f":{ids[0]}-{ids[-1]}"))


def para_o_instagram(dono, ids, legenda):
    """Manda ao dono, como arquivo, a imagem original com a logo e a legenda para copiar."""
    titulo, texto = insta_post.partes(legenda)
    if insta_post.VENDA.search(legenda):
        tg("sendMessage", chat_id=dono, text="Não fiz a arte do Instagram: o texto fala de venda.")
        return
    fotos = []
    for i in ids[:10]:                             # o encaminhamento devolve o arquivo; apago em seguida
        m = tg("forwardMessage", chat_id=dono, from_chat_id=dono, message_id=i, disable_notification=True)
        tentar("deleteMessage", chat_id=dono, message_id=m["message_id"])
        if m.get("photo"):
            fotos.append(m["photo"][-1]["file_id"])
    if not fotos:
        return
    for n, ident in enumerate(fotos, 1):
        jpg = insta_post.arte(tarja.tirar(baixar_foto(ident)))
        corpo, tipo = noticias.multipart({"chat_id": dono}, [("document", jpg)])
        url = f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/sendDocument"
        fortnews.abrir(urllib.request.Request(url, data=corpo, headers={"Content-Type": tipo}), 120, tentativas=2)
    tg("sendMessage", chat_id=dono, text="📸 Instagram e Threads. Legenda para copiar:")
    tg("sendMessage", chat_id=dono, text=insta_post.legenda(titulo, texto))


def toque(cb, dono, feitos):
    msg = cb.get("message") or {}
    ident = msg.get("message_id")
    tentar("answerCallbackQuery", callback_query_id=cb["id"])
    if not ident or ident in feitos or not msg.get("reply_markup"):
        return
    feitos.add(ident)
    acao, _, album = cb.get("data", "").partition(":")
    if acao == "publicar":
        tentar("sendMessage", chat_id=dono, text="⏳ Publicando no grupo, aguarde.")
        if album:
            primeiro, ultimo = map(int, album.split("-"))
            tg("copyMessages", chat_id=fortnews.TELEGRAM_CHAT_ID, from_chat_id=dono,
               message_ids=list(range(primeiro, ultimo + 1)))
            post = msg.get("reply_to_message") or {}
            ids = list(range(primeiro, ultimo + 1))
        else:
            tg("copyMessage", chat_id=fortnews.TELEGRAM_CHAT_ID, from_chat_id=dono, message_id=ident)
            post = msg
            ids = [ident]
        estado = discord.ler(ESTADO)       # anota o assunto para os outros robos nao repetirem
        texto = post.get("caption") or post.get("text") or ""
        titulo = texto.split("\n")[0]
        assuntos.anotar(estado, titulo, video=bool(post.get("video")))
        if post.get("photo"):
            estado["publicados"] = estado.get("publicados", 0) + 1
        json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
        aviso = f"✅ Publicado no grupo às {datetime.now(discord.BRT):%Hh%M}."
    else:
        aviso = "❌ Descartado. Nada foi para o grupo."
    tentar("editMessageReplyMarkup", chat_id=dono, message_id=ident)
    tentar("sendMessage", chat_id=dono, text=aviso, reply_to_message_id=ident)
    if acao == "publicar":
        try:
            para_o_instagram(dono, ids, post.get("caption", ""))
        except Exception as e:                     # o post no grupo ja saiu: so a arte falhou
            print("arte do instagram falhou:", e)
            tentar("sendMessage", chat_id=dono, text="Não consegui fazer a arte do Instagram deste post.")


def ler_novidades(espera):
    novas = tg("getUpdates", timeout=espera, allowed_updates=TIPOS)
    if any((u.get("message") or {}).get("media_group_id") for u in novas):
        time.sleep(3)                          # espera o resto do album chegar
        novas = tg("getUpdates", timeout=0, allowed_updates=TIPOS)
    return novas


def atender(novidades, dono, feitos):
    blocos = []                                # as partes de um album chegam como mensagens separadas
    for u in novidades:
        album = (u.get("message") or {}).get("media_group_id")
        if album and blocos and (blocos[-1][-1].get("message") or {}).get("media_group_id") == album:
            blocos[-1].append(u)
        else:
            blocos.append([u])
    for bloco in blocos:
        msg, cb = bloco[0].get("message"), bloco[0].get("callback_query")
        try:
            if cb and cb["from"]["id"] == dono:
                toque(cb, dono, feitos)
            elif msg and msg["chat"]["type"] == "private" and msg["from"]["id"] == dono:
                previa([u["message"] for u in bloco], dono)
        except Exception as e:                     # nao repete sozinho: o dono manda de novo
            print("falhou:", e)
            tentar("sendMessage", chat_id=dono, text="Não consegui fazer isso. Mande de novo, por favor.")
        tg("getUpdates", offset=bloco[-1]["update_id"] + 1, limit=1, timeout=0,     # marca como lido
           allowed_updates=TIPOS)


def main():
    if not fortnews.TELEGRAM_TOKEN:
        print("sem a chave do Telegram")
        return
    escutar = int(os.environ.get("ESCUTAR") or 0)
    if not 7 <= datetime.now(discord.BRT).hour < 24:
        escutar = 0                            # de madrugada so olha uma vez
    fim = time.time() + escutar
    dono, feitos = None, set()
    while True:
        try:
            novidades = ler_novidades(max(0, min(50, int(fim - time.time()))))
            if novidades:
                dono = dono or discord.dono()
                atender(novidades, dono, feitos)
        except Exception as e:
            print("falha ao escutar:", e)
            time.sleep(5)
        if time.time() >= fim:
            return


if __name__ == "__main__":
    main()
