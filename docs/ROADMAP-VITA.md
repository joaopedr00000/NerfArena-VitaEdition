# Desempenho no PS Vita · B46

## Referência medida

PM-Amateur, quatro WarBots, após aquecimento. As janelas têm 120 quadros. A média usa o tempo total dos quadros incluídos. Inicialização e troca de mapa ficam fora da partida.

| Versão | Quadros | FPS médio | Acima de 33,33 ms | Acima de 100 ms | Pior quadro |
| --- | ---: | ---: | ---: | ---: | ---: |
| B44 ef536e7 | 12.000 | 35,79 | 2.693 (22,44%) | 3 | 182,97 ms |
| B45 122e95f | 8.520 | 45,72 | 367 (4,31%) | 0 | 84,87 ms |

A B44 ativou a recuperação e ficou sem o shader de malhas e a thread GL. A B45 usou ambos, com CPU a 500 MHz e GPU a 222 MHz. A diferença inclui essa mudança de perfil. A pior janela da B45 ficou em 29,37 FPS. Houve 25 quadros acima de 50 ms e três picos de pelo menos 100 ms fora da partida.

Em 113 dos 367 quadros lentos, reconstruir iluminação levou pelo menos 5 ms. Em 77, a navegação passou de 6 ms. Os grupos podem se sobrepor. Na janela encerrada no quadro 3240, a iluminação chegou a 54,33 ms em um quadro. Na janela 5760 houve 59 atrasos mesmo com pouca atividade de iluminação.

## O que validar na B46

- A previsão usa o custo anterior de atualizar o mesmo mapa de luz com luzes dinâmicas. Depois de gastar 0,5 ms no quadro, pode adiar a atualização se a soma prevista passar de 3,5 ms. A primeira construção e objetos móveis ficam fora da previsão. Os prazos da B45 continuam valendo. Verificar se há atraso visível das luzes em combate.
- Os limites espaciais dos blocos de iluminação podem ser reutilizados enquanto os pontos originais forem válidos. Cada bloco armazenado custa 24 bytes por até 128 pontos, além da estrutura do cache. A substituição dos pontos invalida os limites.
- A preparação das malhas usa endereços calculados por lote e evita ler duas vezes o mesmo quadro da animação. Conferir modelos em primeiro plano, troca de itens e animações.
- O registro SLOW_COST conta adiamentos antecipados e reutilizações de limites. Nos quadros acima de 33,33 ms também conta atores e visibilidade a partir de 5 ms cada, HUD a partir de 8 ms e navegação a partir de 6 ms. Os contadores não são exclusivos.

## Próximas etapas

1. **Estabilizar 30 FPS.** Repetir o mesmo percurso e combate em PM-Amateur, com quatro bots, 20 s de aquecimento e 90 s de partida, três vezes por perfil. Alternar B45 e B46 com os mesmos clocks, resolução, shader e thread GL. Em `ux0:data/nerfvita/render-B46.cfg`, testar também `light_predict=0` e `light_bounds_cache=0` separadamente. Ambos começam em 1. Comparar a mediana das rodadas, P95, P99, pior quadro e contagens acima de 33,33, 50 e 100 ms. Primeiro alvo abaixo de 1% acima de 33,33 ms e nenhum acima de 50 ms. Para avançar, buscar zero quadros acima de 33,33 ms nas rodadas completas.
2. **Eliminar os picos restantes.** Cruzar SLOW_COST e STABILITY por janela. Se predominar navegação, separar busca de rota, caminhada e colisão em portas e rampas. Se predominarem atores, comparar o custo de preparar e enviar malhas. Nenhum lote atingiu o caminho paralelo na amostra da B45. Reavaliar o limite de 768 triângulos com o [protocolo LAB08](B44-LAB08.md).
3. **Validar memória e estabilidade.** Rodar 30 minutos com trocas de mapa. Medir heap e memória gráfica, conferir cintilação e repetir com oito bots em separado. Investigar qualquer crescimento contínuo e os picos de carregamento.
4. **Buscar 60 FPS.** A média precisa cair de 21,87 para 16,67 ms por quadro. Priorizar HUD (6,95 ms, incluindo 3,11 ms de Canvas.DrawActor) e visibilidade (3,69 ms). Medir scripts, texto e modelos separadamente. Exigir pelo menos 1.800 quadros consecutivos sem lacunas e sem ultrapassar 16.667 µs, repetir em três mapas e publicar também os resultados completos.
5. **Multiplayer.** Medir anfitrião e cliente separadamente com dois e depois quatro participantes. Registrar tempo da simulação, latência, perda de pacotes, sincronização e custo de rede por quadro. Comparar com a partida local e verificar reconexão e mudança de mapa.

Copiar `ux0:data/nerfvita/nerf-B46.log` após cada teste e guardar o commit e a configuração. Executar `python3 lab/frame_budget.py nerf-B46.log --fps 60`. O teste estrito pode falhar enquanto houver quedas. Usar os valores do relatório para acompanhar o progresso. A B46 aguarda medição no console.
