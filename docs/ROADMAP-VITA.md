# Desempenho no PS Vita · B55

## Da primeira partida à B55

- **B004** (4f6a794) — primeira jogável, com cursor nativo no console UWindow. Sem log comparável para calcular o ganho percentual desde essa versão.
- **B005–B012** — tarefas em paralelo, iluminação em lotes, PDA adaptado ao Vita, perfis por versão, testes de resolução e medição por quadro.
- **B013–B021** — caches de texto e scripts, distribuição de trabalho entre núcleos, testes de shaders, recuperação de falhas e telemetria de atores.
- **B022–B028** — envio de malhas à GPU, heap de 256 MiB, leitura antecipada, rotas compartilhadas dos bots e cache de iluminação.
- **B029–B038** — experimentos de desempenho, visibilidade em lotes para navegação, otimizações do interpretador e LTO para Cortex-A9.
- **B039–B043** — orçamento de 16,67 ms, envio direto à fila GL, preparação paralela de malhas e redução de leituras do HUD.
- **B044–B049** — recuperação gráfica, ajustes de iluminação e visibilidade, controle de picos e otimizações de navegação.
- **B050–B053** — reaproveitamento de projeções, topologia e consultas de física, telemetria da simulação e índices de 16 bits para malhas opacas.
- **B054** — cache experimental de pares de quadros de animação. A sessão registrou uma queda concentrada na simulação.
- **B055** — limite de tentativas repetidas de caminhada de bots e medição de bloqueios.

## Referência medida

PM-Amateur, quatro WarBots, após aquecimento. As janelas têm 120 quadros. A média usa o tempo total dos quadros incluídos. Inicialização e troca de mapa ficam fora da partida.

| Versão | Quadros | FPS médio | Acima de 33,33 ms | Acima de 100 ms | Pior quadro |
| --- | ---: | ---: | ---: | ---: | ---: |
| B39 594fb4c | 11.280 | 39,25 | 1.759 (15,59%) | — | 288,32 ms |
| B40 a72af3a | 1.560 | 37,96 | 269 (17,24%) | — | 134,89 ms |
| B44 ef536e7 | 12.000 | 35,79 | 2.693 (22,44%) | 3 | 182,97 ms |
| B45 122e95f | 8.520 | 45,72 | 367 (4,31%) | 0 | 84,87 ms |
| B46 9828b40 | 2.160 | 36,02 | 450 (20,83%) | 2 | 280,50 ms |
| B47 d43c34c | 24.120 | 43,09 | 1.843 (7,64%) | 2 | 186,80 ms |
| B48 1bbd0fa | 21.360 | 38,69 | 3.668 (17,17%) | 1 | 184,46 ms |
| B49 11a3f94 | 4.080 | 42,04 | 399 (9,78%) | 0 | 76,46 ms |
| B51 ef86807 | 2.760 | 31,17 | 1.053 (38,15%) | 3 | 180,59 ms |
| B52 e2db4e7 | 23.040 | 41,39 | 1.969 (8,55%) | 1 | 200,73 ms |
| B53 0024443 | 22.080 | 41,05 | 1.549 (7,02%) | 2 | 212,57 ms |
| B54 000307c | 5.040 | 28,52 | 2.483 (49,27%) | 0 | 88,51 ms |

O traço indica contador indisponível. A B50 não forneceu combate suficiente após o aquecimento. Da B39 à B53, a média subiu 4,6% e a proporção de quadros acima de 33,33 ms caiu 55,0%. Da B44 à B53, os valores foram +14,7% e −68,7%. São sessões diferentes, com rotas, durações e perfis variáveis. A B45 ainda registra a melhor média da tabela.

A B44 ativou a recuperação e ficou sem o shader de malhas e a thread GL. A B45 usou ambos, com CPU a 500 MHz e GPU a 222 MHz. A diferença inclui essa mudança de perfil. A pior janela da B45 ficou em 29,37 FPS. Houve 25 quadros acima de 50 ms e três picos de pelo menos 100 ms fora da partida.

