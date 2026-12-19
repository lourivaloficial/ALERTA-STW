"""Posta na sala de Noticias o que o Muse deixou pronto no Drive.

Procura em Lorivas/Noticias Fortnite/DD-MM-AAAA/<noticia>/ (hoje e os 2 dias anteriores) as pastas que tem:
  postar.txt   texto final em portugues (o Muse so cria DEPOIS de revisar) - sem ele, nao posta nada
  01.mp4       video (tem prioridade)  ou  01.jpg / 01.png  imagem
Posta uma vez so (estado/postador_estado.json guarda o id de cada pasta ja postada) e nunca sem midia:
sem imagem/video avisa o dono no privado (1 vez) e espera. Usa a chave SO DE LEITURA (GDRIVE_LEITURA).
"""
import html, json, os, re, sys, time, urllib.error, urllib.request, uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
import marca
import assuntos

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
BRT = timezone(timedelta(hours=-3))
ESTADO = "estado/postador_estado.json"
RAIZ = ("Lorivas", "Notícias Fortnite")
DIAS = 3                      # olha hoje e os 2 dias anteriores
ESPERA = 60                   # segundos: o postar.txt precisa estar parado (o Muse pode ainda estar enviando)
LIMITE_VIDEO = 49 * 1024 * 1024
PARADO_MIN = 20               # postar.txt pronto ha mais que isso e sem sair: avisa o dono (1 vez)
SALA = "noticias"


# ---------- Telegram ----------

def api(metodo, campos, arquivos=()):
    b = uuid.uuid4().hex
    corpo = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                     for k, v in campos.items())
    for nome, arquivo, tipo, dados in arquivos:
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{nome}"; filename="{arquivo}"\r\n'
                  f'Content-Type: {tipo}\r\n\r\n').encode() + dados + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    erro = None
    for k in range(3):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=180).read().decode())["result"]
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
            erro = e
        except Exception as e:
            erro = e
        time.sleep(3 * (k + 1))
    raise erro


def enviar(texto, nome_midia, midia):
    """Midia + texto na sala de Noticias. Texto grande demais para legenda (1024) vai em mensagem logo abaixo."""
    base = {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(SALA, TELEGRAM_CHAT_ID)}
    em_legenda = len(texto) <= 1024
    campos = dict(base)
    if em_legenda:
        campos["caption"] = texto
    campos = marca.nos_campos(campos, {"🚨": "noticias"})
    if nome_midia.endswith(".mp4"):
        campos["supports_streaming"] = "true"
        api("sendVideo", campos, [("video", "video.mp4", "video/mp4", midia)])
    else:
        tipo = "image/png" if nome_midia.endswith(".png") else "image/jpeg"
        api("sendPhoto", campos, [("photo", nome_midia, tipo, midia)])
    if not em_legenda:
        api("sendMessage", marca.nos_campos({**base, "text": texto[:4096]}, {"🚨": "noticias"}))


