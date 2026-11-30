# Arquitetura do Simulador

## Visão Geral

O simulador funciona como um núcleo (CPU) virtual que simula eventos discretos (mudanças de estado) ao longo do tempo. Os eventos são enfileirados, processados em ordem de tempo, e o sistema avança de forma determinística.

## Módulos e Responsabilidades

### `nucleo.py` - Simulador de Eventos Discretos

Implementa o mecanismo de simulação com relógio lógico e fila de eventos:

- **`Evento`**: Representa um evento no tempo com tipo, ação a executar, descrição e ordem de criação para desempate.
- **`FilaEventos`**: Fila de prioridade (heap) de eventos; suporta cancelamento de eventos agendados.
- **`Relogio`**: Relógio lógico que avança sob demanda; não permite retrocesso.
- **`Log`**: Acumula linhas de log em formato padronizado [t=clock] TIPO objetos | descrição.
- **`Simulacao`**: Integra relógio, fila e log; executa eventos sequencialmente até a fila vazar.

### `processos.py` - Controle de Processos e Threads

Define a estrutura de dados de processos e threads:

- **`Estado`** (enum): {NOVO, PRONTO, EXECUTANDO, BLOQUEADO, FINALIZADO}.
- **`TCB`** (Thread Control Block): Bloco de controle de uma thread com registradores, contador de programa, passos a executar, tempos de espera e chegada.
- **`PCB`** (Process Control Block): Bloco de controle de um processo com prioridade, lista de threads e tabela de arquivos abertos.
- **`Processo`**: Agregador que cria um PCB e suas TCBs; gerencia transições de estado do processo derivadas das threads.
- **`mudar_estado()`**: Método único em TCB e PCB que valida transição, registra no log e acumula tempos (ex: tempo em fila de prontos).

**Transições válidas** (em `TRANSICOES_VALIDAS`):
```
NOVO -> PRONTO
PRONTO -> EXECUTANDO
EXECUTANDO -> PRONTO (preempção)
EXECUTANDO -> BLOQUEADO
EXECUTANDO -> FINALIZADO
BLOQUEADO -> PRONTO
```

### `escalonamento.py` - Políticas de Escalonamento

Separa mecanismo (classe `Escalonador`) de políticas (subclasses de `PoliticaEscalonamento`):

- **`PoliticaEscalonamento`** (abstrata): Interface para adição/remoção de threads e consulta.
- **`PoliticaFCFS`**: FIFO; thread fica até terminar ou bloquear.
- **`PoliticaRoundRobin`**: FIFO com quantum; thread retorna à fila após expiração.
- **`PoliticaPrioridade`**: Heap por prioridade (menor número = maior prioridade); desempate por ordem de chegada (ordem) e id.
- **`Escalonador`**: Mecanismo que encapsula uma política; oferece `tornar_pronto()`, `escolher_proximo()`, `quantum()`, `deve_preemptar()`.

### `sistema.py` - Composição

- **`Sistema`**: Cria e liga os componentes (CPU, memória, dispositivos, arquivos, chamadas), cria os processos da carga, trata o evento de chegada e roda a simulação. Ao fim de um processo, fecha seus arquivos e libera seus quadros.
  - API pública: `registrar_tratador()`, `bloquear()`, `desbloquear()` (delegam à CPU) e `executar()`.
- **`ThreadNaoFinalizada`**: Erro quando alguma thread não termina.

### `cpu.py` - CPU

- **`ResultadoPasso`**: Contém tipo (CONCLUIDO, CONSUMIR_CPU, BLOQUEOU), unidades consumidas e indicação de avanço do PC.
- **`CPU`**: Máquina de estados do despacho.
  - Mantém a thread em execução (`em_execucao`), o estado de troca (`trocando`), os registradores e o quantum restante.
  - Interface: `registrar_tratador()`, `bloquear()`, `desbloquear()` e `reavaliar()` (despacha ou preempta quando uma thread fica pronta).
  - Fluxo de despacho: escolhe thread pronta → troca de contexto → execução.
  - Fluxo de execução: executa passo → consome CPU → agenda fim de fatia → preempta se o quantum expirar ou chegar thread de maior prioridade.

