# Guia de Estudo - Simulador de SO

Este guia ajuda a explicar o código para uma apresentação. Leia nesta ordem, execute os exemplos e use as perguntas para validar compreensão.

## Leitura Recomendada do Código

**Ordem de aprendizado** (cada arquivo tem 200-500 linhas; tempo total ~3h):

1. **`simulador/nucleo.py`** (100 linhas de lógica): Entenda `Relogio`, `FilaEventos`, `Evento`, `Log`, `Simulacao`. Este é o "motor" — simula tempo e eventos.

2. **`simulador/processos.py`** (150 linhas): Estrutura de dados: `Estado`, `TCB`, `PCB`, `Processo`. Como cada thread e processo tem seu próprio estado.

3. **`simulador/escalonamento.py`** (200 linhas): Políticas (FCFS, RR, Prioridade) e o `Escalonador` que as encapsula. Veja como a política é separada do mecanismo.

4. **`simulador/es.py`**: Dispositivos de E/S com fila FCFS. `Dispositivo` é a classe base; `DispositivoBloco` (disco) e `DispositivoCaractere` (terminal) especializam os dispositivos. O serviço dura `tempo_base × tamanho` (IO_ASYNC usa uma unidade). Os tratadores IO, IO_ASYNC e AWAIT bloqueiam ou prosseguem conforme a operação; a conclusão gera evento e interrupção simulada. Métricas incluem tempo ocupado por dispositivo.

5. **`simulador/memoria.py`**
6. **`simulador/sistema.py`** (400 linhas)
7. **`simulador/carga.py`**
8. **`simulador/configuracao.py`**
9. **`simulador/metricas.py`**
10. **`simulador/cli.py`**
**Total**: ~1570 linhas, ~95% do código (excluindo testes).

## Passo a Passo: Cenário Verificacao FCFS

Carga: `cargas/verificacao_fcfs.json`

```json
{
  "processos": [
    {"id": 1, "chegada": 0, "prioridade": 2,
     "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 5}]}]},
    {"id": 2, "chegada": 1, "prioridade": 1,
     "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 3}]}]}
  ]
}
```

Execute:
```bash
python -m simulador --carga cargas/verificacao_fcfs.json --politica fcfs
```

### Log Real (com explicação linha a linha)

```
CONFIG politica=fcfs
CONFIG quantum=None
CONFIG troca_contexto=0
...
[t=0] CHEGADA processo=1 | processo 1 chegou
```
**Instante 0**: Processo 1 chega. Evento CHEGADA dispara `_evento_chegada(P1)` → admite P1 e sua thread T1.

```
[t=0] ESTADO processo=1 | NOVO->PRONTO: admissao do processo
[t=0] ESTADO thread=P1.T1 | NOVO->PRONTO: admissao da thread
```
**Mudanças de estado**: PCB e TCB saem de NOVO. Método `mudar_estado()` em `processos.py::PCB` e `TCB` registra isso no log. Causa obrigatória: "admissao do processo/thread".

```
[t=0] ADMISSAO processo=1 | processo 1 admitido
```
**Log de admissão**: Registrado em `sistema.py::_evento_chegada()` após mudar estado.

```
[t=0] ESTADO thread=P1.T1 | PRONTO->EXECUTANDO: despacho
[t=0] DESPACHO thread=P1.T1 | P1.T1 despachada
```
**Despacho**: CPU está livre, chamada `_despachar()`. Escolhe T1 (única pronta), inicia execução. Método `_iniciar_execucao()` muda estado PRONTO→EXECUTANDO.

```
[t=0] ESTADO processo=1 | PRONTO->EXECUTANDO: estado das threads mudou
```
**Estado do processo**: Após despacho, `sincronizar_estado_pcb()` atualiza PCB para refletir que tem thread em EXECUTANDO.

```
[t=1] CHEGADA processo=2 | processo 2 chegou
[t=1] ESTADO processo=2 | NOVO->PRONTO: admissao do processo
[t=1] ESTADO thread=P2.T2 | NOVO->PRONTO: admissao da thread
[t=1] ADMISSAO processo=2 | processo 2 admitido
```
**Instante 1**: P2 chega; T2 é admitida em PRONTO. Como T1 está em EXECUTANDO e não há preempção (FCFS), T2 entra na fila.

```
[t=5] ESTADO thread=P1.T1 | EXECUTANDO->FINALIZADO: fim dos passos
[t=5] FINALIZACAO thread=P1.T1 | P1.T1 finalizada
[t=5] ESTADO processo=1 | EXECUTANDO->FINALIZADO: todas as threads finalizadas
```
**Instante 5**: T1 executa 5 u.t. (duracao: 5), termina seu passo. `_evento_fim_fatia()` decrementa `restante_passo_atual` a 0, avança contador_programa, chama `_executar_passo()` recursivamente. Como não há mais passos, chama `_finalizar(T1)`. T1 muda EXECUTANDO→FINALIZADO, e como P1 tem só uma thread, P1 também finaliza.

