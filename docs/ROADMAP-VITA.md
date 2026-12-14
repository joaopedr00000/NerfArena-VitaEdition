# Desempenho no PS Vita · B48

## Referência medida

PM-Amateur, quatro WarBots, após aquecimento. As janelas têm 120 quadros. A média usa o tempo total dos quadros incluídos. Inicialização e troca de mapa ficam fora da partida.

| Versão | Quadros | FPS médio | Acima de 33,33 ms | Acima de 100 ms | Pior quadro |
| --- | ---: | ---: | ---: | ---: | ---: |
| B44 ef536e7 | 12.000 | 35,79 | 2.693 (22,44%) | 3 | 182,97 ms |
| B45 122e95f | 8.520 | 45,72 | 367 (4,31%) | 0 | 84,87 ms |
| B46 9828b40 | 2.160 | 36,02 | 450 (20,83%) | 2 | 280,50 ms |
| B47 d43c34c | 24.120 | 43,09 | 1.843 (7,64%) | 2 | 186,80 ms |

A B44 ativou a recuperação e ficou sem o shader de malhas e a thread GL. A B45 usou ambos, com CPU a 500 MHz e GPU a 222 MHz. A diferença inclui essa mudança de perfil. A pior janela da B45 ficou em 29,37 FPS. Houve 25 quadros acima de 50 ms e três picos de pelo menos 100 ms fora da partida.

Em 113 dos 367 quadros lentos, reconstruir iluminação levou pelo menos 5 ms. Em 77, a navegação passou de 6 ms. Os grupos podem se sobrepor. Na janela encerrada no quadro 3240, a iluminação chegou a 54,33 ms em um quadro. Na janela 5760 houve 59 atrasos mesmo com pouca atividade de iluminação.

## Onde a B47 perdeu tempo

O log nerf-B47-1 cobre 201 janelas de combate consecutivas de 120 quadros, encerradas nos quadros 600 a 24600. CPU a 500 MHz, GPU a 222 MHz. O percurso e a duração diferem entre versões. A B47 teve 116 quadros acima de 50 ms. O intervalo médio foi 23,21 ms.

A thread principal acumulou 95,74% do tempo de parede nos relatórios B19 CPU correspondentes, as duas auxiliares cerca de 3,1% cada e a thread GL 10,84%. A espera média da engine pela fila gráfica foi 0,013 ms. O gargalo observado está na CPU. A ocupação da GPU não é medida diretamente. Nenhum lote de malha atingiu 768 triângulos, e o [LAB08](B44-LAB08.md) registrou pior resultado com 128. Manter 768 até comparar a mesma cena com outra divisão de trabalho.

| Etapa | Média por quadro | Ocorrências em 1.843 quadros lentos |
| --- | ---: | ---: |
| HUD, incluindo 3,26 ms de Canvas.DrawActor | 7,61 ms | 1.306 com pelo menos 8 ms |
| Visibilidade BSP | 4,01 ms | 1.304 com pelo menos 5 ms |
| Atores da cena | 1,97 ms | 857 com pelo menos 5 ms |
| Simulação, incluindo navegação | 4,62 ms | 759 com pelo menos 8 ms |
| Navegação | 0,43 ms | 518 com pelo menos 6 ms |

As ocorrências se sobrepõem. O desenho completo levou 16,41 ms em média. A pior janela, quadros 17521 a 17640, ficou em 23,99 FPS. Atores consumiram 10,14 ms, HUD 8,50 ms e visibilidade 7,03 ms por quadro. A CPU processou 65.200 triângulos em 5.495 lotes nessa janela. Os 113 quadros lentos tiveram pelo menos 5 ms em atores.

## B48 e próximos testes

1. **Combate com vários atores.** A B48 combina iluminação e preparação dos vértices em uma passagem, elimina o cálculo de neblina que o caminho Gouraud do Vita não consome e reutiliza a matriz de reflexão por passagem. O limite de lote passa de 12 para 32 triângulos. Repetir com `cpu_face_limit=12` e `32` em `ux0:data/nerfvita/render-B48.cfg`. Conferir transparências, reflexos, animações e a relação entre cpu_groups e cpu_tris.
2. **Interface e visibilidade.** A B48 escreve os retângulos diretamente no lote, reutiliza os dados da página da fonte e corta linhas finais já ocluídas. Conferir texto, espelhos e portais. Em quadros acima de 33,33 ms, SLOW_COST agora conta Canvas.DrawActor, pós-renderização e superfícies opacas a partir de 4 ms cada, além de espera GL a partir de 1 ms. Cruzar os contadores por janela.
3. **Picos isolados.** No quadro 2539, reconstruir iluminação consumiu 133,30 de 166,45 ms. Medir separadamente a primeira construção e os recálculos antes de antecipar carregamentos. No 23713, a simulação levou 156,18 de 186,80 ms, com 26,55 ms de leitura e nenhuma navegação registrada. Instrumentar scripts, criação de atores e recursos carregados nesse trecho. O restante ainda não foi isolado.
4. **Validar os mínimos.** Alternar B47 e B48 em PM-Amateur com quatro bots, três rodadas por versão, mesmo trajeto, 20 s de aquecimento e 90 s de combate. Comparar janelas, P95, P99 e piores quadros. Primeiro buscar menos de 1% acima de 33,33 ms e zero acima de 50 ms. Confirmar depois zero acima de 33,33 ms e testar memória por 30 minutos com mudanças de mapa.
5. **60 FPS e multiplayer.** Reduzir a média em mais 6,54 ms e sustentar 1.800 quadros consecutivos até 16.667 µs em três mapas. Repetir com resolução reduzida em teste separado para estimar a sensibilidade à carga gráfica. Depois comparar partidas locais com anfitrião e clientes de dois a quatro jogadores.

Guardar `ux0:data/nerfvita/nerf-B48.log` e a configuração de cada rodada. Executar `python3 lab/frame_budget.py nerf-B48.log --fps 60`. A B48 aguarda medição no console.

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
