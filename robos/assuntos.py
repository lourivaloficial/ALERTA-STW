"""Evita que dois robos postem o mesmo assunto (aviso do jogo, YouTube, Discord).

Cada robo anota no proprio estado o que enviou ("assuntos") e le o dos outros. Regra, em 3 horas:
  - imagem ou texto nao sai se o assunto ja saiu de qualquer jeito;
  - video so e barrado por outro video (o trailer pode completar um aviso que foi so com imagem).
"""
import json, re
from datetime import datetime, timedelta, timezone

ESTADOS = ("estado/noticias_estado.json", "estado/fortnews_estado.json", "estado/discord_estado.json",
           "estado/pc_estado.json", "estado/privado_estado.json", "estado/postador_estado.json")
JANELA = timedelta(hours=3)
# o mesmo nome em portugues e em ingles
SINONIMOS = (("vingadores: doutor destino", "doomsday"), ("dia do juízo final", "doomsday"), ("juízo final", "doomsday"),
             ("doutor destino", "doomsday"), ("doctor doom", "doomsday"), ("festival invernal", "winterfest"),
             ("segunda da dominação", "mastery monday"), ("horas infinitas", "infinite hours"))
# palavras que aparecem em qualquer noticia e nao identificam o assunto
GENERICAS = set("""fortnite epic games game battle royale reload trailer season chapter drop island into with from your
december january novembro dezembro janeiro chega chegam chegando coming arrives novo nova novos novas agora hoje para
pelo pela como the and itens achados temporada capítulo ilha modo mode official oficial infinite infinito""".split())


def palavras(titulo):
    t = (titulo or "").lower()
    for de, para in SINONIMOS:
        t = t.replace(de, para)
    return sorted(set(re.findall(r"[a-zà-ÿ]{4,}", t)) - GENERICAS)


def ja_saiu(titulo, video=False, quando=None):
    quando = quando or datetime.now(timezone.utc)
    meus = set(palavras(titulo))
    for caminho in ESTADOS:
        try:
            registros = json.load(open(caminho)).get("assuntos", [])
        except Exception:
            continue
        for p, data, foi_video in registros:
            if meus & set(p) and abs(quando - datetime.fromisoformat(data)) <= JANELA and (foi_video or not video):
                return True
    return False


def anotar(estado, titulo, video=False):
    """Guarda no estado do robo (quem chama grava o arquivo)."""
    agora = datetime.now(timezone.utc).isoformat()
    estado["assuntos"] = (estado.get("assuntos", []) + [[palavras(titulo), agora, video]])[-40:]