Em 113 dos 367 quadros lentos, reconstruir iluminação levou pelo menos 5 ms. Em 77, a navegação passou de 6 ms. Os grupos podem se sobrepor. Na janela encerrada no quadro 3240, a iluminação chegou a 54,33 ms em um quadro. Na janela 5760 houve 59 atrasos mesmo com pouca atividade de iluminação.

## Diagnóstico da B48

No log nerf-B48-1, os quadros 1921 a 23280 formam 178 janelas consecutivas. A CPU operou a 500 MHz e a GPU a 222 MHz. A thread principal esteve ativa em 97,23% do intervalo medido, cada auxiliar em cerca de 2,81% e a thread GL em 8,43%. A espera pela fila gráfica foi de 0,013 ms por quadro. O indício principal é saturação da thread da engine. Os tempos de GL não medem a utilização interna da GPU.

| Tempo médio por quadro | B47 | B48 |
| --- | ---: | ---: |
| Simulação | 4,62 ms | 7,38 ms |
| Navegação dentro da simulação | 0,43 ms | 0,43 ms |
| Desenho | 16,41 ms | 16,53 ms |
| HUD dentro do desenho | 7,61 ms | 7,53 ms |
| Visibilidade dentro do desenho | 4,01 ms | 4,10 ms |

A simulação levou pelo menos 8 ms em 2.920 dos 3.668 quadros lentos. Visibilidade, HUD e navegação atingiram seus limiares em 2.854, 2.512 e 525 deles. As contagens se sobrepõem. Houve 231 quadros acima de 50 ms. No pior quadro, 22803, a simulação levou 155,23 ms, a leitura de arquivos levou 22,21 ms e não houve navegação registrada.

Nas primeiras e últimas 45 janelas, a simulação passou de 4,50 para 11,77 ms, o desenho de 14,97 para 16,64 ms e a navegação de 0,35 para 0,45 ms. O percurso varia. A B48 não distingue se o aumento veio do número de atores, dos scripts ou da física. A pior janela terminou no quadro 22440 com 24,03 FPS, 15,66 ms de simulação e 24,20 ms de desenho.

## Alterações da B49

- Reutilizar a descrição dos parâmetros de chamadas nativas e evitar nova validação do mesmo evento Tick. Manter a verificação de estado, exclusão e início da partida. Assinaturas fora do padrão conservam a varredura original.
- Encerrar subpassos físicos vazios só quando não há física nem contato pendente aplicável. Preservar a espera por fim de animação, interpolação e temporizadores. Reaproveitar o índice da última sequência enquanto o nome coincidir. Manter frequência, dificuldade, percepção, rotas e decisões dos bots.
- Registrar TICK_SAMPLE a cada 120 quadros com chamadas, atores com física ativa e a classe da chamada individual mais demorada. É uma amostra, não o custo acumulado da classe. Usar tick_sample_every=0 para medir sem a instrumentação.
- Na inicialização, após instalar o perfil, examinar somente arquivos regulares na raiz de ux0:data/nerfvita. Remover logs antigos reconhecidos, inclusive cópias numeradas, perfis render-BNN.cfg anteriores à B49 e seus temporários .cfg.new. Isso inclui perfis antigos editados manualmente. Para guardá-los, copiar ou renomear antes da primeira execução. A opção cleanup_old_versions=0 no render-B49.cfg desliga a rotina. O registro CLEANUP informa contagem, bytes e erros.
- Preservar o log corrente e o anterior da B49, versões futuras, saves, conteúdo do jogo, dumps e marcadores de recuperação B28 ainda usados. Uma falha na enumeração cancela a limpeza. O benefício esperado é espaço livre, sem ganho de FPS atribuído à limpeza.

## Orçamento histórico da B48

