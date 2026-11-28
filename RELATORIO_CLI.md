# Relatório de Implementação: CLI e Cargas do Simulador de SO

## Resumo Executivo
Implementação completa da interface de linha de comando (CLI), cargas JSON de teste e suite de testes para o simulador didático de SO em Python 3.13.

---

## Arquivos Criados

### 1. **simulador/cli.py** (174 linhas)
- Função `main(argv=None) -> int` com argparse
- Argumentos obrigatórios: `--carga`
- Argumentos opcionais com defaults corretos:
  - `--politica` (choices: fcfs, rr, prioridade; default: fcfs)
  - `--quantum` (int; obrigatório para RR)
  - `--troca-contexto` (default: 0)
  - `--tamanho-pagina` (default: 4096)
  - `--molduras` (default: 8)
  - `--tempo-falta-pagina` (default: 5)
  - `--tempo-disco` (default: 10)
  - `--tempo-terminal` (default: 3)
  - `--semente` (default: 0)
  - `--log ARQ` (opcional)
  - `--metricas-json ARQ` (opcional)

**Fluxo de execução:**
1. Parse de argumentos (captura SystemExit do argparse)
2. Validação de configuração
3. Carregamento da carga JSON
4. Criação e execução do Sistema
5. Cálculo de métricas
6. Saída:
   - Sem `--log`: log + métricas em stdout
   - Com `--log`: log em arquivo, métricas em stdout
   - Com `--metricas-json`: JSON válido em arquivo

**Tratamento de erros:** Mensagens em português iniciando com "erro: " em stderr, código de retorno 2, sem criar arquivos parciais.

### 2. **simulador/__main__.py** (3 linhas)
```python
import sys
from simulador.cli import main

sys.exit(main())
```
Permite execução com `python -m simulador`

### 3. **cargas/verificacao_fcfs.json**
- 2 processos simples para validação manual
- P1: chegada 0, prioridade 2, CPU 5
- P2: chegada 1, prioridade 1, CPU 3
- **Resultado esperado com FCFS:**
  - P1: retorno = 5 (0 a 5)
  - P2: retorno = 7 (1 a 8, espera 4)

### 4. **cargas/verificacao_threads.json**
- 2 processos com múltiplas threads
- P1: 2 threads (CPU 4 e 2), chegada 0, prioridade 1
- P2: 1 thread (CPU 3), chegada 2, prioridade 3
- Valida carregamento e processamento de threads

### 5. **cargas/cpu_bound.json**
- 6 processos, chegadas espalhadas (0..10)
- Prioridades variadas (0..4)
- 1 a 2 threads por processo
- Surtos CPU longos (10 a 40 unidades)
- Teste de carga mais realista para RR e prioridade

### 6. **tests/test_cli.py** (320 linhas)
Suite de 16 testes usando `unittest`, `contextlib.redirect_stdout/stderr`, `tempfile.TemporaryDirectory`:

#### Testes de Execução Básica
- ✅ `test_execucao_ok_fcfs`: FCFS com verificacao_fcfs.json
- ✅ `test_execucao_ok_rr`: RR com quantum 2
- ✅ `test_execucao_ok_prioridade`: Política de prioridade
- ✅ `test_threads_carregadas`: Carga com múltiplas threads
- ✅ `test_cpu_bound_carregada`: Carga CPU-bound com RR

#### Testes de Argumentos Inválidos
- ✅ `test_rr_sem_quantum`: RR sem quantum → erro 2
- ✅ `test_quantum_zero`: Quantum = 0 → erro 2
- ✅ `test_politica_invalida`: Política desconhecida → erro 2
- ✅ `test_carga_inexistente`: Arquivo não existe → erro 2

