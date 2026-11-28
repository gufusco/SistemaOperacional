# Arquitetura do Simulador

## Visão Geral

O simulador funciona como um núcleo (CPU) virtual que simula eventos discretos (mudanças de estado) ao longo do tempo. Os eventos são enfileirados, processados em ordem de tempo, e o sistema avança de forma determinística.

## Módulos e Responsabilidades

### `nucleo.py` - Simulador de Eventos Discretos

Implementa o mecanismo de simulação com relógio lógico e fila de eventos:

- **`Evento`**: Representa um evento no tempo com tipo, ação a executar, descrição e metadados (prioridade, ordem).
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

### `sistema.py` - Núcleo da CPU

Integra escalonador, processos e simulação. É a máquina de estados da CPU:

- **`ResultadoPasso`**: Contém tipo (CONCLUIDO, CONSUMIR_CPU, BLOQUEOU), unidades consumidas e flag de avanço do PC.
- **`Sistema`**: Integra tudo.
  - Mantém referência à thread em execução (`em_execucao`), estado de troca (`trocando`), quantum restante (`quantum_restante`).
  - Agenda eventos de chegada de processos e eventos de fim de fatia.
  - Oferece API pública: `registrar_tratador()`, `bloquear()`, `desbloquear()`.
  - Fluxo de despacho: escolhe thread pronta → verifica troca de contexto → despacha.
  - Fluxo de execução: executa passo → consome CPU → agenda fim de fatia → preempta se quantum expirar ou chegue thread de maior prioridade.

### `configuracao.py` - Configuração Validada

- **`Configuracao`** (dataclass): Todos os parâmetros da CLI em um objeto imutável.
- **`validar()`**: Valida tipos e ranges (ex: quantum obrigatório para RR; inteiros não negativos).
- **`como_dict()`**: Exporta para log CONFIG.

### `carga.py` - Carregador e Validador

- **`Carga`**: Contém lista de processos normalizados.
- **`carregar_carga()`**: Lê JSON, valida e retorna `Carga`.
- **`_validar_carga()`**: Valida estrutura (chaves obrigatórias, tipos, valores válidos, IDs únicos, rótulos referenciados).

### `metricas.py` - Cálculo de Métricas

- **`Metricas`**: Lê estado final da simulação e calcula:
  - Retorno, espera, resposta por thread e processo.
  - Utilização de CPU, throughput, overhead de troca.
  - Referências de memória, faltas de página e taxa de faltas.
  - Métodos: `como_dict()` (JSON), `como_texto()` (relatório legível).

### `memoria.py` - Gerenciamento de Memória Paginada

Implementa gerenciador de memória com paginação FIFO global:

- **`TabelaPaginas`**: Tabela de páginas por processo (mapeamento página lógica -> quadro físico). Cada PCB tem sua própria instância em `espaco_enderecamento`.
- **`PoliticaFIFO`**: Política de substituição FIFO global.
  - Mantém fila de páginas carregadas (em ordem de carga).
  - Aloca moldura livre quando há; se todas ocupadas, substitui a mais antiga (FIFO).
  - Impede duplicatas: se página já está residente, retorna quadro existente.
- **`GerenciadorMemoria`**: Coordena referências, faltas e cargas.
  - `referenciar(tcb, endereco)`: Traduz VA -> PA via tabela de páginas. Se acerto, retorna True. Se falta, bloqueia thread e agenda evento FIM_FALTA_PAGINA.
  - `_concluir_falta(identidade)`: Handler do evento. Instala página via FIFO, emite logs (PAGINA_CARREGADA, PAGINA_SUBSTITUIDA), desbloqueia thread.
  - Conta referências lógicas uma vez, sem contar o retry. Cada thread que referencia uma página ausente conta uma falta, mesmo quando compartilha uma única carga pendente.
- **Integração em `Sistema`**:
  - Tratador MEM registrado no __init__.
  - Cada PCB recebe tabela de páginas via `gerenciador.registrar_pcb()`.
  - API: `bloquear()`, `desbloquear()` para controlar threads durante falta.

### `es.py` - Entrada/Saída (E/S)

Implementa dispositivos de E/S (disco e terminal) com fila FCFS e semântica de interrupção:

- **`Dispositivo`** (classe base): Gerencia fila FCFS de requisições e serviço sequencial.
  - Atributos: `nome` (disco/terminal), `tempo_base` (duração para tamanho 1), `fila` (requisições pendentes), `em_servico` (requisição atual), `tempo_ocupado` (acúmulo para métricas).
  - `submeter(requisicao)`: Enfileira e processa se ocioso.
  - `_processar_fila()`: Inicia serviço da primeira requisição se nenhuma em progresso.
  - `_evento_fim_servico()`: Handler de conclusão. Marca tempo ocupado, registra IO_FIM e INTERRUPCAO, inicia a próxima requisição da fila e depois desbloqueia thread (IO) ou marca a flag (IO_ASYNC).

- **`DispositivoBloco`**: Subclasse para disco (nome lógico: `disco`).
- **`DispositivoCaractere`**: Subclasse para terminal (nome lógico: `terminal`).