### `chamadas.py` - Tratadores de Passos

- **`GrupoChamadas`** (abstrata): Conjunto de tratadores de um subsistema, informado por `tratadores()`.
- **`ChamadasProcessamento`**: CPU e MEM.
- **`ChamadasES`**: IO, IO_ASYNC e AWAIT; mantém as operações assíncronas pendentes.
- **`ChamadasArquivos`**: ARQ_*; converte erros do sistema de arquivos em `ARQ_ERRO`.

### `configuracao.py` - Configuração Validada

- **`Configuracao`** (dataclass): Todos os parâmetros da CLI em um objeto.
- **`validar()`**: Valida tipos e ranges (ex: quantum obrigatório para RR; inteiros não negativos).
- **`como_dict()`**: Exporta para log CONFIG.

### `carga.py` - Carregador e Validador

- **`Carga`**: Contém lista de processos normalizados.
- **`carregar_carga()`**: Lê JSON, valida e retorna `Carga`.
- **`_validar_carga()`**: Valida estrutura (chaves obrigatórias, tipos, valores válidos, IDs únicos, rótulos referenciados). Os campos de cada tipo de passo são declarados na tabela `_CAMPOS`.

### `metricas.py` - Cálculo de Métricas

- **`Metricas`**: Lê estado final da simulação e calcula:
  - Retorno, espera, resposta por thread e processo.
  - Utilização de CPU, throughput, overhead de troca.
  - Referências de memória, faltas de página e taxa de faltas.
  - Métodos: `como_dict()` (JSON), `como_texto()` (relatório legível).

### `memoria.py` - Gerenciamento de Memória Paginada

Implementa gerenciador de memória paginada com política de substituição plugável:

- **`TabelaPaginas`**: Tabela de páginas por processo (mapeamento página lógica -> quadro físico). Cada PCB tem sua própria instância em `espaco_enderecamento`.
- **`PoliticaSubstituicao`** (abstrata): escolhe a vítima entre os quadros não fixados.
- **`PoliticaFIFO`**: escolhe o quadro carregado há mais tempo.
- **`GerenciadorMemoria`**: Coordena referências, faltas e cargas.
  - `referenciar(tcb, endereco)`: Traduz VA -> PA via tabela de páginas. Se acerto, retorna o endereço físico. Se falta, bloqueia a thread, agenda FIM_FALTA_PAGINA e retorna None.
  - `_concluir_falta(identidade)`: Handler do evento. Usa um quadro livre ou a vítima da política, instala a página, fixa-a até o primeiro uso e desbloqueia as threads. Se todos os quadros estão fixados, adia a carga.
  - `liberar_processo(pid)`: Devolve os quadros de um processo finalizado.
  - Conta referências lógicas uma vez, sem contar o retry. Cada thread que referencia uma página ausente conta uma falta, mesmo quando compartilha uma única carga pendente.
- **Integração em `Sistema`**:
  - Tratador MEM registrado no __init__.
  - Cada PCB recebe tabela de páginas via `gerenciador.registrar_pcb()`.
  - API: `bloquear()`, `desbloquear()` para controlar threads durante falta.

### `es.py` - Entrada/Saída (E/S)

Implementa dispositivos de E/S (disco e terminal) com política de atendimento plugável e semântica de interrupção:

- **`PoliticaAtendimento`** (abstrata) e **`AtendimentoFCFS`**: fila de requisições e ordem de atendimento.

- **`Dispositivo`** (classe base): Gerencia o serviço sequencial; a ordem vem da política.
  - Atributos: `nome` (disco/terminal), `tempo_base` (duração para tamanho 1), `fila` (requisições pendentes), `em_servico` (requisição atual), `tempo_ocupado` (acúmulo para métricas).
  - `submeter(requisicao)`: Enfileira e processa se ocioso.
  - `_processar_fila()`: Inicia o serviço da próxima requisição se nenhuma em progresso.
  - `_evento_fim_servico()`: Handler de conclusão. Marca tempo ocupado, registra IO_FIM e INTERRUPCAO, inicia a próxima requisição da fila e depois desbloqueia thread (IO) ou desconta a operação pendente (IO_ASYNC).