```
[t=5] ESTADO thread=P2.T2 | PRONTO->EXECUTANDO: despacho
[t=5] DESPACHO thread=P2.T2 | P2.T2 despachada
[t=5] ESTADO processo=2 | PRONTO->EXECUTANDO: estado das threads mudou
```
**Instante 5 (cont.)**: Após finalizar T1, chama `_despachar()`. T2 é a única pronta, inicia execução.

```
[t=8] ESTADO thread=P2.T2 | EXECUTANDO->FINALIZADO: fim dos passos
[t=8] FINALIZACAO thread=P2.T2 | P2.T2 finalizada
[t=8] ESTADO processo=2 | EXECUTANDO->FINALIZADO: todas as threads finalizadas
```
**Instante 8**: T2 executa 3 u.t., termina. P2 finaliza. Fila de prontos fica vazia, simulação encerra.

### Métricas

```
MÉTRICAS POR PROCESSO:
Proc    Retorno     Espera   Resposta
   1          5          0          0
   2          7          4          4
```

- **Retorno P1**: chegada 0 → finaliza 5 = 5 u.t.
- **Retorno P2**: chegada 1 → finaliza 8 = 7 u.t.
- **Espera P1**: 0 (executa imediatamente após admissão).
- **Espera P2**: 4 u.t. (fica em PRONTO de t=1 a t=5).
- **Resposta P1**: 0 (começa CPU em t=0 = chegada).
- **Resposta P2**: 4 (começa CPU em t=5, chegada t=1).

## 10 Perguntas Esperadas do Professor

### 1. Por que usar um relógio lógico e não simulação em tempo real?

**Resposta curta**: Relógio lógico (inteiro) garante determinismo perfeito. Eventos são processados em ordem exata. Com tempo real, ordem seria não-determinística (concorrência, delays do SO). Além disso, simulação de 1 hora de computador real pode rodar em milissegundos.

**Onde no código**: `simulador/nucleo.py::Relogio.avancar_para()`, `Simulacao.executar()`.

### 2. Por que todo método de transição de estado exige uma "causa"?

**Resposta curta**: Causa documenta o motivo da transição. Obrigatória (não vazia) garante que o desenvolvedor sempre pense no por quê. Registrada no log para auditoria. Exemplo: "NOVO->PRONTO: admissao do processo" deixa claro que foi admissão, não despacho direto.

**Onde no código**: `simulador/processos.py::mudar_estado()`, validação na linha "if not causa or causa.strip() == ''".

### 3. Onde a política de escalonamento é separada do mecanismo?

**Resposta curta**: `PoliticaEscalonamento` (abstrata) define a interface (adicionar, retirar, espiar). `Escalonador` encapsula a política e oferece API pública (tornar_pronto, escolher_proximo). `Sistema` não conhece a política específica, só chama `Escalonador`. Se trocar FCFS por RR, só troca a política; `Escalonador` e `Sistema` não mudam.

**Onde no código**: `simulador/escalonamento.py` (linhas 1-50 classe abstrata, linhas 55-150 políticas concretas, linhas 160-220 Escalonador).

### 4. Por que o desempate é determinístico (ordem de chegada + id)?

**Resposta curta**: Garante reprodutibilidade. Se dois threads têm mesma prioridade, ordem de entrada na fila resolve o empate. Depois, id serve como último critério. Sem determinismo, dois testes idênticos poderiam gerar resultados diferentes (complicaria debug e comparação).

**Onde no código**: `simulador/escalonamento.py::Escalonador._ordem`, incrementado a cada `tornar_pronto()`. `PoliticaPrioridade` usa heap (prioridade, ordem, tid).

### 5. O que acontece se uma thread termina exatamente no fim do quantum?

**Resposta curta**: Fim de fatia (`_evento_fim_fatia`) decrementa restante_passo_atual. Se zero, passo termina e PC avança. Se há mais passos e quantum zerou, verifica se há prontos; se não, renova quantum. Se não há mais passos, chama `_finalizar()`. Sem "exatamente no fim", não há preempção.

**Onde no código**: `simulador/sistema.py::_evento_fim_fatia()`, linhas 280-310.

### 6. Por que clock lógico permite múltiplos eventos no mesmo instante?

**Resposta curta**: Eventos agendados para t=5 são processados em ordem (por prioridade, depois ordem de agendamento). Log mostra todos com [t=5], mas ordem é determinística. Exemplo: CHEGADA, depois ADMISSAO, mesmo instante — ordem é fixa.

