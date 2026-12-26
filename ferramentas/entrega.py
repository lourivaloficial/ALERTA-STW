"""Entregas no Google Drive para o Muse (Instagram/Threads): noticias, jogo gratis e resumo do dia.
Tudo aqui e opcional: sem o Secret GDRIVE_LOGIN, ou se algo falhar, nao faz nada e nunca derruba o robo.
Regra: o texto.txt vai sempre por ultimo (marca que a entrega terminou); le-se como utf-8-sig."""
import html, json, os, re, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TZ_BR = timezone(timedelta(hours=-3))
RAIZ_NOTICIAS = ("Lorivas", "Notícias Fortnite")
RAIZ_GRATIS = ("Lorivas", "Jogo Grátis Epic")


def agora():
    return datetime.now(timezone.utc).astimezone(TZ_BR)


def limpo(legenda):
    """Legenda do Telegram (HTML) em texto puro, sem o pedido de codigo no fim."""
    t = re.sub(r"<br\s*/?>", "\n", legenda or "")
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\n*💜[^\n]*$", "", t.strip()).strip()


def slug(texto):
    t = re.sub(r'[\\/:*?"<>|]', "", texto).strip(" .")
    return re.sub(r"\s+", " ", t)[:50]


def _drive():
    login = os.environ.get("GDRIVE_LOGIN")
    if not login:
        return None
    import drive_nuvem
    return drive_nuvem.Drive(login)


def guardar(raiz, arquivos, legenda=None):
    """Copia para o Drive o que foi ao Telegram: raiz = ("Lorivas", "Pasta", "DD-MM-AAAA", ...), arquivos =
    [(nome, bytes)]. A legenda.txt vai por ultimo. Sem GDRIVE_LOGIN nao faz nada; se falhar, so avisa no log."""
    try:
        nuvem = _drive()
        if not nuvem or not arquivos:
            return False
        pasta = nuvem.pasta(*raiz)
        for nome, dados in arquivos:
            nuvem.enviar(pasta, nome, dados)
        if legenda:
            nuvem.enviar(pasta, "legenda.txt", legenda.encode("utf-8-sig"))
        print("no Google Drive:", "/".join(raiz), len(arquivos), "arquivos")
        return True
    except Exception as e:
        print("ATENCAO: nao foi para o Drive:", "/".join(raiz), repr(e))
        return False


def capa_do_mp4(mp4):
    """Um quadro do video (JPEG) para servir de capa.jpg quando a fonte nao trouxe capa; None se nao der.
    Usa o ffmpeg do pacote imageio-ffmpeg (se nao estiver instalado, so devolve None)."""
    try:
        import subprocess, tempfile, imageio_ffmpeg
        with tempfile.TemporaryDirectory() as d:
            ent, sai = os.path.join(d, "v.mp4"), os.path.join(d, "capa.jpg")
            open(ent, "wb").write(mp4)
            for t in ("1", "0"):                          # 1 s de video; se for mais curto, o primeiro quadro
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-ss", t, "-i", ent, "-frames:v", "1",
                                "-q:v", "2", sai], capture_output=True, timeout=60)
                if os.path.exists(sai) and os.path.getsize(sai) > 5000:
                    return open(sai, "rb").read()
    except Exception as e:
        print("sem capa tirada do video:", repr(e))
    return None