- **`DispositivoBloco`**: Subclasse para disco (nome lógico: `disco`).
- **`DispositivoCaractere`**: Subclasse para terminal (nome lógico: `terminal`).

- **Integração em `Sistema`** (no `__init__`):
  - Cria instâncias de `DispositivoBloco` e `DispositivoCaractere`.
  - Oferece dicionário `dispositivos` (chave: nome, valor: instância).

- Os tratadores ficam em `chamadas.py` (`ChamadasES`), que mantém `_pendentes` ((tcb, rotulo) -> operações não concluídas) e `_aguardando` (rótulos com thread bloqueada em AWAIT).

- **Tratador IO** (`_io`):
  - Extrai dispositivo e tamanho (padrão 1).
  - Submete a requisição ao dispositivo, com `ao_concluir` desbloqueando a thread.
  - Bloqueia thread via `sistema.bloquear()`.
  - Retorna BLOQUEOU com `avancar_pc=True` (PC avança uma única vez).

- **Tratador IO_ASYNC** (`_io_async`):
  - Extrai dispositivo e rotulo (obrigatório); usa tamanho 1.
  - Incrementa o contador em `_pendentes`.
  - Submete a requisição, com `ao_concluir` descontando a operação pendente.
  - Retorna CONCLUIDO (não bloqueia).

- **Tratador AWAIT** (`_await`):
  - Extrai rotulo (obrigatório).
  - Se o rótulo não existe, erro (a carga já o rejeita).
  - Se não há operação pendente, retorna CONCLUIDO (instantâneo).
  - Senão, bloqueia thread via `sistema.bloquear()`, registra em `_aguardando` e retorna BLOQUEOU com `avancar_pc=False`.

- **Fluxo de Conclusão** (em `_evento_fim_servico`):
  - Acumula `duracao` em `tempo_ocupado` do dispositivo.
  - Registra `INTERRUPCAO` para notificar a conclusão.
  - Inicia o próximo pedido da fila antes de liberar a thread concluída, preservando a ordem mesmo quando o desbloqueio executa passos imediatamente.
  - Chama `ao_concluir` da requisição: IO bloqueante desbloqueia a thread; IO_ASYNC decrementa o contador e, ao chegar a zero, desbloqueia a thread que aguarda. O dispositivo não conhece os tipos de operação.

- **Log**: IO_INICIO ao iniciar (inclui dispositivo, thread, duração, rotulo se houver), IO_FIM e INTERRUPCAO ao concluir. Eventos BLOQUEIO/DESBLOQUEIO via `sistema.bloquear/desbloquear`.

- **Métricas** (em `metricas.py`):
  - Calcula `utilizacao_dispositivos[nome] = tempo_ocupado / tempo_total` (0 se tempo_total=0).
  - Integrada em `Metricas.como_dict()`.

### `cli.py` - Interface de Linha de Comando

- **`main()`**: Parse de argumentos, validação, execução de Sistema, saída de log e métricas.
- Retorna 0 em sucesso, 2 em erro (sem gerar saída parcial).

## Fluxo de um Evento

1. **Chegada** (`_evento_chegada`):
   - Processo é admitido (PCB e TCBs saem de NOVO para PRONTO).
   - Todas as threads entram na fila de prontos.
   - Se CPU livre, dispara despacho; se há execução, verifica preempção.

2. **Despacho** (`_despachar`):
   - Escolhe próxima thread pronta.
   - Conta a troca de contexto se a thread é diferente da anterior.
   - Se a troca tem custo, agenda TROCA_FIM; senão, inicia execução.

3. **TROCA_FIM** (`_evento_troca_fim`):
   - Marca fim da troca.
   - Verifica preempção (thread despachada pode ser preemptada por recém-chegada).
   - Inicia execução da thread.

