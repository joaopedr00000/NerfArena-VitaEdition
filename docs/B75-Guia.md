# Nerf Arena Blast B75 — teste no PS Vita físico

Instale `NerfArena-Vita-B75.vpk` pelo VitaShell, mantendo os dados do jogo em `ux0:data/nerfvita/game/`. O aplicativo continua com o ID `NERF00001`. A B75 cria `ux0:data/nerfvita/render-B75.cfg` com resolução nativa, limite de 60 FPS e 16 bots nas partidas offline.

**Antes de abrir:** guarde uma cópia dos logs antigos se precisar deles. A B75 remove os logs reconhecidos de versões anteriores na raiz de `ux0:data/nerfvita/`. Cada abertura reinicia `nerf.log`. A limpeza preserva saves e perfis de configuração.

## Roteiro curto

1. Em **PM-Amateur**, troque de arma durante o combate. Confira as miras e a animação da arma. Desça a rampa e desvie para cada lado, depois entre no acelerador de propósito. Verifique se jogadores e bots conseguem usar o elevador `Mover19`.
2. Em **Nerf-Plaza**, passe pelos portais e gire a câmera nas áreas iluminadas. Procure pausas, sombras piscando ou superfícies escuras. Foi onde a B73 teve mais quadros acima de 100 ms.
3. Em **PM-Sequoia**, repita o combate com vários bots e disparos simultâneos. Volte à Plaza para verificar a troca de mapa.
4. Feche o jogo e copie **`ux0:data/nerfvita/nerf.log` antes de abrir novamente**. O início deve indicar `BEGIN version=B75-CPU`.

O comportamento `StandOpenTimed` do `Mover19` é experimental. Para isolar uma regressão no elevador, use `mover19_fix=0`. Para comparar a iluminação fixa, use `steady_lights75=0`. Altere uma opção por vez no perfil da B75, com o jogo fechado.

O alvo é 16,67 ms por quadro. Só o log da B75 no aparelho permite avaliar a estabilidade.