A referência é 25,84 ms por quadro. Para 50 FPS faltam 5,84 ms (22,6% do intervalo), para 55 faltam 7,66 ms (29,6%) e para 60 faltam 9,18 ms (35,5%). Estes percentuais medem tempo de quadro, não pontos de utilização da CPU.

| Redução hipotética na simulação | Economia média | FPS teórico | Janelas com pelo menos 50 FPS |
| --- | ---: | ---: | ---: |
| 0% | 0 ms | 38,69 | 44 de 178 |
| 10% | 0,74 ms | 39,83 | 48 de 178 |
| 20% | 1,48 ms | 41,04 | 53 de 178 |
| 30% | 2,21 ms | 42,32 | 57 de 178 |

O cálculo subtrai a fração de tick_us de total_us em cada janela e mantém os demais tempos constantes. Ele não prevê o ganho real da B49. Mesmo eliminando hipoteticamente toda a simulação, sobrariam 18,46 ms. Para 60 FPS será necessário reduzir também o desenho.

## B49 e B50 no console

Na B49, a pior janela ficou em 26,76 FPS. Dos 4.080 quadros, 37 passaram de 50 ms. A média de 23,79 ms inclui 17,12 ms de desenho e 4,74 ms de simulação. Dentro do desenho, o HUD consumiu 7,51 ms e a visibilidade 4,22 ms. O envio de malhas processou 5.045.839 triângulos. Para 50 e 60 FPS, essa amostra precisaria economizar respectivamente 3,79 e 7,12 ms por quadro.

O log da B50, commit 03f0156, termina aos 8,12 s do mapa. O analisador descarta as duas janelas de aquecimento após a chegada dos quatro bots. Restam zero janelas de combate. A leitura de 8 s durante a carga do mapa fica fora da comparação.

| Últimos 120 quadros da B50, ainda em aquecimento | Valor |
| --- | ---: |
| Média | 54,41 FPS |
| P95 / P99 | 21,37 / 28,73 ms |
| Desenho | 11,72 ms |
| Visibilidade / HUD, incluídos no desenho | 4,79 / 3,47 ms |
| Simulação | 3,98 ms |
| Espera pela fila GL | 0,017 ms |
| Espera pelo limitador | 1,12 ms |

No quadro 599 houve 264 chamadas de física e 50 atores com física ativa na amostra. O custo na thread principal justifica revisar o despacho de física e a preparação de desenho. A espera GL mede a fila, sem informar a ocupação interna da GPU. A B50 reutiliza projeções e rotações e registra MATRIX_CACHE e TICK_BREAKDOWN. Os tempos de eventos aninhados podem se sobrepor.

## B51 experimental

A etapa tools/b51.py modifica as fontes fixadas da SurrealEngine durante a preparação do VPK. Mantém resolução, frequência de decisão dos bots, regras de colisão e limite de 60 FPS.

| Opção em render-B51.cfg | Efeito com valor 1 |
| --- | --- |
| ground_single_trace | Em movimentos comuns até um piso válido, usa o mesmo resultado para testar a inclinação e executar o passo. Mantém a sequência de contatos e o caminho anterior para objetos especiais. |
| bsp_indexed | Lê os vértices do mapa pelos índices originais na visibilidade serial e paralela. Preserva a cópia ordenada em portais, espelhos e polígonos fora do limite. |
| mesh_topology | Reaproveita índices e UVs de modelos carregados. Reserva 288 KiB para dados e 256 entradas de controle. Revalida os limites de cada pose. |
| light_pack_neon | Converte quatro pixels de iluminação por vez no ARM e usa a conversão escalar para a sobra. |

As quatro opções vêm ligadas. Para comparar, alterar uma por vez para 0 e reiniciar. Desligar o reuso de índices não libera a reserva estática. Desde a B50, cleanup_old_versions=0 preserva arquivos anteriores. O valor 1 ativa a limpeza, inclusive de perfis antigos personalizados.

