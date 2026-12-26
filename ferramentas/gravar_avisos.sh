#!/usr/bin/env bash
# Guarda no GitHub quais avisos ja foram mandados no privado hoje (robos/aviso.py), para nao repetir.
git add estado/avisos 2>/dev/null || true
git diff --staged --quiet && exit 0
git config user.name "bot"
git config user.email "bot@users.noreply.github.com"
bash ferramentas/enviar_estado.sh "anota avisos"
