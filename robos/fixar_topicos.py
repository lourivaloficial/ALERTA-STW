"""Envia e FIXA a mensagem de apresentacao de cada sala (topico) do grupo. Roda so por botao (Run workflow).

Antes de enviar, confere se o bot pode fixar; se nao puder, avisa o dono no privado e NAO envia nada.
Texto puro, sem marcacao. Guarda o numero de cada mensagem em estado/fixadas.json: a limpeza da sala Alertas
(alertas.py) nunca apaga esses numeros. Rodar de novo com o mesmo texto nao repete; com texto novo troca a antiga.
Salas sem numero em topicos.json sao puladas e listadas no final. bate_papo = 1 e a sala Geral."""
import aviso
import json, os, urllib.request

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")
ESTADO = "estado/fixadas.json"

TEXTOS = {
    "alertas": """🚨 Aqui saem os alertas do Salve o Mundo todo dia por volta das 21h, completos: líder mítico, sobreviventes, heróis, defensores, missões 4x e V-Bucks quando tiver.

Quando vier plano lendário de arma ou armadilha no alerta, ele aparece aqui também.

Essa sala é só pros alertas, então ela é limpa a cada lote novo pra ficar fácil de achar o do dia.""",
    "noticias": """📰 Notícias e vazamentos do Fortnite aqui, perto do tempo real, sempre com imagem ou vídeo.

Confirmado só quando a Epic ou a loja real confirmam. Vazamento sai marcado como não confirmado, com a fonte nomeada. Informação errada aqui não entra.

Considere usar o code LORIVAS para fortalecer ✨""",
    "loja": """🛒 Aqui sai a loja do Fortnite todo dia às 21h, completa, seção por seção, e o aviso de última chance do que vai sair.

Viu alguma skin que curtiu? Considere usar o code LORIVAS para fortalecer ✨""",
    "venda": """💰 Aqui fica só a tabela de V-Bucks e as vendas do grupo, pra não misturar com as outras salas.

Chama no privado pra comprar e confere a tabela mais recente aqui na sala antes de fechar.

E na loja do jogo, código lorivas 💜 Obrigado de coração a quem usa, é isso que mantém o projeto vivo.""",
    "parcerias": """🤝 Aqui ficam as parcerias do grupo: divulgação de quem apoia o projeto e de criadores parceiros.

Quer divulgar seu canal ou fechar parceria? Chama o Lourival no privado antes de postar. Spam sem combinar sai da sala.""",
    "bate_papo": """💬 Sala livre pra conversar de Fortnite e do que mais quiserem, sem poluir as outras salas.

Respeito com todo mundo, nada de spam nem link estranho. Loja, alertas e notícias ficam nas salas do lado.

Me segue lá também: Instagram e Threads @lorivasbr. Na loja do jogo, código lorivas 💜""",
    "jogos_gratis": """🎮 Aqui sai o jogo grátis da Epic Games.

No evento de Natal é 1 jogo por dia às 13h, com 24h pra resgatar. Não deixa pra depois, porque perdeu o prazo, perdeu o jogo.""",
}
def api(metodo, **campos):
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{metodo}", data=json.dumps(campos).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read().decode())["result"]


def avisar_dono(texto, chave=None):
    if aviso.ja_foi(texto, chave):
        print("aviso ja mandado hoje:", texto); return
    try:
        dono = next(a["user"]["id"] for a in api("getChatAdministrators", chat_id=CHAT) if a["status"] == "creator")
        api("sendMessage", chat_id=dono, text=texto)
        aviso.anotar(texto, chave)
    except Exception as e:
        print("nao consegui avisar o dono:", repr(e))


def pode_fixar():
    eu = api("getMe")["id"]
    m = api("getChatMember", chat_id=CHAT, user_id=eu)
    return m["status"] == "creator" or bool(m.get("can_pin_messages")), m


def main():
    if not (TOKEN and CHAT):
        raise SystemExit("faltam TELEGRAM_TOKEN e TELEGRAM_CHAT_ID")
    ok, membro = pode_fixar()
    if not ok:
        print("o bot NAO pode fixar mensagens:", membro.get("status"))
        avisar_dono("⚠️ Não fixei as mensagens das salas: o bot não tem a permissão de fixar mensagens no grupo. "
                    "Dê essa permissão ao bot nos administradores e rode de novo. Não enviei nada.")
        raise SystemExit(1)
    salas = json.load(open("topicos.json", encoding="utf-8"))
    try:
        estado = json.load(open(ESTADO, encoding="utf-8"))
    except (OSError, ValueError):
        estado = {}
    feitas, puladas = [], []
    for sala, texto in TEXTOS.items():
        topico = salas.get(sala)
        if not topico:
            puladas.append(sala); continue
        antigo = estado.get(sala) or {}
        if antigo.get("texto") == texto:
            print(sala, ": ja esta fixada com este texto"); continue
        extra = {} if int(topico) == 1 else {"message_thread_id": int(topico)}      # sala Geral = sem numero de sala
        msg = api("sendMessage", chat_id=CHAT, text=texto, **extra)
        try:
            api("pinChatMessage", chat_id=CHAT, message_id=msg["message_id"], disable_notification=True)
        except Exception as e:
            print("enviou mas nao fixou", sala, repr(e))
            avisar_dono(f"⚠️ Enviei o texto da sala {sala}, mas não consegui fixar ({e}). Fixe à mão ou ajuste a permissão.")
        if antigo.get("id"):                                   # troca a antiga: desafixa e apaga
            for metodo in ("unpinChatMessage", "deleteMessage"):
                try:
                    api(metodo, chat_id=CHAT, message_id=antigo["id"])
                except Exception as e:
                    print("antiga:", metodo, repr(e))
        estado[sala] = {"id": msg["message_id"], "texto": texto}
        feitas.append(sala)
        os.makedirs("estado", exist_ok=True)
        json.dump(estado, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("FIXADAS:", feitas or "nenhuma")
    print("PULADAS (sem numero de sala em topicos.json):", puladas)


if __name__ == "__main__":
    main()