def noticia(titulo, legenda, fonte, confirmado, jpgs, link="", video=False, extras=(), sem_midia=False,
            fontes=(), leaker="", limpa=True, motivo_midia=""):
    """Pasta da noticia: 01.jpg.., dados.json e texto.txt (por ultimo). Sem imagem, nao entrega.
    confirmado=True so para o que veio da Epic; terceiros vao como NAO CONFIRMADO.
    fontes = outras fontes do MESMO assunto [{"nome", "link"}] (todas vao no dados.json); leaker = quem vazou, se a
    materia nomear. limpa=False quando a midia veio de terceiros (canal que republica leak, site): nasce com
    midia_limpa=false e o motivo no dados.json, o Nikito confere ou troca por arte oficial.
    Devolve (dia, nome da pasta) quando entregou, senao None."""
    try:
        if not jpgs and not extras and not sem_midia:
            print("noticia sem imagem: nao vai para o Drive:", titulo); return
        nuvem = _drive()
        if not nuvem:
            return
        a = agora()
        dia = f"{a:%d-%m-%Y}"
        nome_pasta = f"{a:%Hh%M} - {slug(titulo)}"
        pasta = nuvem.pasta(*RAIZ_NOTICIAS, dia, nome_pasta)
        tem_mp4 = any(nome.endswith(".mp4") for nome, _ in extras)
        if tem_mp4 and not jpgs:                         # video sempre com capa.jpg
            capa = capa_do_mp4(next(d for n, d in extras if n.endswith(".mp4")))
            jpgs = [capa] if capa else []
        for n, jpg in enumerate(jpgs, 1):                # com video: 01.mp4 + capa.jpg (sem 01.jpg)
            nuvem.enviar(pasta, "capa.jpg" if tem_mp4 and n == 1 else f"{n:02d}.jpg", jpg)
        for nome, dados in extras:                     # ex.: ("01.mp4", bytes) quando a noticia e um video
            nuvem.enviar(pasta, nome, dados)
        status = "CONFIRMADO (anúncio oficial da Epic)" if confirmado else f"NÃO CONFIRMADO: informação de {fonte}, conferir antes de postar"
        corpo = limpo(legenda)
        dados = {"data": f"{a:%Y-%m-%d}", "hora": f"{a:%H:%M}", "titulo": titulo, "fonte": fonte,
                 "confirmado": bool(confirmado), "situacao": "confirmado" if confirmado else "nao_confirmado",
                 "link": link, "fontes": [{"nome": fonte, "link": link}] + [dict(f) for f in fontes],
                 "leaker": leaker, "tem_video": bool(video), "imagens": len(jpgs), "midia_copiada": not sem_midia,
                 "midia_limpa": bool(jpgs or tem_mp4) and not sem_midia and limpa,
                 "midia_limpa_motivo": (motivo_midia if not limpa else "") or ("sem midia copiada" if sem_midia else ""),
                 "arquivos_de_midia": ("01.mp4 + capa.jpg" if tem_mp4 and jpgs else "01.mp4 (sem capa)" if tem_mp4
                                       else f"{len(jpgs)} imagem(ns)" if jpgs else "nenhum")}
        nuvem.enviar(pasta, "dados.json", json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8"))
        texto = (f"{titulo}\nData: {a:%d/%m/%Y} às {a:%H:%M} (Brasília)\nFonte: {fonte}\nSituação: {status}\n"
                 + (f"Link: {link}\n" if link else "")
                 + "".join(f"Também em: {f['nome']} - {f.get('link', '')}\n" for f in fontes)
                 + (f"Vazamento atribuído a: {leaker}\n" if leaker else "") + f"\n{corpo}\n\nUse o código de criador: lorivas\n"
                 "#fortnite #fortnitebr #EpicPartner\n")
        nuvem.enviar(pasta, "texto.txt", texto.encode("utf-8-sig"))
        try:                                             # a noticia ja esta entregue; o resumo nao pode desfazer isso
            resumo_do_dia(nuvem, dia, titulo, fonte, confirmado, a)
        except Exception as e:
            print("resumo do dia nao atualizou:", repr(e))
        print("noticia no Google Drive:", titulo)
        return dia, nome_pasta
    except Exception as e:
        print("noticia nao foi para o Drive:", repr(e))
    return None


def acrescentar_fonte(dia, nome_pasta, fonte, link="", leaker=""):
    """Outra fonte falou do mesmo assunto que ja esta no Drive: soma em dados.json e texto.txt (mesma pasta).
    Nao muda confirmado/nao confirmado. Devolve True se atualizou."""
    try:
        nuvem = _drive()
        if not nuvem:
            return False
        pasta = nuvem.pasta(*RAIZ_NOTICIAS, dia, nome_pasta)
        dados = json.loads((nuvem.ler(pasta, "dados.json") or b"{}").decode("utf-8-sig"))
        fontes = dados.setdefault("fontes", [{"nome": dados.get("fonte", ""), "link": dados.get("link", "")}])
        if any(f.get("nome") == fonte and f.get("link") == link for f in fontes):
            return True
        fontes.append({"nome": fonte, "link": link})
        if leaker and not dados.get("leaker"):
            dados["leaker"] = leaker
        nuvem.enviar(pasta, "dados.json", json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8"))
        texto = (nuvem.ler(pasta, "texto.txt") or b"").decode("utf-8-sig")
        extra = f"Também em: {fonte} - {link}\n" + (f"Vazamento atribuído a: {leaker}\n" if leaker else "")
        i = texto.find("\n\n")                          # as linhas de cabecalho terminam na primeira linha em branco
        texto = (texto[:i + 1] + extra + texto[i + 1:]) if i >= 0 else texto + "\n" + extra
        nuvem.enviar(pasta, "texto.txt", texto.encode("utf-8-sig"))
        print("fonte somada a pasta existente:", nome_pasta, "+", fonte)
        return True
    except Exception as e:
        print("nao somei a fonte na pasta existente:", repr(e))
        return False


def ja_postadas(a, arquivo="estado/postador_estado.json"):
    """Linhas '- 21h07 - assunto' do que o postador ja postou hoje na sala de Noticias (le o estado do repositorio)."""
    try:
        postados = json.load(open(arquivo, encoding="utf-8")).get("postados", {})
        achadas = []
        for info in postados.values():
            quando = datetime.fromisoformat(info["quando"]).astimezone(TZ_BR)
            if quando.date() == a.date():
                assunto = re.sub(r"^.*?/\d{1,2}h\d{2}\s*-\s*", "", info["nome"])
                achadas.append((quando, f"- {quando:%Hh%M} - {assunto}"))
        return [t for _, t in sorted(achadas)]
    except Exception:
        return []


def resumo_do_dia(nuvem, dia, titulo, fonte, confirmado, a):
    """resumo.txt da pasta do dia, para colar na sala de Noticias do Telegram (aqui pode falar de venda)."""
    pasta = nuvem.pasta(*RAIZ_NOTICIAS, dia)
    antigo = (nuvem.ler(pasta, "resumo.txt") or b"").decode("utf-8-sig", "replace")
    linhas = [l for l in antigo.splitlines() if l.startswith("• ")]
    postadas = ja_postadas(a)
    nova = f"• {titulo}" + ("" if confirmado else " (não confirmado)") + f" — {fonte}"
    if nova not in linhas:
        linhas.append(nova)
    texto = (f"📰 Resumo das notícias de Fortnite | {a:%d/%m}\n\n" + "\n".join(linhas)
             + ("\n\n✅ Já postado na sala de Notícias (não repetir o assunto):\n" + "\n".join(postadas)
                if postadas else "")
             + "\n\nCódigo de criador: lorivas\n")
    nuvem.enviar(pasta, "resumo.txt", texto.encode("utf-8-sig"))


def jogo_gratis(titulo, descricao, fim_br, link, jpg):
    """Lorivas/Jogo Grátis Epic/DD-MM-AAAA: capa + texto.txt (por ultimo) com o prazo de resgate."""
    try:
        if not (jpg and fim_br):
            print("jogo gratis sem capa ou sem prazo: nao vai para o Drive"); return
        nuvem = _drive()
        if not nuvem:
            return
        a = agora()
        pasta = nuvem.pasta(*RAIZ_GRATIS, f"{a:%d-%m-%Y}", slug(titulo))
        nuvem.enviar(pasta, "01.jpg", jpg)
        texto = (f"Jogo grátis na Epic Games Store: {titulo}\nResgate até: {fim_br} (horário de Brasília)\n"
                 f"Link: {link}\n\n{descricao}\n\nFonte: Epic Games Store\n")
        nuvem.enviar(pasta, "texto.txt", texto.encode("utf-8-sig"))
        print("jogo gratis no Google Drive:", titulo)
    except Exception as e:
        print("jogo gratis nao foi para o Drive:", repr(e))
