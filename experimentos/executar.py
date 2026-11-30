"""Executa os experimentos de configuracoes.json e gera tabelas CSV e Markdown.

Uso: python -m experimentos.executar [--saida PASTA]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from simulador.carga import carregar_carga
from simulador.configuracao import Configuracao
from simulador.sistema import Sistema

RAIZ = Path(__file__).resolve().parent.parent
CONFIGURACOES = Path(__file__).resolve().parent / "configuracoes.json"

# Coluna -> casas decimais. Tempos em u.t.; médias são por processo.
COLUNAS = {
    "Tempo total": 0, "Retorno médio": 1, "Espera média": 1,
    "Resposta média": 1, "Throughput": 4, "CPU (%)": 1, "Sobrecarga (%)": 1,
    "Disco (%)": 1, "Terminal (%)": 1, "Trocas": 0, "Tempo de troca": 0,
    "Faltas": 0, "Taxa de faltas (%)": 1, "Substituições": 0,
}


def montar_configuracao(base, experimento, cenario):
    """Aplica o cenário sobre a base, sem mexer no que não está em estudo."""
    mudancas = {k: v for k, v in cenario.items() if k != "nome"}
    indevidas = set(mudancas) - set(experimento["varia"])
    if indevidas:
        raise ValueError(
            f"{experimento['id']}: {cenario['nome']} altera {sorted(indevidas)}, "
            "que nao esta em 'varia'"
        )
    valores = {**base, **experimento.get("fixos", {}), **mudancas}
    configuracao = Configuracao(**valores)
    configuracao.validar()
    return configuracao


def medir(carga, configuracao):
    """Executa a carga e devolve (linha de métricas, retorno por processo)."""
    sistema = Sistema(configuracao, carregar_carga(RAIZ / "cargas" / f"{carga}.json"))
    m = sistema.executar()
    processos = m.metricas_processos.values()

    def media(chave):
        return sum(p[chave] for p in processos) / len(processos)

    substituicoes = sum(
        "] PAGINA_SUBSTITUIDA " in linha for linha in sistema.simulacao.log.linhas()
    )
    valores = [
        m.tempo_total, media("retorno"), media("espera"), media("resposta"),
        m.throughput, m.utilizacao_cpu * 100, m.utilizacao_sobrecarga * 100,
        m.utilizacao_dispositivos["disco"] * 100,
        m.utilizacao_dispositivos["terminal"] * 100,
        m.trocas_contexto, m.tempo_troca_total,
        m.faltas_pagina, m.taxa_faltas * 100, substituicoes,
    ]
    linha = {
        coluna: round(valor, casas) if casas else valor
        for (coluna, casas), valor in zip(COLUNAS.items(), valores, strict=True)
    }
    return linha, {p["processo_id"]: p["retorno"] for p in processos}


def comando(carga, configuracao):
    """Comando da CLI que reproduz a execução."""
    opcoes = " ".join(
        f"--{nome.replace('_', '-')} {valor}"
        for nome, valor in configuracao.como_dict().items() if valor is not None
    )
    return f"python -m simulador --carga cargas/{carga}.json {opcoes}"


def tabela_markdown(linhas):
    """Tabela com uma linha por cenário."""
    colunas = list(linhas[0])
    corpo = [[str(linha[c]) for c in colunas] for linha in linhas]
    return "\n".join(
        "| " + " | ".join(celulas) + " |"
        for celulas in (colunas, ["---"] * len(colunas), *corpo)
    )


def gravar_csv(caminho, linhas):
    with open(caminho, "w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)


def executar_experimento(base, experimento, saida):
    """Executa um experimento, grava os CSV e devolve a seção em Markdown."""
    fixos = {**base, **experimento.get("fixos", {})}
    constantes = ", ".join(
        f"{k}={v}" for k, v in fixos.items()
        if k not in experimento["varia"] and v is not None
    )
    partes = [
        f"## Experimento {experimento['id']}: {experimento['titulo']}",
        f"Varia: {', '.join(experimento['varia'])}. Constantes: {constantes}.",
    ]
    for carga in experimento["cargas"]:
        linhas, retornos, comandos = [], [], []
        for cenario in experimento["cenarios"]:
            configuracao = montar_configuracao(base, experimento, cenario)
            linha, retorno = medir(carga, configuracao)
            linhas.append({"Cenário": cenario["nome"], **linha})
            retornos.append({
                "Cenário": cenario["nome"],
                **{f"P{pid}": valor for pid, valor in sorted(retorno.items())},
            })
            comandos.append(comando(carga, configuracao))

        nome = f"{experimento['id']}_{carga}"
        gravar_csv(saida / f"{nome}.csv", linhas)
        partes += [f"### Carga {carga}", tabela_markdown(linhas)]
        if experimento.get("por_processo"):
            gravar_csv(saida / f"{nome}_retorno_por_processo.csv", retornos)
            partes += ["Tempo de retorno por processo:", tabela_markdown(retornos)]
        partes += ["Comandos:", "```\n" + "\n".join(comandos) + "\n```"]
    return "\n\n".join(partes)


def executar(saida):
    """Executa todos os experimentos e devolve o caminho do relatório."""
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    plano = json.loads(CONFIGURACOES.read_text(encoding="utf-8"))
    secoes = [
        "# Resultados dos experimentos",
        "Tempos em unidades lógicas (u.t.); médias por processo. "
        "A espera de um processo soma a de suas threads.",
    ]
    for experimento in plano["experimentos"]:
        secoes.append(executar_experimento(plano["base"], experimento, saida))
    relatorio = saida / "tabelas.md"
    relatorio.write_text("\n\n".join(secoes) + "\n", encoding="utf-8")
    return relatorio


def main(argv=None):
    parser = argparse.ArgumentParser(description="Executa os experimentos do relatório")
    parser.add_argument("--saida", default=RAIZ / "saida" / "experimentos",
                        help="pasta das tabelas (padrão: saida/experimentos)")
    args = parser.parse_args(argv)
    try:
        relatorio = executar(args.saida)
    except OSError as e:
        print(f"erro: nao foi possivel acessar {e.filename}: {e.strerror}",
              file=sys.stderr)
        return 2
    print(relatorio.read_text(encoding="utf-8"))
    print(f"Tabelas gravadas em {relatorio.parent}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