4. **Execução** (`_iniciar_execucao`):
   - TCB muda para EXECUTANDO.
   - Registra chegada à CPU (se primeira vez).
   - Executa próximo passo.

5. **Processamento de Passo** (`_executar_passos`, `_avancar_passo`):
   - Obtém tratador do tipo de passo.
   - Se passo concluído (CONCLUIDO), avança PC e segue no laço para o próximo passo.
   - Despachos pedidos durante os passos ficam pendentes e são atendidos em laço, sem recursão.
   - Se consome CPU (CONSUMIR_CPU), calcula fatia (min(duracao, quantum)) e agenda FIM_FATIA.
   - Se bloqueio (BLOQUEOU), tratador já chamou `bloquear()`.

6. **FIM_FATIA** (`_fim_da_fatia`):
   - Atualiza tempo de CPU e restante do passo.
   - Se passo terminou, avança PC.
   - Se quantum expirou e há prontos, preempta.
   - Senão, continua execução em `_executar_passos`.

7. **Preempção** (`_preemptar`):
   - Contabiliza tempo executado na fatia se preempção por prioridade; se não resta passo, finaliza a thread.
   - Salva o contexto no TCB e no PCB.
   - Cancela FIM_FATIA agendado.
   - TCB volta a PRONTO e re-entra na fila.
   - Dispara novo despacho.

8. **Bloqueio** (`bloquear`):
   - TCB muda a BLOQUEADO, a chamada é empilhada na pilha lógica e o contexto é salvo.
   - Se era a thread em execução, cancela FIM_FATIA e libera CPU.
   - Dispara despacho.

9. **Desbloqueio** (`desbloquear`):
   - A chamada sai da pilha; TCB torna-se PRONTO e re-entra na fila.
   - Se CPU livre, despacha.
   - Se há execução, verifica preempção.

10. **Finalização** (`_finalizar`):
    - TCB muda a FINALIZADO.
    - Se todas as threads do processo finalizaram, fecha os arquivos, libera os quadros e finaliza o PCB.
    - Libera CPU e dispara novo despacho.

## Transições de Estado Válidas

Consultando `processos.py::TRANSICOES_VALIDAS`:

| De | Para | Motivo |
|----|------|--------|
| NOVO | PRONTO | Admissão |
| PRONTO | EXECUTANDO | Despacho |
| EXECUTANDO | PRONTO | Preempção (fim de quantum ou chegada de maior prioridade) |
| EXECUTANDO | BLOQUEADO | Bloqueio em operação de E/S ou memória |
| EXECUTANDO | FINALIZADO | Passo final concluído |
| BLOQUEADO | PRONTO | Desbloqueio (conclusão de E/S, interrupção) |

Qualquer outra transição levanta `TransicaoInvalida`.

## Extensibilidade: Tratadores de Passos

O mecanismo de passos é extensível via `registrar_tratador(tipo, funcao)`:

```python
def tratador_custom(tcb, passo):
    """Retorna ResultadoPasso indicando o que fazer."""
    duracao = passo.get("duracao", 0)
    return ResultadoPasso(ResultadoPasso.CONSUMIR_CPU, unidades=duracao)

sistema.registrar_tratador("CPU", tratador_custom)
```

Tratadores já registrados:
- **CPU** (padrão): consome `duracao` unidades da CPU.
- **MEM**: consulta o gerenciador; acerto consome uma unidade de CPU e falta bloqueia até o evento de conclusão.
- **IO**: submete ao dispositivo FCFS e bloqueia a thread até a interrupção.
- **IO_ASYNC**: submete ao dispositivo e continua, contando as operações pendentes por rótulo.
- **AWAIT**: passa se não há operação pendente ou bloqueia sem polling até a interrupção.
- **ARQ_***: executa operações de arquivo; READ/WRITE submetem E/S ao disco e bloqueiam a thread.

### `arquivos.py` - Sistema de Arquivos

