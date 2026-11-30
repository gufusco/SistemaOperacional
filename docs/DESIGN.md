# Projeto do simulador (decisões fechadas)

Contrato compartilhado entre todos os módulos. Tudo em português (sem acentos em identificadores), Python 3.13, só biblioteca padrão, testes com `unittest`.

## Decisões
- Simulador de eventos discretos com clock lógico (inteiro). Sem threads/processos reais do Python.
- Prioridade: PREEMPTIVA, número menor = maior prioridade. Pertence ao processo (threads herdam).
- Desempate em todas as filas: ordem de entrada na fila de prontos (contador sequencial), depois id.
- Troca de contexto: custo configurável, cobrado quando a CPU muda de thread (também entre threads do mesmo processo); não cobrada se a mesma thread continua. Durante a troca a CPU não executa carga útil.
- Memória: paginação, molduras globais, política de substituição plugável (`PoliticaSubstituicao`), FIFO global. A página carregada fica fixada até o primeiro uso; sem quadro disponível, a carga é adiada. Os quadros são liberados no fim do processo. Falta de página bloqueia a thread pelo tempo configurado; ao voltar, a referência é refeita (acerto).
- Cada passo CPU consome N unidades; cada referência de memória (MEM) consome 1 unidade de CPU.
- E/S: 1 disco (bloco) e 1 terminal (caractere), política de atendimento plugável (`PoliticaAtendimento`), FCFS por dispositivo. Duração do serviço = tempo_base × tamanho (campo de IO, padrão 1); IO_ASYNC usa tamanho 1. IO bloqueante bloqueia a thread, incrementa PC uma vez e desbloqueia ao fim. IO_ASYNC submete e retorna CONCLUIDO imediatamente. O rótulo vale dentro da thread e AWAIT espera todas as operações pendentes com ele: bloqueia sem polling se não concluído, passa instantaneamente se concluído. A conclusão gera IO_FIM e INTERRUPCAO.
- Arquivos: hierárquico, FCB simplificado, alocação ENCADEADA em blocos lógicos de 4 bytes, tabela global de abertos + descritores por processo. READ/WRITE usam o disco (bloqueiam a thread); operações administrativas são instantâneas. `w` exige arquivo existente, trunca e começa no byte 0; `r` começa no início. Operação inválida gera ARQ_ERRO, põe -1 em R0 e a thread prossegue.
- Semente: usada só pelo gerador opcional de cargas; o simulador é determinístico e registra a semente no log.

## Formato da carga (JSON)
```json
{
  "processos": [
    {"id": 1, "chegada": 0, "prioridade": 2,
     "threads": [
       {"id": 1, "passos": [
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
       ]}
     ]}
  ]
}
```
Validação obrigatória: tipos conhecidos, ids únicos, valores inteiros >= 0, referências estáticas de rótulo (de arquivo em nível de processo, de IO_ASYNC em nível de thread), permissões `r`, `w` ou `rw` e dispositivos válidos. O estado temporal de descritores é validado em execução.

## CLI (`python -m simulador`)
`--carga ARQ` `--politica {fcfs,rr,prioridade}` `--quantum N` `--troca-contexto N` `--tamanho-pagina N` `--molduras N` `--tempo-falta-pagina N` `--tempo-disco N` `--tempo-terminal N` `--semente N` `--log ARQ` `--metricas-json ARQ`. Parâmetro inválido: mensagem objetiva em stderr e código de saída 2, sem gerar resultados parciais.

## Log
Cada linha: `[t=<clock>] <TIPO> <objetos> | <descrição>`. Início do log: bloco `CONFIG` com todos os parâmetros e a semente. Tipos: CHEGADA, ADMISSAO, DESPACHO, TROCA_INICIO, TROCA_FIM, PREEMPCAO, QUANTUM_FIM, BLOQUEIO, DESBLOQUEIO, INTERRUPCAO, FALTA_PAGINA, PAGINA_CARREGADA, PAGINA_SUBSTITUIDA, ACERTO_PAGINA, CARGA_ADIADA, QUADRO_LIBERADO, ARQ_*, ARQ_ERRO, FINALIZACAO. Toda mudança de estado passa por um único método que exige uma causa e registra no log.

## Métricas
Retorno, espera (soma na fila de prontos), resposta (chegada -> 1º uso da CPU), utilização CPU (carga útil; sobrecarga informada à parte), utilização por dispositivo, throughput (processos concluídos / tempo total), faltas de página (qtd e taxa), trocas de contexto (qtd e tempo total).

## Estrutura de pastas
`simulador/` (nucleo, sistema, cpu, chamadas, processos, escalonamento, memoria, es, arquivos, metricas, carga, cli), `cargas/`, `tests/`, `docs/`, `experimentos/`.