**Onde no código**: `simulador/nucleo.py::Evento.__lt__()`, heap order por (tempo, prioridade, ordem). Múltiplas ações no mesmo `t` são executadas sequencialmente.

### 7. Como o sistema detecta e impede deadlock?

**Resposta curta**: Nesta entrega não há detecção de deadlock (não existem ainda recursos que uma thread segure enquanto espera outro). O simulador só detecta travamento no fim: se sobrar thread não finalizada, `Sistema.executar()` levanta `RuntimeError`; e há um limite de segurança de 10 milhões de eventos contra laços infinitos.

**Onde no código**: `simulador/nucleo.py::Simulacao.__init__()`, `limite_seguranca`.

### 8. Por que o estado do PCB não é uma "máquina de estados" própria?

**Resposta curta**: PCB (processo) é apenas agregador. Threads é que têm estado. PCB herda o estado "dominante" das threads (EXECUTANDO > PRONTO > BLOQUEADO). Simplifica lógica: mudança de estado é sempre na thread; PCB sincroniza automaticamente. Evita inconsistência (ex: PCB EXECUTANDO mas threads BLOQUEADAS).

**Onde no código**: `simulador/processos.py::Processo.sincronizar_estado_pcb()`.

### 9. Como a troca de contexto é contabilizada?

**Resposta curta**: Quando última thread ≠ thread atual, e troca_contexto > 0, agenda evento TROCA_FIM com delay = custo. Evento TROCA_FIM dispara `_evento_troca_fim()`, que inicia execução da nova thread. Custo é adicionado a `tempo_troca_total` (métrica de overhead). Não paga troca se mesma thread continua ou se custo = 0.

**Onde no código**: `simulador/sistema.py::_despachar()`, linhas 185-210.

### 10. Por que passos de tipos IO e ARQ* levantam erro ao executar?

**Resposta curta**: CPU, MEM, IO, IO_ASYNC, AWAIT e `ARQ_*` têm tratadores. READ/WRITE usam o disco e bloqueiam; operações administrativas de arquivo são instantâneas. Novos tipos podem ser conectados por `registrar_tratador()`.

**Onde no código**: `simulador/sistema.py::_executar_passo()`, linhas 215-225. `registrar_tratador()` em linhas 107-112. Tratador padrão `_tratador_cpu()` em linhas 114-117.

## Exemplos de Execução Rápida

### Teste FCFS
```bash
python -m simulador --carga cargas/verificacao_fcfs.json --politica fcfs
```
Esperado: 180 testes passam, log mostra CHEGADA → ADMISSAO → DESPACHO → FINALIZACAO.

### Teste do sistema de arquivos
`ARQ_CRIAR` inicia a árvore em `/`; `ARQ_ABRIR` associa um rótulo ao PCB.
`ARQ_ESCREVER` e `ARQ_LER` bloqueiam no disco pelo número efetivo de bytes.
O modelo usa blocos lógicos de 4 bytes, leitura parcial até EOF e lista ordenada.

### Teste RR com quantum
```bash
python -m simulador --carga cargas/verificacao_fcfs.json --politica rr --quantum 2
```
Esperado: PREEMPCAO por quantum, QUANTUM_FIM eventos.

### Teste Prioridade
```bash
python -m simulador --carga cargas/cpu_bound.json --politica prioridade
```
Esperado: Threads de maior prioridade (menor número) executam primeiro, mesmo se chegaram depois.


