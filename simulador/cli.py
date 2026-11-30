import argparse
import json
import sys
from pathlib import Path

from simulador.configuracao import Configuracao, ErroConfiguracao
from simulador.carga import carregar_carga, ErroCarga
from simulador.sistema import Sistema
from simulador.nucleo import ErroSimulacao


def main(argv=None) -> int:
    """Função principal da CLI.
    
    Args:
        argv: lista de argumentos (None = usa sys.argv[1:])
    
    Returns:
        0 em sucesso, 2 em erro
    """
    parser = argparse.ArgumentParser(
        prog='simulador',
        description='Simulador didático de Sistema Operacional'
    )
    
    parser.add_argument(
        '--carga',
        required=True,
        help='Arquivo de carga JSON'
    )
    parser.add_argument(
        '--politica',
        choices=['fcfs', 'rr', 'prioridade'],
        default='fcfs',
        help='Política de escalonamento (default: fcfs)'
    )
    parser.add_argument(
        '--quantum',
        type=int,
        default=None,
        help='Quantum para escalonamento RR'
    )
    parser.add_argument(
        '--troca-contexto',
        type=int,
        default=0,
        dest='troca_contexto',
        help='Tempo de troca de contexto (default: 0)'
    )
    parser.add_argument(
        '--tamanho-pagina',
        type=int,
        default=4096,
        dest='tamanho_pagina',
        help='Tamanho da página de memória (default: 4096)'
    )
    parser.add_argument(
        '--molduras',
        type=int,
        default=8,
        help='Número de molduras físicas (default: 8)'
    )
    parser.add_argument(
        '--tempo-falta-pagina',
        type=int,
        default=5,
        dest='tempo_falta_pagina',
        help='Tempo de falta de página (default: 5)'
    )
    parser.add_argument(
        '--tempo-disco',
        type=int,
        default=10,
        dest='tempo_disco',
        help='Tempo de operação em disco (default: 10)'
    )
    parser.add_argument(
        '--tempo-terminal',
        type=int,
        default=3,
        dest='tempo_terminal',
        help='Tempo de operação em terminal (default: 3)'
    )
    parser.add_argument(
        '--semente',
        type=int,
        default=0,
        help='Semente para gerador de números aleatórios (default: 0)'
    )
    parser.add_argument(
        '--log',
        default=None,
        metavar='ARQ',
        help='Arquivo de saída do log'
    )
    parser.add_argument(
        '--metricas-json',
        default=None,
        metavar='ARQ',
        dest='metricas_json',
        help='Arquivo de saída das métricas em JSON'
    )
    
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        if e.code == 2:
            return 2
        raise
    
    # Monta configuração
    try:
        config = Configuracao(
            politica=args.politica,
            quantum=args.quantum,
            troca_contexto=args.troca_contexto,
            tamanho_pagina=args.tamanho_pagina,
            molduras=args.molduras,
            tempo_falta_pagina=args.tempo_falta_pagina,
            tempo_disco=args.tempo_disco,
            tempo_terminal=args.tempo_terminal,
            semente=args.semente,
        )
        config.validar()
    except ErroConfiguracao as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    
    # Carrega carga
    try:
        carga = carregar_carga(args.carga)
    except ErroCarga as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    
    # Cria e executa sistema
    try:
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
    except ErroSimulacao as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    
    # Gera saída
    log_linhas = sistema.simulacao.log.linhas()
    log_texto = '\n'.join(log_linhas)
    metricas_texto = metricas.como_texto()
    metricas_dict = metricas.como_dict()
    
    # Grava os arquivos antes de imprimir, para não exibir resultados parciais
    try:
        if args.log:
            _gravar(args.log, log_texto + '\n')
        if args.metricas_json:
            _gravar(args.metricas_json,
                    json.dumps(metricas_dict, indent=2, ensure_ascii=False))
    except OSError as e:
        print(f"erro: nao foi possivel gravar {e.filename}: {e.strerror}",
              file=sys.stderr)
        return 2

    if not args.log:
        print(log_texto)
    print(metricas_texto)

    return 0


def _gravar(caminho, texto):
    """Grava um arquivo de saída, criando os diretórios necessários."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding='utf-8')
