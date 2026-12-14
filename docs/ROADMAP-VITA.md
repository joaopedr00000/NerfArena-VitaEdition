# Desempenho no PS Vita · B47

## Referência medida

PM-Amateur, quatro WarBots, após aquecimento. As janelas têm 120 quadros. A média usa o tempo total dos quadros incluídos. Inicialização e troca de mapa ficam fora da partida.

| Versão | Quadros | FPS médio | Acima de 33,33 ms | Acima de 100 ms | Pior quadro |
| --- | ---: | ---: | ---: | ---: | ---: |
| B44 ef536e7 | 12.000 | 35,79 | 2.693 (22,44%) | 3 | 182,97 ms |
| B45 122e95f | 8.520 | 45,72 | 367 (4,31%) | 0 | 84,87 ms |
| B46 9828b40 | 2.160 | 36,02 | 450 (20,83%) | 2 | 280,50 ms |

A B44 ativou a recuperação e ficou sem o shader de malhas e a thread GL. A B45 usou ambos, com CPU a 500 MHz e GPU a 222 MHz. A diferença inclui essa mudança de perfil. A pior janela da B45 ficou em 29,37 FPS. Houve 25 quadros acima de 50 ms e três picos de pelo menos 100 ms fora da partida.

Em 113 dos 367 quadros lentos, reconstruir iluminação levou pelo menos 5 ms. Em 77, a navegação passou de 6 ms. Os grupos podem se sobrepor. Na janela encerrada no quadro 3240, a iluminação chegou a 54,33 ms em um quadro. Na janela 5760 houve 59 atrasos mesmo com pouca atividade de iluminação.

## Diagnóstico da B46 e teste da B47

O tempo médio de simulação subiu de 4,16 para 8,11 ms e o desenho de 14,89 para 17,73 ms. A amostra da B46 é mais curta e o percurso não foi controlado. O quadro 1808 gastou 225,47 ms lendo 3.333.973 bytes. Já o quadro 2647 durou 111,65 ms sem leitura, com 75,79 ms de desenho e 19,90 ms em navegação.

Dos 450 quadros acima de 33,33 ms, 375 tiveram visibilidade de pelo menos 5 ms, 232 tiveram HUD de pelo menos 8 ms e 50 gastaram pelo menos 5 ms reconstruindo iluminação. Os grupos se sobrepõem.

- A B47 evita que acessos dispersos durante simulação, áudio ou desenho puxem automaticamente pacotes inteiros acima de 128 KiB. Leituras explícitas grandes continuam permitidas. Conferir o contador `gameplay_skipped` e procurar sequências de leituras menores que ainda causem atrasos.
- O recorte da cena principal identifica durante a projeção quais planos iniciais podem ser ignorados. Testar a mesma câmera perto de paredes, portais e espelhos. O caminho sem cache de pontos dispensa a montagem da lista auxiliar de índices.
- Em `SLOW_COST`, `slow_tick` conta quadros acima de 33,33 ms com simulação de pelo menos 8 ms. Se persistirem, separar custo de scripts, movimentação e colisão dos bots. Medir também o HUD e investigar o segundo pico com os mesmos modelos visíveis.

## Controles herdados da B46

- A previsão usa o custo anterior de atualizar o mesmo mapa de luz com luzes dinâmicas. Depois de gastar 0,5 ms no quadro, pode adiar a atualização se a soma prevista passar de 3,5 ms. A primeira construção e objetos móveis ficam fora da previsão. Os prazos da B45 continuam valendo. Verificar se há atraso visível das luzes em combate.
- Os limites espaciais dos blocos de iluminação podem ser reutilizados enquanto os pontos originais forem válidos. Cada bloco armazenado custa 24 bytes por até 128 pontos, além da estrutura do cache. A substituição dos pontos invalida os limites.
- A preparação das malhas usa endereços calculados por lote e evita ler duas vezes o mesmo quadro da animação. Conferir modelos em primeiro plano, troca de itens e animações.
- O registro SLOW_COST conta adiamentos antecipados e reutilizações de limites. Nos quadros acima de 33,33 ms também conta atores e visibilidade a partir de 5 ms cada, HUD a partir de 8 ms e navegação a partir de 6 ms. Os contadores não são exclusivos.

## Próximas etapas

1. **Estabilizar 30 FPS.** Repetir o mesmo percurso e combate em PM-Amateur, com quatro bots, 20 s de aquecimento e 90 s de partida, três vezes por perfil. Alternar B46 e B47 com os mesmos clocks, resolução, shader e thread GL. Em `ux0:data/nerfvita/render-B47.cfg`, testar também `gameplay_block_reads=0` e `clip_fast_inside=0` separadamente. Ambos começam em 1. Comparar a mediana das rodadas, P95, P99, pior quadro e contagens acima de 33,33, 50 e 100 ms. Primeiro alvo abaixo de 1% acima de 33,33 ms e nenhum acima de 50 ms. Para avançar, buscar zero quadros acima de 33,33 ms nas rodadas completas.
2. **Eliminar os picos restantes.** Cruzar SLOW_COST e STABILITY por janela. Se predominar navegação, separar busca de rota, caminhada e colisão em portas e rampas. Se predominarem atores, comparar o custo de preparar e enviar malhas. Nenhum lote atingiu o caminho paralelo na amostra da B45. Reavaliar o limite de 768 triângulos com o [protocolo LAB08](B44-LAB08.md).
3. **Validar memória e estabilidade.** Rodar 30 minutos com trocas de mapa. Medir heap e memória gráfica, conferir cintilação e repetir com oito bots em separado. Investigar qualquer crescimento contínuo e os picos de carregamento.
4. **Buscar 60 FPS.** A média precisa cair de 21,87 para 16,67 ms por quadro. Priorizar HUD (6,95 ms, incluindo 3,11 ms de Canvas.DrawActor) e visibilidade (3,69 ms). Medir scripts, texto e modelos separadamente. Exigir pelo menos 1.800 quadros consecutivos sem lacunas e sem ultrapassar 16.667 µs, repetir em três mapas e publicar também os resultados completos.
5. **Multiplayer.** Medir anfitrião e cliente separadamente com dois e depois quatro participantes. Registrar tempo da simulação, latência, perda de pacotes, sincronização e custo de rede por quadro. Comparar com a partida local e verificar reconexão e mudança de mapa.

Copiar `ux0:data/nerfvita/nerf-B47.log` após cada teste e guardar o commit e a configuração. Executar `python3 lab/frame_budget.py nerf-B47.log --fps 60`. O teste estrito pode falhar enquanto houver quedas. Usar os valores do relatório para acompanhar o progresso. A B47 aguarda medição no console.
