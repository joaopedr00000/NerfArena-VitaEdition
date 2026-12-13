# B40 no PS Vita

A meta é manter cada quadro dentro de 16,67 ms a 960 × 544. A B40 é experimental e ainda precisa de medição no console. O pacote usa o mesmo identificador de aplicativo, `NERF00001`. Os dados comerciais do jogo continuam externos ao VPK.

## O que a B39 mostrou

A sessão veio da compilação `594fb4c`, com CPU a 500 MHz, GPU a 222 MHz, quatro WarBots iniciados e limite de 60 FPS. O mapa foi PM-Amateur. O analisador excluiu menus e as primeiras duas janelas de 120 quadros após as transições. As 94 janelas aceitas somaram **11.280 quadros a 39,25 FPS**, incluindo períodos de câmera parada e em movimento. A sequência contínua mais longa teve 5.760 quadros. O registro de inicialização dos bots não comprova que os quatro ficaram visíveis durante a partida inteira.

| Medida da B39 | Resultado |
|---|---:|
| Tempo médio entre inícios de quadro | 25,48 ms |
| Desenho, incluindo cena e interface | 18,45 ms |
| Atualização da simulação | 5,12 ms |
| Navegação, já incluída na simulação | 0,65 ms |
| Áudio | 0,41 ms |
| Espera pela fila GL, já incluída no desenho | 0,013 ms |
| Espera do limitador | 0,37 ms |
| Quadros acima de 33,333 ms | 1.759 de 11.280 (15,59%) |
| Janela mais lenta | 23,66 FPS |
| Maior tempo de quadro medido | 288,32 ms |

Para chegar à média de 60 FPS, faltava reduzir **8,81 ms por quadro**. O tempo de execução da thread principal dividido pelo tempo decorrido foi de aproximadamente 95%. Para as duas threads de trabalho, os valores individuais foram de cerca de 5% cada. A thread GL registrou aproximadamente 8%. Esses valores vêm dos contadores de threads e não medem a ocupação da GPU.

A reconstrução de mapas de luz consumiu em média 0,93 ms por quadro, chegando a 4,31 ms na janela de maior custo dessa etapa. A checagem de luzes estáticas custou em média 0,39 ms. Houve cerca de 1.373 triângulos por quadro no caminho programável das malhas. No quadro de 288 ms, o pós-desenho da interface durou 253 ms e as leituras de arquivo somaram 241 ms. Esses intervalos podem se sobrepor.

## O que mudou

A preparação aplica `tools/vita_runtime.patch` sobre a engine e o port já adaptados pela B39. As revisões externas continuam fixadas em `tools/prepare.sh`. O perfil instalado pela B40 é `ux0:data/nerfvita/render-B40.cfg`. Alterações nesse arquivo só entram em vigor ao reiniciar o jogo.

| Ajuste padrão | Hipótese e controle para comparação |
|---|---|
| `mesh_stream=1` | Em grupos contíguos de 4 a 2.000 triângulos opacos do mesmo material, preencher diretamente a memória da fila GL. A ordem de desenho e o cálculo das UVs são preservados. Usar 0 para comparar com o envio anterior. |
| `light_overlap=1` | Permitir que a iluminação avance enquanto a thread principal processa o BSP. Há sincronização antes de desenhar, de disparar o evento de portal e de reutilizar os workers. Os temporizadores detalhados podem desativar a sobreposição. |
| `light_reuse=1` | Consultar a marca de atualização calculada no início do quadro quando a lista dinâmica já foi validada. Uma mudança de integrantes também invalida o mapa de luz. |
| `light_fixed_cache=1` | Reservar o cache de resultados exatos para luzes fixas. As móveis continuam sendo calculadas. Evitar a consulta ao heap quando os vetores já têm capacidade. |
| `atlas_compare=1` | Comparar os bytes finais do mapa de luz antes de reenviar à GPU. A área temporária é de 16 KiB. Páginas vencidas, novas e redimensionadas continuam sendo enviadas. |
| `hud_block_reads=1` | Evitar que leituras pequenas da interface acionem uma leitura integral de pacote acima de 128 KiB. Uma leitura grande solicitada diretamente pelo jogo ainda pode bloquear. |
| `inventory_worker_min_edges=768` | Permitir a execução em outra thread de buscas médias com o grafo já preparado. Restaurar 2048 para comparação. Na sessão B39 inteira, houve 479 construções, 306 acertos de cache e 173 buscas abaixo do limite anterior. |

O índice de rotas usa posições de 16 bits e conserva a ordem original da lista. O armazenamento reutilizado contém apenas dados numéricos. A busca por colisão separa o espaço da thread principal do espaço da única varredura de mundo assíncrona. A pilha de travessia pode crescer além de 64 entradas. Também foram retiradas inicializações locais de configuração da thread GL. Na biblioteca de interface, o índice de ordem dos estilos e a chave de ordenação usam 64 bits para que o deslocamento de 32 bits seja válido no processador do Vita.

## Como validar

1. Usar a mesma combinação de mapa, quatro bots, rota, resolução e clocks. Repetir a sequência com movimento de câmera, troca de itens, efeitos de luz, colisões, PDA e retorno ao mapa. Comparar sessões frias e aquecidas separadamente.
2. Conferir a versão e o commit na primeira linha de `ux0:data/nerfvita/nerf-B40.log`. Guardar o arquivo antes de outra sessão. A versão anterior é rotacionada para `nerf-B40-prev.log`.
3. Rodar `python3 lab/frame_budget.py nerf-B40.log --fps 60` e comparar com o mesmo comando para a B39. O código de saída 1 indica que o critério de tempo falhou ou faltam amostras. O critério exige 1.800 quadros consecutivos, nenhuma lacuna e nenhum quadro elegível acima de 16.667 µs.
4. Verificar `render_cost.complete` e os tempos das etapas. `work_over_16667` desconta apenas o tempo do limitador. A contagem principal conserva a espera real, incluindo atrasos do sistema ao acordar a thread. `light_join` mede a espera explícita restante. Uma sincronização dentro da visibilidade entra em `visibility`. `hud` agrega os callbacks de pré-desenho, sobreposição e pós-desenho.
5. Conferir `stream_tris`, `reused_lists`, `atlas_saved`, `hud_whole_skipped` e `ROUTE_STAGE submitted`. Registrar falhas de shader, artefatos de luz, ordem de transparências, travamentos e crescimento de heap após trocar de mapa. Mudar um ajuste por vez e repetir a mesma sequência.

## Validação automatizada

Com as dependências da preparação instaladas, rodar em um checkout limpo. A preparação recria os checkouts temporários abaixo de `work/flipendo`.

```sh
bash tools/prepare.sh
bash tools/test_host.sh
python3 lab/b40/check.py
```

O teste adicional em Linux compila trechos gerados com ASan e UBSan, substituindo serviços do Vita por equivalentes de teste. Ele compara 20.000 varreduras simultâneas, exercita 300 buscas de 1.000 arestas com chamadas aninhadas e confere a saída do analisador em dados sintéticos. No teste de leitura, o 24º acesso disperso a um arquivo de 3.333.973 bytes passou de uma leitura integral para 16.384 bytes durante o HUD. O conteúdo solicitado permaneceu igual. O teste mede bytes lidos nesse cenário. Os tempos da B40, a estabilidade visual e a temperatura dependem de uma nova execução em hardware.