- **`SistemaArquivos`**: mantém a raiz, a árvore hierárquica, a tabela global de descritores abertos e a tabela de blocos.
- **`NoArquivo`**: FCB simplificado com nome, tipo, permissões, tamanho, instantes lógicos, pai/filhos e primeiro/último bloco.
- **`Bloco`**: representa um bloco de 4 bytes com ponteiro explícito para o próximo bloco da cadeia.
- **`DescritorArquivo`**: mantém o objeto aberto, modo, cursor e estado do descritor.
- O PCB mapeia rótulos locais ao processo para descritores. READ/WRITE atualizam tamanho/cursor, registram `ARQ_*`, submetem os bytes efetivos ao disco e bloqueiam; as outras operações são instantâneas. Uma operação inválida gera ARQ_ERRO, põe -1 em R0 e a thread prossegue.
- O modelo não armazena conteúdo real nem limita a capacidade total do disco; libera e reutiliza blocos quando arquivos são truncados ou removidos.

## Diagrama de Classes (Mermaid)

```mermaid
classDiagram
    direction TB

    class Evento {
        int tempo
        string tipo
        callable acao
        string descricao
        int ordem
        bool cancelado
        __lt__(outro) bool
    }

    class FilaEventos {
        list _heap
        int _proxima_ordem
        agendar(tempo, tipo, acao, descricao) Evento
        proximo() Evento | None
        vazia() bool
        cancelar(evento) void
    }

    class Relogio {
        int agora
        avancar_para(t) void
    }

    class Log {
        list _linhas_config
        list _linhas_eventos
        registrar_config(config_dict) void
        registrar(clock, tipo, objetos, descricao) void
        linhas() list
    }

    class Simulacao {
        Relogio relogio
        FilaEventos fila_eventos
        Log log
        int _eventos_processados
        agendar_em(delta, tipo, acao, descricao) Evento
        agendar_em_instante(tempo, tipo, acao, descricao) Evento
        executar() void
    }

    class Estado {
        <<enumeration>>
        NOVO
        PRONTO
        EXECUTANDO
        BLOQUEADO
        FINALIZADO
    }

    class TCB {
        int id
        PCB pcb
        Estado estado
        int contador_programa
        dict registradores
        list pilha
        list passos
        int restante_passo_atual
        int instante_chegada
        int instante_primeira_cpu
        int tempo_espera_total
        int instante_entrou_pronto
        int tempo_cpu_util
        int instante_fim
        Processo processo
        nome property
        mudar_estado(novo_estado, causa, clock, log) void
    }

    class PCB {
        int pid
        Estado estado
        int prioridade
        int instante_criacao
        int contador_programa
        dict registradores
        object espaco_enderecamento
        list threads
        dict tabela_arquivos_abertos
        mudar_estado(novo_estado, causa, clock, log) void
    }

    class TabelaPaginas {
        dict _paginas
        quadro(pagina) int
        definir(pagina, quadro) void
    }

    class PoliticaSubstituicao {
        <<abstract>>
        string nome
        registrar_carga(quadro) void*
        remover(quadro) void*
        escolher_vitima(fixados) int | None*
    }

    class PoliticaFIFO {
        deque _fila
    }

    class GerenciadorMemoria {
        Sistema sistema
        int tamanho_pagina
        int molduras
        int tempo_falta
        PoliticaSubstituicao politica
        dict quadros
        dict pendentes
        dict fixadas
        int referencias_totais
        int faltas_pagina
        registrar_pcb(pcb) void
        referenciar(tcb, endereco) int | None
        liberar_processo(pid) void
    }

    class PoliticaAtendimento {
        <<abstract>>
        adicionar(requisicao) void*
        retirar_proxima() dict*
        vazia() bool*
    }

    class AtendimentoFCFS {
        deque _fila
    }

    class Dispositivo {
        string nome
        int tempo_base
        PoliticaAtendimento fila
        object em_servico
        int tempo_ocupado
        submeter(requisicao) void
        _processar_fila() void
        _evento_fim_servico(sistema, requisicao, duracao) void
    }

    class DispositivoBloco
    class DispositivoCaractere

    class SistemaArquivos {
        int TAMANHO_BLOCO
        NoArquivo raiz
        dict tabela_global_abertos
        dict tabela_blocos
        criar(caminho, tipo, permissoes, instante) NoArquivo
        abrir(caminho, modo, instante) DescritorArquivo
        ler(descritor, quantidade, instante) int
        escrever(descritor, quantidade, instante) int
        fechar(descritor) void
        remover(caminho) void
        listar(caminho) list
    }

    class NoArquivo {
        string nome
        string tipo
        string permissoes
        int tamanho
        int criacao
        int modificacao
        int primeiro_bloco
        int ultimo_bloco
        dict filhos
    }

    class Bloco {
        int numero
        int proximo
    }

    class DescritorArquivo {
        NoArquivo no
        string modo
        int cursor
        bool aberto
    }

    class Processo {
        PCB pcb
        int chegada
        int instante_fim
        __init__(pid, chegada, prioridade, threads_config, clock, log)
        admitir(clock, log) void
        sincronizar_estado_pcb(clock, log) void
        todas_threads_finalizadas() bool
        encerrar(clock, log) void
    }

    class PoliticaEscalonamento {
        <<abstract>>
        string nome
        adicionar(tcb, ordem) void*
        retirar_proximo() TCB | None*
        espiar_proximo() TCB | None*
        vazia() bool*
        quantum() int | None
        deve_preemptar(em_execucao, candidato) bool
    }

    class PoliticaFCFS {
        list _fila
        adicionar(tcb, ordem) void
        retirar_proximo() TCB | None
        espiar_proximo() TCB | None
        vazia() bool
    }

    class PoliticaRoundRobin {
        int _quantum
        list _fila
        adicionar(tcb, ordem) void
        retirar_proximo() TCB | None
        espiar_proximo() TCB | None
        vazia() bool
        quantum() int
    }

    class PoliticaPrioridade {
        list _heap
        adicionar(tcb, ordem) void
        retirar_proximo() TCB | None
        espiar_proximo() TCB | None
        vazia() bool
        deve_preemptar(em_execucao, candidato) bool
    }

    class Escalonador {
        PoliticaEscalonamento _politica
        int _ordem
        tornar_pronto(tcb, clock, log, causa, ja_pronto) void
        escolher_proximo() TCB | None
        espiar_proximo() TCB | None
        ha_prontos() bool
        quantum() int | None
        deve_preemptar(em_execucao, candidato) bool
    }

    class ResultadoPasso {
        string CONCLUIDO
        string CONSUMIR_CPU
        string BLOQUEOU
        string tipo
        int unidades
        bool avancar_pc
    }

    class CPU {
        Simulacao simulacao
        Escalonador escalonador
        int custo_troca
        TCB em_execucao
        bool trocando
        TCB ultima_thread
        dict registradores
        int trocas_contexto
        int tempo_troca_total
        registrar_tratador(tipo, funcao) void
        reavaliar() void
        bloquear(tcb, causa) void
        desbloquear(tcb, causa) void
        _despachar() void
        _executar_passos(tcb) void
        _preemptar(causa) void
        _finalizar(tcb) void
    }

    class GrupoChamadas {
        <<abstract>>
        Sistema sistema
        tratadores() dict*
    }

    class ChamadasProcessamento
    class ChamadasES {
        dict _pendentes
        set _aguardando
    }
    class ChamadasArquivos {
        fechar_abertos(processo) void
    }

    class Sistema {
        Configuracao configuracao
        Carga carga
        Simulacao simulacao
        Escalonador escalonador
        CPU cpu
        GerenciadorMemoria memoria
        dict dispositivos
        SistemaArquivos arquivos
        dict processos
        registrar_tratador(tipo, funcao) void
        bloquear(tcb, causa) void
        desbloquear(tcb, causa) void
        executar() Metricas
        _criar_processo(config) void
        _evento_chegada(processo) void
        _liberar_recursos(processo) void
    }

    class Configuracao {
        string politica
        int quantum
        int troca_contexto
        int tamanho_pagina
        int molduras
        int tempo_falta_pagina
        int tempo_disco
        int tempo_terminal
        int semente
        validar() void
        como_dict() dict
    }

    class Carga {
        list processos
    }

    class Metricas {
        Sistema sistema
        int tempo_total
        int tempo_cpu_util
        float utilizacao_cpu
        int trocas_contexto
        int tempo_troca_total
        float utilizacao_sobrecarga
        float throughput
        int faltas_pagina
        int referencias_totais
        float taxa_faltas
        dict metricas_threads
        dict metricas_processos
        dict utilizacao_dispositivos
        como_dict() dict
        como_texto() string
    }

    Simulacao *-- Relogio
    Simulacao *-- FilaEventos
    Simulacao *-- Log
    Evento --> "|acao|" Simulacao

    TCB --> PCB
    TCB --> Processo
    PCB *-- TCB
    PCB *-- TabelaPaginas

    Processo *-- PCB
    Processo *-- TCB

    Sistema *-- Simulacao
    Sistema *-- Escalonador
    Sistema *-- Configuracao
    Sistema *-- Carga
    Sistema *-- GerenciadorMemoria
    GerenciadorMemoria *-- PoliticaSubstituicao
    PoliticaSubstituicao <|-- PoliticaFIFO
    GerenciadorMemoria ..> TabelaPaginas
    GerenciadorMemoria ..> TCB
    Sistema *-- DispositivoBloco
    Sistema *-- DispositivoCaractere
    Dispositivo *-- PoliticaAtendimento
    PoliticaAtendimento <|-- AtendimentoFCFS
    Dispositivo <|-- DispositivoBloco
    Dispositivo <|-- DispositivoCaractere
    Sistema *-- SistemaArquivos
    SistemaArquivos *-- NoArquivo
    NoArquivo *-- "0..*" NoArquivo : filhos
    NoArquivo o-- "0..*" Bloco : cadeia encadeada
    SistemaArquivos o-- "0..*" DescritorArquivo : tabela global
    PCB o-- "0..*" DescritorArquivo : descritores locais
    DescritorArquivo --> NoArquivo : arquivo aberto
    Sistema *-- CPU
    Sistema *-- GrupoChamadas
    GrupoChamadas <|-- ChamadasProcessamento
    GrupoChamadas <|-- ChamadasES
    GrupoChamadas <|-- ChamadasArquivos
    GrupoChamadas ..> ResultadoPasso
    CPU --> Escalonador
    CPU --> "|em_execucao|" TCB
    CPU --> "|ultima_thread|" TCB
    CPU --> "|fim da fatia|" Evento
    Sistema *-- Processo
    CPU ..> ResultadoPasso

    Escalonador *-- PoliticaEscalonamento
    PoliticaEscalonamento <|-- PoliticaFCFS
    PoliticaEscalonamento <|-- PoliticaRoundRobin
    PoliticaEscalonamento <|-- PoliticaPrioridade

    Metricas --> Sistema
```

## Sistema de Arquivos no Diagrama

O diagrama inclui as classes implementadas: `SistemaArquivos` mantém o FCB simplificado (`NoArquivo`), a tabela global de descritores e os blocos encadeados; o PCB associa rótulos locais aos mesmos descritores, permitindo compartilhamento entre threads do processo.

## Decisões Arquiteturais

1. **Relógio lógico**: Determina ordem única de eventos (evita simulação em tempo real).
2. **Fila de eventos com heap**: Eficiência O(log n) para agendamento.
3. **Cancelamento de eventos**: Permite preempção sem reorganizar heap.
4. **Tratadores registráveis**: Permite adicionar suporte a novos tipos de passo sem modificar core.
5. **Separação mecanismo-política**: `Escalonador`, `GerenciadorMemoria` e `Dispositivo` (mecanismos) vs políticas abstratas substituíveis.
6. **Transições validadas**: Toda mudança de estado passa por `mudar_estado()`, que registra no log.
7. **Estado do PCB derivado**: PCB não tem estado próprio; deriva do estado das threads.
8. **Contabilização granular**: Tempos são acumulados no nível de thread, agregados no processo.
