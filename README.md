# Simulador Didático de Sistema Operacional

Simulador de um sistema operacional didático escrito em Python 3.13, focado em conceitos fundamentais: processos, threads, escalonamento de CPU, gestão de memória e sistema de arquivos.

## Requisitos

- Python 3.13+
- Biblioteca padrão apenas (sem dependências externas)

## Instalação

Clone ou extraia o código-fonte. Não há instalação necessária.

```bash
cd SO
```

## Execução

Execute o simulador passando um arquivo de carga (JSON):

```bash
python -m simulador --carga cargas/verificacao_fcfs.json --politica fcfs
```

### Parâmetros da CLI

| Parâmetro | Tipo | Default | Descrição |
|-----------|------|---------|-----------|
| `--carga` | arquivo | obrigatório | Arquivo JSON com configuração dos processos |
| `--politica` | {fcfs,rr,prioridade} | fcfs | Política de escalonamento |
| `--quantum` | inteiro | nenhum | Quantum para escalonamento RR (obrigatório se politica=rr) |
| `--troca-contexto` | inteiro | 0 | Tempo de troca de contexto (u.t.) |
| `--tamanho-pagina` | inteiro | 4096 | Tamanho da página de memória (bytes) |
| `--molduras` | inteiro | 8 | Número de molduras físicas |
| `--tempo-falta-pagina` | inteiro | 5 | Tempo de falta de página (u.t.) |
| `--tempo-disco` | inteiro | 10 | Tempo de operação em disco (u.t.) |
| `--tempo-terminal` | inteiro | 3 | Tempo de operação em terminal (u.t.) |
| `--semente` | inteiro | 0 | Semente para gerador aleatório (hoje não utilizada) |
| `--log` | arquivo | stdout | Arquivo para salvar o log de eventos |
| `--metricas-json` | arquivo | nenhum | Arquivo para salvar métricas em JSON |

### Exemplos de Execução

```bash
# FCFS simples
python -m simulador --carga cargas/verificacao_fcfs.json --politica fcfs

# Round-Robin com quantum 2
python -m simulador --carga cargas/verificacao_fcfs.json --politica rr --quantum 2

# Prioridade com troca de contexto
python -m simulador --carga cargas/cpu_bound.json --politica prioridade --troca-contexto 1

# Salvando log e métricas
python -m simulador --carga cargas/verificacao_fcfs.json --politica fcfs \
  --log saida/log.txt --metricas-json saida/metricas.json
```

## Compilação / Preparação

Nenhuma compilação necessária. Python 3.13+ interpreta o código diretamente.

## Testes

Execute os testes com:

```bash
python -m unittest discover -s tests -t . -v
```

Resultado esperado:
```
Ran 205 tests in ~0.8s
OK
```

## Experimentos

```bash
python -m experimentos.executar
```

Executa os três experimentos descritos em `experimentos/configuracoes.json` (políticas, quantum e molduras), imprime as tabelas e grava CSV e Markdown em `saida/experimentos/` (não versionada; `--saida` muda a pasta). Cada cenário só pode alterar os parâmetros listados em `varia`; os demais ficam constantes. O comando de cada execução sai junto com a tabela.

## Cargas Disponíveis

As cargas de teste estão em `cargas/`:

| Arquivo | Descrição | Processos | Threads | Resultado esperado |
|---------|-----------|-----------|---------|-------------------|
| `verificacao_fcfs.json` | Teste FCFS simples | 2 | 1 cada | Retorno P1=5, P2=7; Espera P1=0, P2=4 |
| `verificacao_threads.json` | Teste com múltiplas threads | 2 | 1 + 2 threads | Validação de escalonamento de threads |
| `cpu_bound.json` | Limitada por CPU | 6 | 1 a 2 cada | CPU de 68% a 96%, sem E/S |
| `io_bound.json` | Limitada por E/S: surtos curtos, disco, terminal, E/S assíncrona e arquivos | 6 | 1 a 2 cada | CPU de 31% a 35%, disco de 88% a 97% |
| `mista.json` | CPU, E/S, memória (16 páginas distintas) e arquivos | 6 | 1 a 2 cada | CPU de 63% a 78%, disco de 40% a 49%; `--molduras 4` garante substituição de páginas nas três políticas |

As faixas de utilização valem para `--troca-contexto 1`, demais parâmetros no padrão, com FCFS, RR (quantum 2 e 8) e prioridade.

## Formato da Carga JSON