A engine também evita o despacho vazio de física quando não há contato pendente e usa argumentos na pilha nas chamadas de desenho e de atualização do console. PLAYER_COST registra tempos acumulados do jogador e ground_reuses por 120 quadros. MESH_WORK registra topology_hits e topology_tris.

## B51 no console

O log do commit ef86807 registra 2.760 quadros válidos em PM-Amateur, com quatro WarBots, CPU a 500 MHz e GPU a 222 MHz. As sessões da B49 e B51 têm duração e trajetos diferentes. A B50 só registrou aquecimento. Esses dados mostram onde a B51 gastou tempo, sem isolar o custo de cada alteração.

| Quadros da B51 | FPS médio | Simulação | Navegação dentro da simulação | Desenho | Passos com piso confirmado por quadro |
| --- | ---: | ---: | ---: | ---: | ---: |
| 961–1.800 | 43,30 | 5,54 ms | 0,84 ms | 15,38 ms | 14,4 |
| 1.801–2.520 | 25,81 | 9,67 ms | 2,53 ms | 27,07 ms | 23,3 |
| 3.241–3.720 | 21,95 | 23,25 ms | 2,46 ms | 20,44 ms | 67,7 |
| 961–3.720, partida inteira medida | 31,17 | 10,34 ms | 1,78 ms | 19,70 ms | 27,3 |

O pior bloco de 120 quadros caiu para 20,24 FPS. Dos 266 quadros acima de 50 ms, 136 registraram mais de 6 ms de navegação. O quadro 2153 gastou 57,28 ms em duas chamadas de navegação. Nas amostras 3359 e 3599, uma única chamada de física consumiu mais de 14 ms. O total de confirmações de piso inclui todos os atores e subpassos. A B52 mede separadamente quantas repetições dispensou.

O pior quadro foi o 2283. Dos 180,59 ms, a reconstrução de iluminação consumiu 132,14 ms. Na partida, o HUD custou 7,18 ms e a visibilidade 5,62 ms por quadro, ambos incluídos no desenho. A espera GL foi de 0,014 ms em média. O log não mede a ocupação interna da GPU.

## B52 experimental

A integração em tools/b52.py modifica a engine no preparo do VPK. A simulação mantém o passo máximo de 20 ms, a frequência dos scripts dos bots e os candidatos de navegação. A resolução permanece em 960 × 544.

| Opção em render-B52.cfg | Trabalho reduzido |
| --- | --- |
| world_sweep_reuse=1 | Reutiliza colisões exatas com o cenário estático entre passos e buscas. As 4.096 entradas armazenam índices e valores numéricos. A chave inclui a geração do modelo e do mapa. Atores e plataformas móveis continuam sendo testados ao vivo. |
| sweep_actor_bounds=1 | Evita a interseção detalhada de cilindros fora da área do movimento. O ator que se move também deixa de testar colisão consigo mesmo. |
| walk_retry_guard=1 | Encerra as tentativas restantes do subpasso do bot após duas tentativas completas contra a mesma parede estática, sem avanço, consumo de tempo, mudança de velocidade, aceleração ou objetivo. Pode reduzir eventos repetidos de parede. Verificar cantos e escadas. |
| region_reuse=1 | Reaproveita a folha BSP do corpo, pés e cabeça quando a posição é idêntica. Consulta o ator da zona a cada uso. |
| clip_pairs=1 | Percorre as duas bordas do polígono juntas e evita preencher duas tabelas por linha. Mantém o método anterior para contornos irregulares e intervalos curtos. |
| light_warm_ms=1200 | Antecipa luzes estáticas durante a carga. O orçamento de 1,2 s é verificado entre superfícies. A reserva estimada é de até 8 MiB e respeita a folga do heap. A primeira exibição confere a versão da luz e as coordenadas antes de reutilizar as cores. |

Alterar uma opção para 0 e reiniciar permite comparar esse recurso. LIGHT_WARM informa tempo, bytes estimados e mapas preparados. ENGINE_COST informa consultas e acertos no cenário fora das buscas, regiões reaproveitadas, testes de cilindro dispensados, repetições de caminhada poupadas e mapas de luz aproveitados. REACH_BATCH mantém os contadores das buscas.