- **Integração em `Sistema`** (no `__init__`):
  - Cria instâncias de `DispositivoBloco` e `DispositivoCaractere`.
  - Oferece dicionário `dispositivos` (chave: nome, valor: instância).
  - Mantém `flags_async` (chave: (tcb, rotulo), valor: {completo: bool}) para rastrear conclusão de IO_ASYNC.
  - Mantém `aguardando_async` (chave: (tcb, rotulo), valor: tcb_esperando) para acordar threads bloqueadas em AWAIT.
  - Registra tratadores: `_tratador_io`, `_tratador_io_async`, `_tratador_await`.

- **Tratador IO** (`_tratador_io`):
  - Extrai dispositivo e tamanho (padrão 1).
  - Valida dispositivo.
  - Submete requisição ao dispositivo (tipo "IO").
  - Bloqueia thread via `sistema.bloquear()`.
  - Retorna BLOQUEOU com `avancar_pc=True` (PC avança uma única vez).

- **Tratador IO_ASYNC** (`_tratador_io_async`):
  - Extrai dispositivo e rotulo (obrigatório); usa tamanho 1.
  - Cria entrada em `flags_async` com `completo=False`.
  - Submete requisição (tipo "IO_ASYNC").
  - Retorna CONCLUIDO (não bloqueia).

- **Tratador AWAIT** (`_tratador_await`):
  - Extrai rotulo (obrigatório).
  - Se flag não existe, erro.
  - Se flag já completa, retorna CONCLUIDO (instantâneo).
  - Senão, bloqueia thread via `sistema.bloquear()`, registra em `aguardando_async` e retorna BLOQUEOU com `avancar_pc=False`.

- **Fluxo de Conclusão** (em `_evento_fim_servico`):
  - Acumula `duracao` em `tempo_ocupado` do dispositivo.
  - Registra `INTERRUPCAO` para notificar a conclusão.
  - Se IO_ASYNC: marca `completo=True` na flag. Se há thread aguardando, desbloqueia.
  - Inicia o próximo pedido da fila antes de liberar a thread concluída, preservando FCFS mesmo quando o desbloqueio executa passos imediatamente.
  - Se IO bloqueante: desbloqueia thread via `sistema.desbloquear()`.
  - Processa próxima requisição da fila.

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
   - Verifica troca de contexto (se thread diferente da anterior e custo > 0).
   - Se troca necessária, agenda TROCA_FIM; senão, inicia execução.

3. **TROCA_FIM** (`_evento_troca_fim`):
   - Marca fim da troca.
   - Verifica preempção (thread despachada pode ser preemptada por recém-chegada).
   - Inicia execução da thread.

4. **Execução** (`_iniciar_execucao`):
   - TCB muda para EXECUTANDO.
   - Registra chegada à CPU (se primeira vez).
   - Executa próximo passo.

5. **Processamento de Passo** (`_executar_passo`):
   - Obtém tratador do tipo de passo.
   - Se passo concluído (CONCLUIDO), avança PC e chama _executar_passo recursivamente.
   - Se consome CPU (CONSUMIR_CPU), calcula fatia (min(duracao, quantum)) e agenda FIM_FATIA.
   - Se bloqueio (BLOQUEOU), tratador já chamou `bloquear()`.

6. **FIM_FATIA** (`_evento_fim_fatia`):
   - Atualiza tempo de CPU e restante do passo.
   - Se passo terminou, avança PC.
   - Se quantum expirou e há prontos, preempta.
   - Senão, continua execução (recursivo em _executar_passo).

7. **Preempção** (`_preemptar`):
   - Contabiliza tempo executado na fatia se preempção por prioridade.
   - Cancela FIM_FATIA agendado.
   - TCB volta a PRONTO e re-entra na fila.
   - Dispara novo despacho.

8. **Bloqueio** (`bloquear`):
   - TCB muda a BLOQUEADO.
   - Se era a thread em execução, cancela FIM_FATIA e libera CPU.
   - Dispara despacho.

9. **Desbloqueio** (`desbloquear`):
   - TCB torna-se PRONTO e re-entra na fila.
   - Se CPU livre, despacha.
   - Se há execução, verifica preempção.

10. **Finalização** (`_finalizar`):
    - TCB muda a FINALIZADO.
    - Se todas as threads do processo finalizaram, PCB também finaliza.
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
- **IO_ASYNC**: submete ao dispositivo e continua, guardando a flag de conclusão por rótulo.
- **AWAIT**: passa se a flag está completa ou bloqueia sem polling até a interrupção.
- **ARQ_***: executa operações de arquivo; READ/WRITE submetem E/S ao disco e bloqueiam a thread.

### `arquivos.py` - Sistema de Arquivos