### Teste com E/S (IO Bloqueante)
\`\`\`bash
python -m simulador --carga cargas/teste_io.json --politica fcfs --tempo-disco 10
\`\`\`
Esperado: IO_INICIO, BLOQUEIO, IO_FIM, DESBLOQUEIO eventos, métricas com utilização de disco > 0.

### Teste IO_ASYNC e AWAIT
\`\`\`bash
python -m simulador --carga cargas/teste_io_async.json --politica fcfs --tempo-disco 50
\`\`\`
Esperado: IO_ASYNC continua imediatamente, AWAIT bloqueia se não concluído (sem polling).

### Teste com Troca de Contexto
```bash
python -m simulador --carga cargas/verificacao_threads.json --politica fcfs --troca-contexto 1
```
Esperado: TROCA_INICIO e TROCA_FIM eventos, tempo_troca_total > 0.

**es.py**: Dispositivos de E/S (disco, terminal) com fila FCFS por dispositivo. Dispositivo (abstrata) encapsula fila e serviço sequencial; tempo_ocupado acumula para métricas. Subclasses DispositivoBloco e DispositivoCaractere. Tratadores: IO (bloqueia thread, retorna BLOQUEOU com avancar_pc=True), IO_ASYNC (submete sem bloquear, retorna CONCLUIDO), AWAIT (bloqueia se não completa com flag, sem polling, retorna BLOQUEOU com avancar_pc=False). Evento IO_FIM marca conclusão, desbloqueia thread (IO) ou marca flag (IO_ASYNC), processa próxima requisição.

**memoria.py**: Implementa gerenciador de memória com paginação FIFO global. TabelaPaginas mapeia página lógica -> quadro físico por processo (cada PCB tem sua instância). PoliticaFIFO mantém fila de páginas carregadas e substitui a mais antiga quando não há moldura livre. GerenciadorMemoria coordena: referenciar(tcb, endereco) traduz VA->PA, bloqueia thread na falta e agenda evento FIM_FALTA_PAGINA. _concluir_falta instala página via FIFO, emite logs (PAGINA_CARREGADA, PAGINA_SUBSTITUIDA, INTERRUPCAO), desbloqueia. Contabiliza referências e faltas (cada referência lógica uma vez, não sua repetição após retry). Tratador MEM registrado no __init__ de Sistema; retorna BLOQUEOU se falta, CONSUMIR_CPU 1 se acerto.

## Resumo por Módulo (1 parágrafo cada)

**nucleo.py**: Implementa o relógio lógico (inteiro que avança sob demanda) e a fila de eventos com heap. Evento contém tempo, tipo, ação lambda e metadados. FilaEventos permite agendamento O(log n) e cancelamento O(1). Simulacao integra tudo, processando eventos até a fila vazar. Log acumula linhas no formato [t=clock] TIPO objetos | descricao, com bloco CONFIG no início.

**processos.py**: Define Estado (enum com 5 valores) e TCB/PCB como blocos de controle. Toda transição de estado passa por mudar_estado(), que valida (levanta TransicaoInvalida se inválida), registra no log com causa obrigatória, e acumula tempos (ex: espera em fila de prontos). Processo agregador cria PCB e TCBs, gerencia ciclo de vida (admissão, sincronização, finalização).

**escalonamento.py**: PoliticaEscalonamento é abstrata com interface de fila. FCFS é FIFO simples. RR adiciona quantum. Prioridade usa heap com ordem (prioridade, ordem_chegada, tid). Escalonador encapsula a política e oferece métodos públicos (tornar_pronto, escolher_proximo, quantum, deve_preemptar). Separação mecanismo-política permite trocar política sem tocar no núcleo.

**sistema.py**: Máquina de estados da CPU que integra escalonador, processos e simulação. Mantém em_execucao, trocando, quantum_restante. Fluxo: _despachar → verifica troca → _iniciar_execucao → _executar_passo → _consumir (agenda FIM_FATIA) → _evento_fim_fatia (preempta se quantum zerou) → _finalizar. API pública: registrar_tratador, bloquear, desbloquear. Tratador CPU retorna CONSUMIR_CPU; outros tipos levantam NotImplementedError.

**carga.py**: carregar_carga lê JSON e chama _validar_carga. Validação é rigorosa: chaves obrigatórias, tipos inteiros, ranges válidos, IDs únicos, rótulos referenciados. Erro retorna ErroCarga com mensagem objetiva. Estrutura normalizada: processos com id, chegada, prioridade, threads com id e passos. Permite extensão futura com novos tipos de passo sem quebrar validador.

**configuracao.py**: Dataclass com 9 parâmetros (politica, quantum, troca_contexto, tamanho_pagina, molduras, tempo_falta_pagina, tempo_disco, tempo_terminal, semente). validar() checa tipos (não bool), ranges (>= 1 para positivos), e contexto (quantum obrigatório para RR). como_dict() exporta para bloco CONFIG do log. Imutável garante consistência ao longo da simulação.

**metricas.py**: Ao final da simulação, calcula retorno/espera/resposta por thread e processo (agregadas). Tempo total é relogio.agora. Tempo CPU útil soma duracao dos passos. Utilização é razão entre útil e total. Trocas e tempo_troca vêm de contadores em Sistema. Referências e faltas de página vêm do gerenciador de memória; a taxa é faltas por referências. como_dict() retorna JSON; como_texto() retorna relatório formatado em português.

**cli.py**: Orquestra argparse, Configuracao, carregar_carga, Sistema, e Metricas. Valida argumentos e carga, executa, e saída log+métricas para stdout (ou arquivo). Retorna 0 em sucesso, 2 em erro (sem gerar resultados parciais). Parâmetro --log redireciona log para arquivo, stdout mostra só métricas.

---

**Última dica**: Execute `tests/*.py` para entender como cada módulo é testado. Teste estressante: `cpu_bound.json` com 6 processos e várias threads, compare FCFS vs RR vs Prioridade.
