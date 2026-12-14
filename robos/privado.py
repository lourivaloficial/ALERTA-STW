"""Publicacao pelo privado: o dono encaminha um post ao bot (ele escreve um anuncio nosso, redator.py) ou
manda foto/video com a propria frase; o bot devolve a previa com os botoes Publicar e Descartar, e so o que ele tocar em Publicar vai para o grupo.
So obedece ao dono (criador do grupo). Roda junto com o robo de noticias.
"""
import json, re, urllib.request
import assuntos
import discord_noticias as discord
import fortnews
import marca
import redator

def botoes(extra=""):
    return {"inline_keyboard": [[{"text": "✅ Publicar", "callback_data": "publicar" + extra},
                                 {"text": "❌ Descartar", "callback_data": "descartar"}]]}


AJUDA = ("Encaminhe um post para mim (ou mande a imagem dele) que eu escrevo o anúncio. "
         "Você vê a prévia e decide se publica.")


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


def previa(msgs, dono):
    """msgs: uma mensagem, ou todas as fotos e videos de um album (a frase vem em uma delas)."""
    midias = [("photo", m["photo"][-1]["file_id"]) if m.get("photo") else ("video", m["video"]["file_id"])
              for m in msgs if m.get("photo") or m.get("video")]
    if not midias:
        tg("sendMessage", chat_id=dono, text=AJUDA)
        return
    frase = next((m["caption"] for m in msgs if m.get("caption")), "")
    fotos = [arquivo for tipo, arquivo in midias if tipo == "photo"]
    # post de outro (encaminhado) ou sem frase: o bot escreve. Frase digitada pelo dono vai como esta.
    escrever = not frase or any(m.get("forward_origin") for m in msgs)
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
    if len(midias) == 1:
        tipo, arquivo = midias[0]
        metodo = "sendPhoto" if tipo == "photo" else "sendVideo"
        tg(metodo, chat_id=dono, reply_markup=botoes(), **{tipo: arquivo}, **legenda)
        return
    album = [{"type": tipo, "media": arquivo} for tipo, arquivo in midias]
    album[0].update(legenda)
    ids = [m["message_id"] for m in tg("sendMediaGroup", chat_id=dono, media=album)]
    tg("sendMessage", chat_id=dono, text="Essa é a prévia. Publicar no grupo?",      # album nao aceita botoes
       reply_to_message_id=ids[0], reply_markup=botoes(f":{ids[0]}-{ids[-1]}"))


def toque(cb, dono, feitos):
    msg = cb.get("message") or {}
    ident = msg.get("message_id")
    tentar("answerCallbackQuery", callback_query_id=cb["id"])
    if not ident or ident in feitos or not msg.get("reply_markup"):
        return
    feitos.add(ident)
    acao, _, album = cb.get("data", "").partition(":")
    if acao == "publicar":
        if album:
            primeiro, ultimo = map(int, album.split("-"))
            tg("copyMessages", chat_id=fortnews.TELEGRAM_CHAT_ID, from_chat_id=dono,
               message_ids=list(range(primeiro, ultimo + 1)))
            post = msg.get("reply_to_message") or {}
        else:
            tg("copyMessage", chat_id=fortnews.TELEGRAM_CHAT_ID, from_chat_id=dono, message_id=ident)
            post = msg
        estado = discord.ler(discord.ESTADO)       # anota o assunto para os outros robos nao repetirem
        if estado:
            titulo = post.get("caption", "").split("\n")[0]
            assuntos.anotar(estado, titulo, video=bool(post.get("video")))
            discord.gravar(estado)
        aviso = "✅ Publicado no grupo."
    else:
        aviso = "❌ Descartado. Nada foi para o grupo."
    tentar("editMessageReplyMarkup", chat_id=dono, message_id=ident)
    tentar("sendMessage", chat_id=dono, text=aviso, reply_to_message_id=ident)


def main():
    if not fortnews.TELEGRAM_TOKEN:
        print("sem a chave do Telegram")
        return
    novidades = tg("getUpdates", timeout=0, allowed_updates=["message", "callback_query"])
    if not novidades:
        return
    dono = discord.dono()
    feitos = set()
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
           allowed_updates=["message", "callback_query"])
    print("privado:", len(novidades), "atualizacoes")


if __name__ == "__main__":
    main()