def avisar_dono(texto):
    """Aviso no privado do dono (nunca no grupo)."""
    try:
        def chamar(metodo, corpo):
            req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}",
                                         data=json.dumps(corpo).encode(), headers={"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read().decode())["result"]
        dono = next(a["user"]["id"] for a in chamar("getChatAdministrators", {"chat_id": TELEGRAM_CHAT_ID})
                    if a["status"] == "creator")
        chamar("sendMessage", {"chat_id": dono, "text": texto})
    except Exception as e:
        print("nao consegui avisar o dono:", e)


# ---------- estado ----------

def ler_estado():
    try:
        return json.load(open(ESTADO, encoding="utf-8"))
    except Exception:
        return {}


def gravar_estado(estado):
    os.makedirs(os.path.dirname(ESTADO), exist_ok=True)
    with open(ESTADO, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=1)


# ---------- Drive ----------

def parado_ha(arquivo, agora):
    """Segundos desde a ultima mudanca do arquivo no Drive."""
    quando = datetime.fromisoformat(arquivo["modifiedTime"].replace("Z", "+00:00"))
    return (agora - quando).total_seconds()


def escolher_midia(arquivos):
    """(nome, arquivo) de 01.mp4 > 01.jpg > 01.png, ou None."""
    for nome in ("01.mp4", "01.jpg", "01.png"):
        achado = next((a for a in arquivos if a["name"] == nome), None)
        if achado:
            return nome, achado
    return None


def titulo_da_pasta(nome):
    """'21h07 - Titulo da noticia' -> 'Titulo da noticia' (para o registro de assuntos)."""
    return re.sub(r"^\d{1,2}h\d{2}\s*-\s*", "", nome).strip()


def pastas_prontas(drive, agora=None):
    """Pastas de noticia com postar.txt, das mais antigas para as mais novas: [(dia, pasta, arquivos)]."""
    agora = agora or datetime.now(timezone.utc)
    raiz = drive.caminho(*RAIZ)
    if not raiz:
        print("pasta", "/".join(RAIZ), "nao encontrada no Drive")
        return []
    hoje = agora.astimezone(BRT).date()
    dias = {(hoje - timedelta(days=k)).strftime("%d-%m-%Y") for k in range(DIAS)}
    achadas = []
    for dia in sorted((f for f in drive.filhos(raiz) if f["name"] in dias), key=lambda f: datetime.strptime(f["name"], "%d-%m-%Y")):
        for pasta in sorted(drive.filhos(dia["id"]), key=lambda f: f["name"]):
            if pasta["mimeType"] != "application/vnd.google-apps.folder":
                continue
            arquivos = drive.filhos(pasta["id"])
            if any(a["name"] == "postar.txt" for a in arquivos):
                achadas.append((dia["name"], pasta, arquivos))
    return achadas


def avisar_parado(estado, ident, nome, txt, agora, motivo):
    """postar.txt pronto ha mais de PARADO_MIN minutos sem sair: avisa o dono no privado, uma vez so por pasta."""
    avisados = estado.setdefault("avisados", {})
    if parado_ha(txt, agora) < PARADO_MIN * 60 or ("parado:" + ident) in avisados:
        return False
    avisar_dono(f"⚠️ A notícia “{nome}” está com postar.txt pronto há mais de {PARADO_MIN} min e NÃO saiu na sala "
                f"de Notícias. Motivo: {motivo}. O robô tenta de novo a cada 10 min.")
    avisados["parado:" + ident] = nome
    return True


def rodar(drive, agora=None):
    agora = agora or datetime.now(timezone.utc)
    estado = ler_estado()
    postados = estado.setdefault("postados", {})
    avisados = estado.setdefault("avisados", {})
    mudou = False
    for dia, pasta, arquivos in pastas_prontas(drive, agora):
        ident, nome = pasta["id"], f"{dia}/{pasta['name']}"
        if ident in postados:
            continue
        txt = next(a for a in arquivos if a["name"] == "postar.txt")
        if parado_ha(txt, agora) < ESPERA:
            print("postar.txt ainda mudou ha pouco, espero a proxima rodada:", nome)
            continue
        achada = escolher_midia(arquivos)
        if not achada:
            if ident not in avisados:
                avisar_dono(f"⚠️ A notícia “{pasta['name']}” ({dia}) tem postar.txt mas não tem imagem nem vídeo "
                            f"(01.jpg ou 01.mp4). Não postei. Quando a mídia entrar na pasta, o robô posta sozinho.")
                avisados[ident] = nome
                mudou = True
            continue
        nome_midia, arq = achada
        if int(arq.get("size") or 0) > LIMITE_VIDEO:
            if ident not in avisados:
                avisar_dono(f"⚠️ O arquivo {nome_midia} da notícia “{pasta['name']}” passa de 49 MB e o Telegram "
                            f"não aceita. Não postei. Troque por um menor.")
                avisados[ident] = nome
                mudou = True
            continue
        texto = drive.baixar(txt["id"]).decode("utf-8-sig").strip()
        if not texto:
            mudou |= avisar_parado(estado, ident, nome, txt, agora, "o postar.txt está vazio")
            continue
        try:
            enviar(texto, nome_midia, drive.baixar(arq["id"]))
        except Exception as e:                      # nao marca: tenta de novo na proxima rodada
            print("falhou ao postar", nome, repr(e))
            mudou |= avisar_parado(estado, ident, nome, txt, agora, f"o Telegram recusou ({str(e)[:120]})")
            continue
        postados[ident] = {"nome": nome, "quando": agora.isoformat()}
        assuntos.anotar(estado, titulo_da_pasta(pasta["name"]), video=nome_midia.endswith(".mp4"))
        gravar_estado(estado)                       # grava a cada post: se der erro depois, nao repete
        mudou = True
        print("postado:", nome, nome_midia)
    if mudou:
        estado["postados"] = dict(list(postados.items())[-200:])
        gravar_estado(estado)


def main():
    login = os.environ.get("GDRIVE_LEITURA", "")
    if not login:
        sys.exit("falta o Secret GDRIVE_LEITURA")
    import drive_nuvem
    rodar(drive_nuvem.Drive(login))


if __name__ == "__main__":
    main()
