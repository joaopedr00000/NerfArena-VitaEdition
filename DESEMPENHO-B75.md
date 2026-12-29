# Desempenho — B75

## Medição de referência: B73 no aparelho

Os dois anexos eram idênticos. SHA-256 do log: `f57f926c8fa3876aa68c26934d31807f4e724891e885bbae3c8e5633172afd21`. A análise conta cada quadro uma vez. `tools/profile75.py` calcula FPS por `1.000.000 × soma(n) / soma(total_us)` e marca janelas que atravessam o início de um carregamento.

55.080 quadros, 459 janelas de 120 quadros, 44,16 FPS incluindo transições e 44,90 FPS nas demais janelas. Das 112 janelas abaixo de 40 FPS, 8 contêm carregamento. As outras 104 estão distribuídas abaixo. Os percentis são medianas dos percentis de cada janela, pois os tempos individuais de todos os quadros não estão disponíveis.

| Mapa | Janelas | FPS | Abaixo de 40 | P95 / P99 (ms) | Trabalho médio sem espera do limitador (ms) |
|---|---:|---:|---:|---:|---:|
| RR-Amateur | 3 | 58,58 | 0 | 16,87 / 16,92 | 7,80 |
| PM-Amateur | 223 | 48,48 | 23 | 26,13 / 31,51 | 19,08 |
| Nerf-Plaza | 23 | 29,25 | 17 | 111,29 / 118,05 | 29,70 |
| PM-Sequoia | 202 | 43,85 | 64 | 29,88 / 54,44 | 21,08 |

RR-Sequoia só aparece em janelas de transição. A primeira carga de PM-Amateur levou 7,37 s; o tempo acumulado de leitura do cartão cresceu 4,41 s. As categorias de tempo podem se sobrepor: a arma está dentro do HUD, e a iluminação pode estar dentro do desenho das superfícies opacas.

## Intervenções

- **Plaza e Sequoia:** 499 de 499 quadros acima de 33,33 ms na Plaza e 2.523 de 2.615 em PM-Sequoia também gastaram ao menos 5 ms refazendo iluminação. A reconstrução individual mais cara chegou a 105,13 ms na Plaza. A B75 separa a parte fixa da animada em superfícies elegíveis, verifica a composição das luzes e as coordenadas e mantém o caminho completo quando faltam memória ou dados válidos. A ordem das somas de ponto flutuante pode mudar ligeiramente. O orçamento de 3.500 µs passou a considerar também o custo anterior das luzes estáticas animadas. Uma atualização individual ainda pode ultrapassar esse orçamento.
- **Sombras e efeitos:** a filtragem horizontal usa uma tabela de 256 entradas; as bordas preservam os vizinhos reais. Ondas grandes podem ocupar três núcleos. Luzes de raio finito evitam blocos fora do alcance. O cache de iluminação continua com 96 posições, agora em 24 grupos de quatro e com comparação integral dos dados. O aparecimento de projéteis preserva a árvore de luzes fixas quando os índices e limites permanecem iguais.
- **Armas e HUD:** em PM-Amateur o HUD custou 6,82 ms por quadro, incluindo 2,62 ms no desenho de atores pelo Canvas. O motor encerra a coleta de luzes de malhas no limite de oito já usado pelo renderizador; objetos móveis do cenário mantêm a lista completa. A segunda passagem pula sequências opacas, e a busca pela última textura alternativa só ocorre uma vez por montagem. A auditoria detalhada do HUD foi desligada. As métricas agregadas continuam ativas.
- **Visibilidade, colisões e cartão:** antecipação de leitura de nós BSP, remoção de um segundo teste do plano de recorte já identificado e descarte conservador de caixas claramente distantes antes do teste de interseção. A seleção automática de visibilidade continua: 58 escolhas seriais, 4 paralelas em Plaza e 8 paralelas em PM-Sequoia. Ao carregar arquivos inteiros, blocos contíguos já lidos a partir de 128 KiB são reaproveitados.
- **Gameplay:** preservada a base da B74, incluindo rampa livre, portais e miras por arma. O aviso de `PM-Amateur.Mover19` motivou ativar a alternativa `StandOpenTimed` já disponível. Confirmar no aparelho.

## Referências dos ports

| Projeto | Aplicação ou verificação |
|---|---|
| [Carpocalypse2](https://github.com/Link4Electronics/Carpocalypse2) | Última posição usada no cache de vértices e igualdade integral via NEON com leitura antecipada. |
| [mvc2-vita](https://github.com/zSamyMan/mvc2-vita) | Leitura antecipada de geometria e revisão do carregamento em segundo plano. |
| [Crash Nitro Kart](https://github.com/MetalSyntax/Crash-Nitro-Kart-iOS-vita) | CPU 444 MHz e GPU 222 MHz já solicitadas pelo port. Os valores efetivos ficam no log. |
| [Infinity Blade](https://github.com/samicocm12/infinity-blade-vita) | Mantidos os caches de shaders e de formatos de vértices da vitaGL. |
| [FIFA Street 2](https://github.com/vitarchy/fifa-street-2-xbox-vita) | Uma falha ao apagar o marcador de teste de VBO deixa de repetir `glFinish` e a remoção do arquivo a cada desenho. |
| [World Pro Wrestling D](https://github.com/TheFeltedMan/world-pro-wrestling-d-vita) | Reúso de resultados com invalidação e menos consultas de paleta. |
| [Rusted Moss](https://github.com/Botarguirix/RustedMossVita) | Priorização por medições do aparelho. O log de quadros não contém o perfil de contadores necessário para PGO do compilador. |

## Comparação

Use `py tools/profile75.py caminho/nerf.log B75-janelas.csv`. Repita o percurso e a quantidade de bots da B73. Confira `work_over_16667`, `over_33333`, `over_100000`, o tempo do HUD e os picos de iluminação. Em `STABILITY`, `steady_hits` e `steady_builds` contam reutilizações e criações da base fixa. `peak_map` é o índice do mapa de luz com a reconstrução mais cara na janela; `peak_texels` e `peak_lights` indicam o tamanho e o número de luzes da lista estática.

Os testes locais verificam código e empacotamento. A B75 ainda precisa de medição em hardware real.