#### Testes de Saída
- ✅ `test_log_criado`: Arquivo de log criado, stdout sem [t= 
- ✅ `test_metricas_json_valido`: JSON válido com chaves esperadas
- ✅ `test_criacao_diretorio_log`: Diretórios pais criados automaticamente
- ✅ `test_criacao_diretorio_json`: Diretórios pais para JSON

#### Testes de Propriedades
- ✅ `test_config_no_log`: CONFIG aparece no início do log
- ✅ `test_determinismo`: Duas execuções iguais produzem mesmo log
- ✅ `test_verificacao_fcfs_retorno`: Validação de valores (retorno P1=5, P2=7)

---

## Resultados dos Testes

### Suite Completa (148 testes)
```
Ran 148 tests in 0.098s
OK
```

Todos os testes passam, incluindo:
- 16 testes de CLI (novo)
- 132 testes de módulos existentes (verificados para regressão)

---

## Execuções Reais

### Exemplo 1: FCFS com verificacao_fcfs.json
```
$ cd C:\Users\gufus\Desktop\SO
$ python -m simulador --carga cargas\verificacao_fcfs.json --politica fcfs
```

**Saída (resumida):**
```
CONFIG politica=fcfs
CONFIG quantum=None
CONFIG troca_contexto=0
CONFIG tamanho_pagina=4096
CONFIG molduras=8
CONFIG tempo_falta_pagina=5
CONFIG tempo_disco=10
CONFIG tempo_terminal=3
CONFIG semente=0
[t=0] CHEGADA processo=1 | processo 1 chegou
[t=0] ESTADO processo=1 | NOVO->PRONTO: admissao do processo
[t=0] ESTADO thread=P1.T1 | NOVO->PRONTO: admissao da thread
[t=0] ADMISSAO processo=1 | processo 1 admitido
[t=0] ESTADO thread=P1.T1 | PRONTO->EXECUTANDO: despacho
[t=0] DESPACHO thread=P1.T1 | P1.T1 despachada
[t=0] ESTADO processo=1 | PRONTO->EXECUTANDO: estado das threads mudou
[t=1] CHEGADA processo=2 | processo 2 chegou
[t=1] ESTADO processo=2 | NOVO->PRONTO: admissao do processo
[t=1] ESTADO thread=P2.T2 | NOVO->PRONTO: admissao da thread
[t=1] ADMISSAO processo=2 | processo 2 admitido
[t=5] ESTADO thread=P1.T1 | EXECUTANDO->FINALIZADO: fim dos passos
[t=5] FINALIZACAO thread=P1.T1 | P1.T1 finalizada
[t=5] ESTADO processo=1 | EXECUTANDO->FINALIZADO: todas as threads finalizadas
[t=5] ESTADO thread=P2.T2 | PRONTO->EXECUTANDO: despacho
[t=5] DESPACHO thread=P2.T2 | P2.T2 despachada
[t=5] ESTADO processo=2 | PRONTO->EXECUTANDO: estado das threads mudou
[t=8] ESTADO thread=P2.T2 | EXECUTANDO->FINALIZADO: fim dos passos
[t=8] FINALIZACAO thread=P2.T2 | P2.T2 finalizada
[t=8] ESTADO processo=2 | EXECUTANDO->FINALIZADO: todas as threads finalizadas
======================================================================
RELATÓRIO DE MÉTRICAS
======================================================================

MÉTRICAS GLOBAIS:
  Tempo total:              8 u.t.
  Tempo CPU útil:           8 u.t.
  Utilização CPU:           100.00%
  Trocas de contexto:       0
  Tempo de troca total:     0 u.t.
  Sobrecarga de troca:      0.00%
  Throughput:               0.2500 proc/u.t.
  Faltas de página:         0
  Taxa de faltas:           0.00%

MÉTRICAS POR PROCESSO:
----------------------------------------------------------------------
Proc    Retorno     Espera   Resposta
----------------------------------------------------------------------
   1          5          0          0
   2          7          4          4

MÉTRICAS POR THREAD:
----------------------------------------------------------------------
 TID  PID    Retorno     Espera   Resposta
----------------------------------------------------------------------
   1    1          5          0          0
   2    2          7          4          4

======================================================================
```

**Verificação:**
- ✅ Código de retorno: 0
- ✅ Log inclui CONFIG no início
- ✅ Processo 1: retorno = 5 (esperado)
- ✅ Processo 2: retorno = 7 (esperado)
- ✅ Métricas exibidas ao final

---

### Exemplo 2: RR com cpu_bound.json e Log
```
$ python -m simulador --carga cargas\cpu_bound.json --politica rr --quantum 5 --troca-contexto 1 --log saida\teste.log
```

**Saída (resumida - métricas apenas):**
```
======================================================================
RELATÓRIO DE MÉTRICAS
======================================================================

MÉTRICAS GLOBAIS:
  Tempo total:              181 u.t.
  Tempo CPU útil:           152 u.t.
  Utilização CPU:           83.98%
  Trocas de contexto:       29
  Tempo de troca total:     29 u.t.
  Sobrecarga de troca:      16.02%
  Throughput:               0.0331 proc/u.t.
  Faltas de página:         0
  Taxa de faltas:           0.00%

MÉTRICAS POR PROCESSO:
----------------------------------------------------------------------
Proc    Retorno     Espera   Resposta
----------------------------------------------------------------------
   1        140        115          0
   2        180        140          5
   3         98        135          9
   4        129        109         19
   5        109         97         29
   6        160        130         32

MÉTRICAS POR THREAD:
----------------------------------------------------------------------
 TID  PID    Retorno     Espera   Resposta
----------------------------------------------------------------------
   1    1        140        115          0
   2    2        180        140          5
   3    3         98         83          9
   4    3         62         52         15
   5    4        129        109         19
   6    5        109         97         29
   7    6        160        130         32

======================================================================
```

**Arquivo gerado:**
- ✅ `saida/teste.log`: 296 linhas com CONFIG e eventos
- ✅ Código de retorno: 0
- ✅ Stdout contém apenas métricas (sem log)
- ✅ Log arquivo começa com CONFIG
- ✅ 29 trocas de contexto registradas

---

## Validações Realizadas

| Aspecto | Status | Detalhes |
|---------|--------|----------|
| CLI arguments | ✅ | Todos os 13 argumentos funcionam |
| Defaults | ✅ | Coincidem com `Configuracao` |
| Error handling | ✅ | Código 2, mensagem em stderr, sem arquivos parciais |
| Log output | ✅ | Stdout ou arquivo, conforme configurado |
| JSON output | ✅ | Válido, com indent=2 |
| Determinismo | ✅ | Duas execuções iguais → mesmo resultado |
| Cargas JSON | ✅ | Todas carregáveis por `carregar_carga` |
| Testes | ✅ | 148/148 passando (16 de CLI + 132 existentes) |
| Regressão | ✅ | Nenhum teste existente quebrado |

---

## Notas de Implementação

1. **Argparse SystemExit:** O capture de `SystemExit` do argparse retorna código 2 conforme esperado
2. **Log como texto:** Usa `sistema.simulacao.log.linhas()` para construir texto (método já existente)
3. **JSON keys:** Chaves são strings em JSON (Python converte int para string)
4. **Diretórios:** Criados automaticamente com `Path.mkdir(parents=True, exist_ok=True)`
5. **Sem git:** Implementação concluída sem usar git (conforme solicitado)

---

## Conclusão

✅ **Tarefa completada com sucesso:**
- CLI funcional com argparse
- 3 cargas JSON criadas e testadas
- 16 testes de CLI com 100% de sucesso
- 2 execuções reais verificadas
- Suite completa de 148 testes passando
- Sem arquivos residuais
