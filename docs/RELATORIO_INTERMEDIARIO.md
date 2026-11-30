# Relatório Intermediário - Simulador de SO

Data: 2026-11-09 (Entrega Intermediária)
Status: 60% estimado

## Funcionalidades Concluídas

| Item | Status | Localização | Testes |
|------|--------|-------------|--------|
| Repositório estruturado (pastas, Git) | ✓ Completo | / | N/A |
| Simulador de eventos discretos (relógio, fila, log) | ✓ Completo | `simulador/nucleo.py` | `tests/test_nucleo.py` (22 testes) |
| Modelos de processos e threads (PCB, TCB, Estado) | ✓ Completo | `simulador/processos.py` | `tests/test_processos.py` (26 testes) |
| Transições de estado validadas | ✓ Completo | `simulador/processos.py::mudar_estado()` | Validadas em testes |
| Política FCFS | ✓ Completo | `simulador/escalonamento.py::PoliticaFCFS` | `tests/test_escalonamento.py` (22 testes) |
| Política Round-Robin com quantum | ✓ Completo | `simulador/escalonamento.py::PoliticaRoundRobin` | Validada em testes |
| Política Prioridade Preemptiva | ✓ Completo | `simulador/escalonamento.py::PoliticaPrioridade` | `tests/test_sistema.py::test_prioridade_preemptiva` |
| Mecanismo de escalonamento (separado de políticas) | ✓ Completo | `simulador/escalonamento.py::Escalonador` | Validado em testes |
| Despacho e preempção | ✓ Completo | `simulador/sistema.py::_despachar()`, `_preemptar()` | `tests/test_sistema.py` (12 testes) |
| Troca de contexto configurável | ✓ Completo | `simulador/sistema.py::_evento_troca_fim()` | `tests/test_sistema.py::test_troca_contexto` |
| Passsos de CPU (CONSUMIR_CPU) | ✓ Completo | `simulador/sistema.py::_consumir()`, `_tratador_cpu()` | Múltiplos testes |
| Carregador e validador de carga JSON | ✓ Completo | `simulador/carga.py` | `tests/test_carga.py` (29 testes) |
| Configuração validada (CLI) | ✓ Completo | `simulador/configuracao.py`, `simulador/cli.py` | `tests/test_configuracao.py`, `tests/test_cli.py` |
| Cálculo de métricas (retorno, espera, resposta) | ✓ Completo | `simulador/metricas.py` | `tests/test_metricas.py` (4 testes) |
| Log estruturado e relatório de métricas | ✓ Completo | `simulador/nucleo.py::Log`, `simulador/metricas.py` | Validado em testes |
| Entrada/Saída (E/S): Dispositivos disco e terminal, fila FCFS | ✓ Completo | `simulador/es.py` | `tests/test_es.py` (12 testes) |
| Tratadores IO, IO_ASYNC, AWAIT | ✓ Completo | `simulador/sistema.py::_tratador_io*()` | Validados em test_es.py |
| Métricas de utilização por dispositivo | ✓ Completo | `simulador/metricas.py` | `tests/test_es.py::test_metricas_*` |
| Interface CLI (argparse) | ✓ Completo | `simulador/cli.py` | `tests/test_cli.py` (16 testes) |
| Sistema de arquivos hierárquico | ✓ Completo | `simulador/arquivos.py` e `sistema.py` | `tests/test_arquivos.py` |
| Testes unitários | ✓ Completo | `tests/*.py` | 198 testes, todos passando |

**Total**: 198 testes, 0 falhas, ~0.6s.

## Progresso Estimado: 60%

### Justificativa

O núcleo de eventos, os processos e threads, as três políticas de escalonamento, a memória paginada FIFO, os dispositivos com E/S bloqueante e não bloqueante e o sistema de arquivos já estão implementados. A estimativa é aproximada: ainda faltam cargas de demonstração, experimentos reproduzíveis e os artefatos finais de análise.

- **Feito (aproximadamente 60%)**: núcleo, processos/threads, FCFS/RR/prioridade, memória FIFO, disco e terminal FCFS, IO/IO_ASYNC/AWAIT, sistema de arquivos e testes unitários.
- **Falta (aproximadamente 40%)**: cargas io_bound/mista, gerador com semente, experimentos, relatório PDF, diagrama final e testes integrados abrangentes.

## Limitações Conhecidas

1. **Conteúdo abstrato**: o sistema de arquivos guarda metadados, tamanho, cursor e blocos, mas não armazena bytes reais.
2. **Cargas de exemplo limitadas**: ainda não há cargas `io_bound` e mistas com cobertura de memória e E/S.
3. **Sem gerador de cargas**: `--semente` é registrada, mas ainda não alimenta um gerador; as cargas atuais são estáticas.
4. **Sem experimentos**: o diretório `experimentos/` ainda não contém scripts de comparação ou análise.
5. **Sem relatório técnico em PDF**: o relatório final com experimentos ainda precisa ser produzido.
6. **Troca de contexto após finalização**: se outra thread for despachada, a troca de contexto é cobrada como em qualquer mudança de thread.
7. **Preempção durante troca de contexto**: a troca não é interrompida; a prioridade é verificada ao fim dela (`TROCA_FIM`), e um novo despacho pode exigir outra troca.
8. **Integração ainda parcial**: há testes de sistema para escalonamento, memória e E/S, mas faltam cenários abrangentes que combinem muitos processos, memória, dispositivos e arquivos.
9. **Estado do PCB derivado**: o estado do processo é sincronizado a partir dos estados das threads, com precedência para EXECUTANDO, PRONTO e BLOQUEADO.

## Plano para Etapa Final

1. **Cargas**: criar exemplos `io_bound` e mistos com memória, E/S e arquivos, mantendo cargas pequenas para verificação manual.
2. **Gerador de cargas**: gerar JSON reproduzível a partir de `--semente`.
3. **Experimentos**: executar comparações de políticas e parâmetros e gerar tabelas reproduzíveis com interpretação.
4. **Relatório e diagrama final**: documentar os resultados em PDF e revisar o diagrama Mermaid com todos os módulos.
5. **Testes de integração**: cobrir cenários completos com preempção, faltas, filas de dispositivos e operações de arquivo.

## Riscos e Mitigações

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Coerência entre descritores e FCB | Alto | Testar cada operação de arquivo e transição de descritor isoladamente. |
| Arquivos disputando o mesmo disco | Alto | Reutilizar a fila FCFS do dispositivo e verificar a ordem com testes. |
| Resultados de experimentos difíceis de reproduzir | Médio | Fixar a semente das cargas e registrar a configuração completa. |
| Relatório PDF divergir do código | Médio | Gerar os resultados a partir dos scripts e revisar cada tabela/diagrama. |

## Métricas de Sucesso

- [x] Operações de arquivo implementadas e integradas ao disco.
- [ ] Cargas cpu_bound, io_bound e mista reproduzíveis.
- [ ] Testes de integração dos cenários completos.
- [ ] Diagrama de classes atualizado para todos os módulos.
- [ ] Pelo menos três experimentos com interpretação.
- [ ] Relatório técnico em PDF e README atualizado.

## Conclusão

A etapa atual já simula CPU, memória paginada, filas FCFS de disco e terminal, E/S bloqueante e não bloqueante e operações hierárquicas de arquivo integradas ao disco. A etapa final concentra-se nas cargas, nos experimentos e na análise necessária para completar o simulador.
