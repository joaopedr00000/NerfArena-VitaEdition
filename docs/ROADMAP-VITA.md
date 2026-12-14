# Roadmap para 60 FPS no PS Vita

A referência inicial é o [LAB08](B44-LAB08.md). O melhor perfil mediu 58,17 FPS, P95 de 18 ms, P99 de 26,5 ms e quatro quadros acima de 33,33 ms. A B44 é o primeiro candidato para validação. Ainda falta medir seu desempenho no console.

| Prioridade | Próxima entrega | Critério para avançar |
| --- | --- | --- |
| 1. Validar a B44 | Repetir PM-Amateur com quatro bots, 20 s de aquecimento e 90 s de jogo. Alternar os limites 384 e 768 por três rodadas cada, com o mesmo trajeto e equipamento. | Comparar a mediana das rodadas, P95, P99 e quadros acima de 33,33 ms. Manter 768 se a melhora se repetir sem falhas visuais. |
| 2. Reduzir picos de navegação | Medir separadamente seleção de destinos, simulação de caminhada, colisão estática e obstáculos móveis. Investigar a repetição de consultas idênticas dentro da mesma busca. | Meta intermediária de P99 abaixo de 8 ms por busca. Conferir decisões de rota e contatos com a versão anterior, inclusive em portas e rampas. |
| 3. Reduzir o custo do HUD | Medir tempo de scripts, texto, ícones e modelos em primeiro plano. Reutilizar geometria apenas quando animação, material e iluminação coincidirem. | Buscar pelo menos 0,6 ms de economia média no desenho em partidas comparáveis. Conferir transparências, animações e troca de itens. |
| 4. Ajustar visibilidade e iluminação | Comparar o modo automático com o serial em três mapas. Usar RENDER_SPIKE para localizar reconstruções de luz caras e medir bytes de textura enviados. | Reduzir o P99 sem ocultar superfícies, introduzir cintilação ou aumentar a espera gráfica. |
| 5. Validar memória e estabilidade | Rodar 30 minutos com trocas de mapa, repetir com oito bots e registrar heap, memória gráfica, temperatura quando disponível e tempos de quadro. | Sem travamentos, crescimento contínuo de memória ou perda progressiva de desempenho. Separar o teste de estresse do resultado com quatro bots. |

## Critério de conclusão

Registrar o commit, mapa, clocks, quantidade de bots e arquivo de configuração em cada rodada. Medir o intervalo real entre quadros e o trabalho sem o limitador separadamente. Só declarar 60 FPS sustentados após repetir a medição no Vita com pelo menos 1.800 quadros elegíveis consecutivos, sem lacunas e sem ultrapassar 16.667 µs no teste estrito. Publicar também os percentis e os piores quadros das rodadas completas.
