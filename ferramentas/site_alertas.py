"""Publica o alertas.json limpo para o site (docs/alertas/). Roda depois dos alertas do dia.

Falha aqui NUNCA derruba a entrega (Telegram, Drive, Instagram): quem chama so ve o aviso no privado.
Uso: python ferramentas/site_alertas.py --site        (no GitHub, em passo separado)
     python ferramentas/site_alertas.py --de <dados.json> [--saida pasta]   (teste local, sem Epic)
"""
import json, os, sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "robos"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "alertas")
GRUPOS = ("vbucks", "sobreviventes", "herois", "defensores", "materiais")
CAMPOS = ("nome", "poder", "missao", "mapa", "aventura", "mitico", "quantidade", "vbucks")   # nada alem disso vai ao ar


def limpar(dados, agora=None):
    """dados.json do robo -> alertas.json publico: so os campos combinados, sem nada interno."""
    agora = agora or datetime.now(timezone.utc)
    saida = {"data": dados["data"], "atualizado": agora.strftime("%Y-%m-%dT%H:%M:%SZ")}
    saida["resumo"] = {str(k): int(v) for k, v in dados.get("resumo", {}).items()
                       if not str(k).startswith("Projetos")}
    for g in GRUPOS:
        saida[g] = [{c: l[c] for c in CAMPOS if c in l} for l in dados.get(g, [])]
    return saida


def gravar(publico, pasta=PASTA):
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, "alertas.json")
    try:                                                # mesmo conteudo de antes: nao mexe (evita commit a toa)
        antigo = json.load(open(caminho, encoding="utf-8"))
        if {k: v for k, v in antigo.items() if k != "atualizado"} == {k: v for k, v in publico.items() if k != "atualizado"}:
            return caminho
    except (OSError, ValueError):
        pass
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        json.dump(publico, f, ensure_ascii=False, indent=1)
    os.replace(caminho + ".tmp", caminho)               # troca inteira: nunca fica arquivo pela metade
    return caminho


def publicar(mundo, agora):
    import instagram_alertas as ig, alertas, epic
    grupos = alertas.separar(epic.missoes(mundo))
    publico = limpar(json.loads(ig.dados_json(grupos, agora)), agora)
    total = sum(len(publico[g]) for g in GRUPOS)
    if total == 0:                                      # dia sem nada e estranho: nao troca um dia bom por vazio
        raise RuntimeError("alertas do dia vieram vazios; mantenho o ultimo dia bom no site")
    print("site:", gravar(publico), {g: len(publico[g]) for g in GRUPOS})


def main():
    if "--de" in sys.argv:
        dados = json.load(open(sys.argv[sys.argv.index("--de") + 1], encoding="utf-8-sig"))
        pasta = sys.argv[sys.argv.index("--saida") + 1] if "--saida" in sys.argv else PASTA
        print(gravar(limpar(dados), pasta)); return
    import epic, alertas
    try:
        mundo = epic.baixar_mundo()
        ate = epic.validade(mundo)
        agora = datetime.now(timezone.utc)
        if not ate or datetime.fromisoformat(ate.replace("Z", "+00:00")) <= agora:
            print("alertas novos ainda nao sairam: site fica com o ultimo dia"); return
        publicar(mundo, agora)
    except Exception as e:                               # a entrega atual nao depende disto
        print("SITE FALHOU:", repr(e))
        try:
            alertas.avisar_dono(f"⚠️ Site de alertas: não consegui atualizar ({type(e).__name__}). "
                                "Telegram, Drive e Instagram seguem normais; o site mostra o último dia bom.")
        except Exception as e2:
            print("nao consegui avisar o dono:", repr(e2))


if __name__ == "__main__":
    main()