- **`SistemaArquivos`**: mantém a raiz, a árvore hierárquica, a tabela global de descritores abertos e a tabela de blocos.
- **`NoArquivo`**: FCB simplificado com nome, tipo, permissões, tamanho, instantes lógicos, pai/filhos e primeiro/último bloco.
- **`Bloco`**: representa um bloco de 4 bytes com ponteiro explícito para o próximo bloco da cadeia.
- **`DescritorArquivo`**: mantém o objeto aberto, modo, cursor e estado do descritor.
- O PCB mapeia rótulos locais ao processo para descritores. READ/WRITE atualizam tamanho/cursor, registram `ARQ_*`, submetem os bytes efetivos ao disco e bloqueiam; as outras operações são instantâneas.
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
        int prioridade
        int ordem
        bool cancelado
        __lt__(outro) bool
        id property
    }

    class FilaEventos {
        list _heap
        int _tamanho
        int _proxima_ordem
        agendar(tempo, tipo, acao, descricao, prioridade) Evento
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
        bool _config_registrada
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
        executar(limite) void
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
        como_dict() dict
    }

    class PoliticaFIFO {
        int molduras
        quadro_livre() int | None
        residente(identidade) int
        instalar(identidade) tuple
        estado() dict
    }

    class GerenciadorMemoria {
        Sistema sistema
        int tamanho_pagina
        int tempo_falta
        PoliticaFIFO fifo
        dict pendentes
        int referencias_totais
        int faltas_pagina
        registrar_pcb(pcb) void
        referenciar(tcb, endereco) bool
    }

    class Dispositivo {
        string nome
        int tempo_base
        list fila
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
        bool preemptiva_por_prioridade
        adicionar(tcb, ordem) void*
        retirar_proximo() TCB | None*
        espiar_proximo() TCB | None*
        vazia() bool*
        __len__() int*
        quantum() int | None
        deve_preemptar(em_execucao, candidato) bool
    }

    class PoliticaFCFS {
        list _fila
        adicionar(tcb, ordem) void
        retirar_proximo() TCB | None
        espiar_proximo() TCB | None
        vazia() bool
        __len__() int
    }

    class PoliticaRoundRobin {
        int _quantum
        list _fila
        adicionar(tcb, ordem) void
        retirar_proximo() TCB | None
        espiar_proximo() TCB | None
        vazia() bool
        __len__() int
        quantum() int
    }

    class PoliticaPrioridade {
        list _heap
        int _tamanho
        adicionar(tcb, ordem) void
        retirar_proximo() TCB | None
        espiar_proximo() TCB | None
        vazia() bool
        __len__() int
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
        nome_politica() string
    }

    class ResultadoPasso {
        string CONCLUIDO
        string CONSUMIR_CPU
        string BLOQUEOU
        string tipo
        int unidades
        bool avancar_pc
    }

    class Sistema {
        Configuracao configuracao
        Carga carga
        Simulacao simulacao
        Escalonador escalonador
        TCB em_execucao
        bool trocando
        TCB ultima_thread
        int inicio_fatia
        int quantum_restante
        Evento evento_fim_fatia
        int trocas_contexto
        int tempo_troca_total
        dict processos
        dict _tratadores
        dict dispositivos
        SistemaArquivos arquivos
        dict flags_async
        dict aguardando_async
        _criar_processos() void
        _evento_chegada(processo) void
        registrar_tratador(tipo, funcao) void
        _tratador_cpu(tcb, passo) ResultadoPasso
        _despachar() void
        _evento_troca_fim(tcb) void
        _iniciar_execucao(tcb) void
        _executar_passo(tcb) void
        _consumir(tcb, unidades) void
        _evento_fim_fatia(fatia) void
        _preemptar(causa) void
        bloquear(tcb, causa) void
        desbloquear(tcb, causa) void
        _finalizar(tcb) void
        executar() Metricas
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
        int sobrecarga_troca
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
    GerenciadorMemoria *-- PoliticaFIFO
    GerenciadorMemoria ..> TabelaPaginas
    GerenciadorMemoria ..> TCB
    Sistema *-- DispositivoBloco
    Sistema *-- DispositivoCaractere
    Dispositivo <|-- DispositivoBloco
    Dispositivo <|-- DispositivoCaractere
    Sistema *-- SistemaArquivos
    SistemaArquivos *-- NoArquivo
    NoArquivo *-- "0..*" NoArquivo : filhos
    NoArquivo o-- "0..*" Bloco : cadeia encadeada
    SistemaArquivos o-- "0..*" DescritorArquivo : tabela global
    PCB o-- "0..*" DescritorArquivo : descritores locais
    DescritorArquivo --> NoArquivo : arquivo aberto
    Sistema --> "|em_execucao|" TCB
    Sistema --> "|ultima_thread|" TCB
    Sistema --> "|evento_fim_fatia|" Evento
    Sistema *-- Processo
    Sistema --> "|_tratadores|" ResultadoPasso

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
5. **Separação mecanismo-política**: `Escalonador` (mecanismo) vs `Politica*` (políticas).
6. **Transições validadas**: Toda mudança de estado passa por `mudar_estado()`, que registra no log.
7. **Estado do PCB derivado**: PCB não tem estado próprio; deriva do estado das threads.
8. **Contabilização granular**: Tempos são acumulados no nível de thread, agregados no processo.
