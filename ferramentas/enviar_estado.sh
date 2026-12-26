#!/usr/bin/env bash
# Grava no GitHub o estado que ja esta no "git add". Se outro robo enviou no meio, tenta de novo;
# se os dois mexeram no mesmo arquivo, fica o desta rodada (a mais nova).
# Uso: bash ferramentas/enviar_estado.sh "mensagem do commit"
git commit -m "$1" || exit 1
for i in 1 2 3 4 5 6; do
  git pull --rebase --autostash -X theirs && git push && exit 0
  git rebase --abort 2>/dev/null || true
  sleep $((i * 5))
done
exit 1