## B52 no Vita e prioridades da B53

Os dois arquivos B52 têm o mesmo SHA-256. A sessão de PM-Amateur com quatro WarBots (e2db4e7) contém 192 janelas completas de combate, 23.040 quadros. A média foi 41,39 FPS, com 1.969 quadros acima de 33,33 ms, 88 acima de 50 ms e uma janela mínima de 25,14 FPS.

| Média por quadro | Partida | 10 janelas abaixo de 30 FPS |
| --- | ---: | ---: |
| Desenho | 15,60 ms | 25,57 ms |
| HUD dentro do desenho | 6,96 ms | 8,47 ms |
| Canvas.DrawActor dentro do HUD | 2,86 ms | 4,07 ms |
| Visibilidade dentro do desenho | 4,53 ms | 6,83 ms |
| Simulação | 6,44 ms | 8,09 ms |

O quadro 23534 levou 200,73 ms, incluindo 157,36 ms de simulação. Houve 26,63 ms de leitura de arquivos e zero tempo registrado em navegação nesse quadro. A origem do restante do pico continua em investigação. A espera GL média de 0,013 ms mede a fila. A ocupação da GPU permanece desconhecida.

O caminho anterior expandiu 27.654.862 triângulos em cerca de 4,65 GB de dados de vértices durante a partida. O cache de VBO era consultado depois dessa expansão. A B53 envia índices de 16 bits para a GPU em lotes opacos reutilizados de 16 a 1.024 triângulos com pelo menos 25% de redução de vértices. Mantém a ordem, separa emendas UV e copia os índices para a fila do quadro. O custo adicional fixo é 152 KiB para índices e tabela temporária. A interpolação e a iluminação de malhas já usavam o shader. A física e a IA continuam na CPU.

A guarda de caminhada da B52 registrou zero iterações poupadas. A B53 a desliga por padrão. MESH_WORK indica indexed_draws e vertices_saved. Cada vértice evitado poupa 56 bytes de preparação, descontando 6 bytes de índices por triângulo indexado. Comparar gpu_indexed=1 e 0 no perfil render-B53.cfg, mantendo o mesmo mapa e a mesma rota. Conferir animações, HUD, texturas e quedas após dez minutos. Medir o custo de PostRender e identificar os pacotes lidos durante os picos antes de ampliar a pré-carga.

## Servidores comunitários