```json
{
  "processos": [
    {
      "id": 1,
      "chegada": 0,
      "prioridade": 2,
      "threads": [
        {
          "id": 1,
          "passos": [
            {"tipo": "CPU", "duracao": 5},
            {"tipo": "MEM", "endereco": 4096},
            {"tipo": "IO", "dispositivo": "disco", "tamanho": 1},
            {"tipo": "IO_ASYNC", "dispositivo": "terminal", "rotulo": "a"},
            {"tipo": "AWAIT", "rotulo": "a"},
            {"tipo": "ARQ_CRIAR", "caminho": "/a.txt", "arquivo_tipo": "arquivo"},
            {"tipo": "ARQ_ABRIR", "caminho": "/a.txt", "modo": "w", "rotulo": "f"},
            {"tipo": "ARQ_ESCREVER", "rotulo": "f", "bytes": 100},
            {"tipo": "ARQ_LER", "rotulo": "f", "bytes": 50},
            {"tipo": "ARQ_FECHAR", "rotulo": "f"},
            {"tipo": "ARQ_REMOVER", "caminho": "/a.txt"},
            {"tipo": "ARQ_LISTAR", "caminho": "/"}
          ]
        }
      ]
    }
  ]
}
```

### Tipos de Passos

| Tipo | Parâmetros | Suporte | Descrição |
|------|-----------|---------|-----------|
| `CPU` | `duracao` (int) | ✓ Sim | Consome N u.t. de CPU |
| `MEM` | `endereco` (int) | Suportado | Referência lógica; usa paginação FIFO global e pode bloquear por falta de página |
| `IO` | `dispositivo` (disco/terminal), `tamanho` (int) | ✓ Sim | E/S bloqueante; duração = tempo_base × tamanho (padrão 1) |
| `IO_ASYNC` | `dispositivo`, `rotulo` (str) | ✓ Sim | E/S não bloqueante; submete uma unidade e continua |
| `AWAIT` | `rotulo` (str) | ✓ Sim | Aguarda todas as operações IO_ASYNC pendentes com o rótulo, criadas na própria thread; bloqueia sem polling |
| `ARQ_CRIAR` | `caminho`, `arquivo_tipo`, `permissoes` opcional | ✓ Sim | Cria arquivo/diretório (permissões padrão `rw`) |
| `ARQ_ABRIR` | `caminho`, `modo` (r/w), `rotulo` (str) | ✓ Sim | Abre; `w` exige existente, trunca e começa no byte 0 |
| `ARQ_ESCREVER` | `rotulo`, `bytes` (int) | ✓ Sim | Escreve e bloqueia no disco |
| `ARQ_LER` | `rotulo`, `bytes` (int) | ✓ Sim | Lê até EOF e bloqueia pelo tamanho efetivo |
| `ARQ_FECHAR` | `rotulo` (str) | ✓ Sim | Fecha o descritor |
| `ARQ_REMOVER` | `caminho` (str) | ✓ Sim | Remove arquivo ou diretório vazio |
| `ARQ_LISTAR` | `caminho` (str) | ✓ Sim | Lista nomes ordenados de diretório |

**Nota:** `READ`/`WRITE` usam o disco e bloqueiam; a duração é `tempo_base × bytes efetivamente lidos/escritos` (sem E/S para zero bytes). A árvore começa com `/`, usa blocos lógicos de 4 bytes e alocação encadeada. Descritores ficam no PCB e a tabela global permite aberturas por processos diferentes. Caminhos são absolutos; uma operação inválida (caminho inexistente, descritor fechado, permissão negada) não encerra a simulação: gera `ARQ_ERRO` no log, coloca `-1` em `R0` e a thread prossegue.

## Formato do Log

Cada linha segue o padrão:

```
[t=<clock>] <TIPO> <objetos> | <descricao>
```

Exemplo:
```
CONFIG politica=fcfs
[t=0] CHEGADA processo=1 | processo 1 chegou
[t=0] ESTADO processo=1 | NOVO->PRONTO: admissao do processo
[t=0] DESPACHO thread=P1.T1 | P1.T1 despachada
```

O log começa com bloco CONFIG com todos os parâmetros usados. Tipos de eventos incluem: CHEGADA, ADMISSAO, DESPACHO, TROCA_INICIO, TROCA_FIM, PREEMPCAO, QUANTUM_FIM, BLOQUEIO, DESBLOQUEIO, FALTA_PAGINA, PAGINA_CARREGADA, PAGINA_SUBSTITUIDA, ACERTO_PAGINA, CARGA_ADIADA, QUADRO_LIBERADO, ARQ_*, ARQ_ERRO, IO_INICIO, IO_FIM, INTERRUPCAO, ESTADO e FINALIZACAO.

## Métricas e Definições

Calculadas e exibidas ao final da simulação:

| Métrica | Definição |
|---------|-----------|
| **Tempo total** | Instante final do relógio (último evento) |
| **Tempo CPU útil** | Soma de todas as durações executadas (passos CPU) |
| **Utilização CPU** | Tempo CPU útil / Tempo total |
| **Trocas de contexto** | Número de mudanças de thread na CPU, inclusive com custo zero |
| **Tempo de troca total** | Soma de todos os custo de troca de contexto |
| **Utilização sobrecarga** | Tempo de troca / Tempo total |
| **Throughput** | Processos concluídos / Tempo total |
| **Retorno** | Instante de conclusão - instante de chegada (por processo e thread) |
| **Espera** | Soma do tempo em fila de prontos (por processo e thread) |
| **Resposta** | Instante da 1ª execução em CPU - instante de chegada |
| **Referências de memória** | Quantidade de passos `MEM`, contando uma vez mesmo quando há retry |
| **Faltas de página** | Referências que encontraram a página ausente |
| **Taxa de faltas** | Faltas de página / referências de memória |
| **Utilização por dispositivo** | Tempo de serviço ocupado / Tempo total, por disco e terminal |

**Nota sobre espera de processo**: calculada como a soma das esperas de todas as suas threads.

## Decisões de Design

1. **Prioridade preemptiva**: número menor = maior prioridade (0 é máxima).
2. **Desempate**: ordem de entrada na fila de prontos, depois id de thread.
3. **Troca de contexto**: custo cobrado quando a CPU muda de thread (também entre threads do mesmo processo); não cobrada na 1ª vez que uma thread executa.
4. **Preempção durante a troca de contexto**: a troca não é interrompida. Ao final dela (`TROCA_FIM`), se algum pronto tiver prioridade estritamente maior que a thread escolhida, ela volta para a fila de prontos e o despacho é refeito (nova troca é cobrada).
5. **Fim e chegada simultâneos**: se uma thread termina seu último passo no instante em que chega outra mais prioritária, ela finaliza, sem preempção.
6. **Página fixada**: uma página recém-carregada não pode ser vítima até que as threads que a esperavam refaçam a referência. A política escolhe entre as demais; se todas estiverem fixadas, a carga é adiada (`CARGA_ADIADA`).
7. **Fim do processo**: arquivos abertos são fechados e os quadros são liberados.
8. **Registradores**: `R0` resultado da última operação de arquivo (`-1` em erro), `R1` último endereço físico, `R2` unidades de CPU usadas, `R3` quantidade de bloqueios.

## Material Externo

Nenhum. O projeto utiliza apenas a biblioteca padrão do Python 3.13 (módulos: heapq, enum, pathlib, json, dataclasses, unittest, argparse).

## Estrutura de Pastas

```
SO/
├── README.md                     # Este arquivo
├── docs/
│   ├── DESIGN.md                 # Decisões de design (contrato)
│   ├── ARQUITETURA.md            # Descrição de módulos e diagrama
│   └── RELATORIO_INTERMEDIARIO.md # Progresso, limitações, plano
├── simulador/
│   ├── __main__.py               # Ponto de entrada
│   ├── __init__.py
│   ├── cli.py                    # Interface de linha de comando
│   ├── nucleo.py                 # Simulador de eventos (Simulacao, Relogio, FilaEventos, Log)
│   ├── processos.py              # Controle de processos (PCB, TCB, Processo)
│   ├── escalonamento.py          # Políticas (FCFS, RR, Prioridade)
│   ├── configuracao.py           # Configuração validada
│   ├── carga.py                  # Carregador e validador de carga JSON
│   ├── sistema.py                # Composição dos componentes
│   ├── cpu.py                    # Despacho, troca de contexto e preempção
│   ├── chamadas.py               # Tratadores dos passos da carga
│   ├── arquivos.py               # Sistema de arquivos
│   ├── memoria.py                # Paginação e substituição FIFO global
│   ├── es.py                     # Dispositivos de disco e terminal
│   └── metricas.py               # Cálculo de métricas
├── cargas/
│   ├── verificacao_fcfs.json     # Teste FCFS
│   ├── verificacao_threads.json  # Teste com threads
│   ├── cpu_bound.json            # Limitada por CPU
│   ├── io_bound.json             # Limitada por E/S
│   └── mista.json                # CPU, E/S, memória e arquivos
├── tests/
│   ├── __init__.py
│   ├── test_arquivos.py
│   ├── test_cli.py
│   ├── test_carga.py
│   ├── test_cargas.py
│   ├── test_configuracao.py
│   ├── test_escalonamento.py
│   ├── test_memoria.py
│   ├── test_es.py
│   ├── test_experimentos.py
│   ├── test_metricas.py
│   ├── test_regressoes.py
│   ├── test_nucleo.py
│   ├── test_processos.py
│   └── test_sistema.py
├── experimentos/
│   ├── configuracoes.json        # Cenários e parâmetros fixos
│   └── executar.py               # Executa e gera as tabelas
└── .gitignore

```

## Verificação Rápida

Para validar a instalação:

```bash
python -m simulador --carga cargas/verificacao_fcfs.json --politica fcfs
```

Resultado esperado para essa carga:
```
Processo 1: Retorno=5, Espera=0, Resposta=0
Processo 2: Retorno=7, Espera=4, Resposta=4
Tempo total: 8 u.t.
```