Em 14/12/2026 a [lista pública da 333networks](https://master.333networks.com/json/nerfarena?r=100) retornou zero servidores de Nerf. Servidores privados ou não anunciados podem existir. A consulta manual no computador usa `python3 tools/multiplayer_discovery.py`, com intervalo de oito minutos. O VPK continua offline. A engine força NM_StandAlone e as classes UNetDriver e UNetConnection estão vazias. Para jogar em servidores existentes, implementar o protocolo UE1 da versão do jogo, negociação de pacotes, canais confiáveis, replicação e correção de movimento. Validar em rede local com servidor de PC antes do teste comunitário.

## B53 no Vita e experimento B54

Nas 184 janelas da B53, a média caiu 0,8% frente à B52, mas a pior janela de 120 quadros subiu de 25,14 para 29,22 FPS. A taxa acima de 33,33 ms caiu 17,9% em termos relativos. Acima de 50 ms, passou de 88/23.040 para 47/22.080 (−44,3%). Ainda houve 19.828 quadros com trabalho acima de 16,67 ms.

O desenho levou 15,72 ms em média, incluindo 7,03 ms de HUD e 4,59 ms de visibilidade. A atualização do jogo levou 6,63 ms. A espera GL de 0,012 ms não mede a ocupação da GPU. Entre os 1.549 quadros lentos, 1.116 tiveram visibilidade de pelo menos 5 ms, 1.030 tiveram atualização de pelo menos 8 ms e 992 tiveram PostRender de pelo menos 4 ms. Há sobreposição. No quadro 24026, dos 212,57 ms, a atualização consumiu 158,86 ms e o desenho 51,91 ms. Foram lidos 188.550 bytes em 26,71 ms, tempo que pode estar incluído nas etapas anteriores. Investigar carregamentos e classes de atores nesse ponto.

Na sessão completa, MESH_WORK registrou 148.836 desenhos indexados e 70.337.121 vértices cuja expansão foi evitada. São 3,94 GB de escritas brutas acumuladas antes do custo dos índices. Nenhum lote alcançou o limiar do trabalho paralelo de malhas.

A B54 reserva menos de 680 KiB para 32 entradas de até 384 vértices únicos. Na segunda ocorrência grava o resultado e a partir da terceira pode copiá-lo para a fila do quadro. A chave verifica a geração da topologia, ambos os deslocamentos e os quatro fatores de textura. A GPU continua interpolando a animação a cada desenho. A IA e a resolução permanecem iguais.

## Regressão na sessão B54

Em PM-Amateur, quatro WarBots, CPU 500 MHz e GPU 222 MHz, a pior janela caiu para 20,65 FPS. Houve 308 quadros acima de 50 ms (6,11%). Em 2.317 dos 2.483 quadros lentos, a atualização levou pelo menos 8 ms. O desenho passou de 15,72 para 15,53 ms e a atualização passou de 6,63 para 17,76 ms. As amostras de física a cada 120 quadros subiram de 3,42 para 11,41 ms em média. WBVince foi o ator mais caro em 23 das 42 amostras. As consultas ao mundo subiram de 81 para 216 por quadro. A janela encerrada em 5160 teve 51.330 consultas, 48.656 atendidas pelo cache.

A sessão completa teve 23.354 acertos e 7.969 falhas no cache de poses. As partidas têm durações e trajetórias distintas. Os dados não isolam o efeito do cache. A B55 conserva o cache e testa a hipótese de repetição de colisões sem avanço.

## Próximas etapas

1. **Validar B55.** Alternar `walk_retry_guard=1` e `0` em `render-B55.cfg`, reiniciando o jogo. Repetir a mesma rota com quatro bots. Conferir `walk_attempts`, `walk_stalls`, `walk_retries_saved`, consultas por quadro e tempo de atualização. A guarda só encerra novas tentativas no mesmo subpasso após dois bloqueios seguidos pelo mesmo obstáculo sem avanço ou consumo de tempo. Conferir encontros entre bots, cantos, escadas, plataformas e eventos de contato. Se houver mudanças de comportamento, desativar a guarda. Se não houver economia, rastrear chamadas de movimento durante eventos de colisão. Testar `mesh_pose_cache` separadamente mantendo a guarda fixa.
2. **Reduzir quedas.** Comparar P95 e P99, pior janela e quadros acima de 33,33 e 50 ms. Buscar menos de 1% acima de 33,33 ms e eliminar quedas sustentadas abaixo de 30 FPS. Cruzar ENGINE_COST, PLAYER_COST, TICK_BREAKDOWN, SLOW_COST e MESH_WORK com o custo de visibilidade e HUD.
3. **Medir a margem para 60 FPS.** O limitador espera no mínimo 16.667 µs entre inícios de quadro. Separar atrasos do agendador com pace_us e contar estouros de trabalho com work_over_16667. Verificar também a fluidez de apresentação no console. Buscar 1.800 quadros seguidos com trabalho dentro do orçamento e verificar a taxa efetivamente entregue.
4. **Avaliar P2P depois da estabilidade.** Repetir em três mapas. Buscar pelo menos 50 FPS em 95% das janelas e P95 local até 18 ms. Só então medir o custo de dois Vitas em rede local com um anfitrião autoritativo, atualizações a 10–20 Hz e interpolação. A B54 mantém a rede desligada.
