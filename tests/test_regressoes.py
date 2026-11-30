"""Testes de regressão de defeitos corrigidos e de requisitos da especificação."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from simulador.carga import Carga, ErroCarga, carregar_carga
from simulador.cli import main
from simulador.configuracao import Configuracao
from simulador.es import DispositivoBloco, PoliticaAtendimento
from simulador.memoria import GerenciadorMemoria, PoliticaSubstituicao
from simulador.sistema import Sistema


def processo(pid, *threads, chegada=0, prioridade=1):
    """Cada thread é uma lista de passos; os ids começam em 1."""
    return {
        "id": pid, "chegada": chegada, "prioridade": prioridade,
        "threads": [
            {"id": tid, "passos": passos}
            for tid, passos in enumerate(threads, start=1)
        ],
    }


def cpu(duracao):
    return {"tipo": "CPU", "duracao": duracao}


def mem(endereco):
    return {"tipo": "MEM", "endereco": endereco}


def montar(*processos, **configuracao):
    config = Configuracao(**configuracao)
    config.validar()
    return Sistema(config, Carga(list(processos)))


def linhas(sistema, tipo):
    return [l for l in sistema.simulacao.log.linhas() if f"] {tipo} " in l]


class TestMetricasRegressao(unittest.TestCase):
    def test_threads_com_mesmo_id_em_processos_diferentes(self):
        metricas = montar(processo(1, [cpu(5)]), processo(2, [cpu(3)])).executar()

        self.assertEqual(set(metricas.metricas_threads), {"P1.T1", "P2.T1"})
        self.assertEqual(metricas.metricas_threads["P1.T1"]["retorno"], 5)
        self.assertEqual(metricas.metricas_threads["P2.T1"]["retorno"], 8)
        json.dumps(metricas.como_dict())

    def test_troca_com_custo_zero_eh_contada(self):
        metricas = montar(processo(1, [cpu(5)]), processo(2, [cpu(3)])).executar()

        self.assertEqual(metricas.trocas_contexto, 1)
        self.assertEqual(metricas.tempo_troca_total, 0)


class TestDespachoRegressao(unittest.TestCase):
    def test_muitos_passos_instantaneos_nao_estouram_a_pilha(self):
        passos = [{"tipo": "ARQ_LISTAR", "caminho": "/"}] * 5000
        metricas = montar(processo(1, passos + [cpu(1)])).executar()

        self.assertEqual(metricas.tempo_total, 1)

    def test_muitas_threads_bloqueando_nao_estouram_a_pilha(self):
        threads = [[{"tipo": "IO", "dispositivo": "terminal"}]] * 1000
        metricas = montar(processo(1, *threads), tempo_terminal=1).executar()

        self.assertEqual(metricas.tempo_total, 1000)


class TestMemoriaRegressao(unittest.TestCase):
    def test_pagina_carregada_fica_fixada_ate_o_primeiro_uso(self):
        sistema = montar(
            processo(1, [mem(0)]), processo(2, [mem(0)]),
            molduras=1, troca_contexto=10, tempo_falta_pagina=5,
        )
        sistema.simulacao.limite_seguranca = 1000
        metricas = sistema.executar()

        self.assertEqual(metricas.faltas_pagina, 2)
        self.assertEqual(len(linhas(sistema, "FALTA_PAGINA")), 2)
        self.assertEqual(len(linhas(sistema, "CARGA_ADIADA")), 1)

    def test_traducao_para_endereco_fisico(self):
        sistema = montar(
            processo(1, [mem(7), mem(10)]), tamanho_pagina=4, molduras=2,
        )
        sistema.executar()
        acertos = linhas(sistema, "ACERTO_PAGINA")

        # 7 = pagina 1, deslocamento 3 (quadro 0); 10 = pagina 2, desl. 2 (quadro 1)
        self.assertIn("endereco_fisico=3)", acertos[0])
        self.assertIn("endereco_fisico=6)", acertos[1])

    def test_quadros_sao_liberados_na_finalizacao(self):
        sistema = montar(processo(1, [mem(0)]), processo(2, [cpu(50), mem(0)]),
                         molduras=1)
        sistema.executar()

        self.assertEqual(sistema.memoria.quadros, {})
        self.assertEqual(len(linhas(sistema, "QUADRO_LIBERADO")), 2)
        self.assertEqual(linhas(sistema, "PAGINA_SUBSTITUIDA"), [])

    def test_politica_de_substituicao_eh_plugavel(self):
        class MaisRecente(PoliticaSubstituicao):
            nome = "LIFO"

            def __init__(self):
                self.ordem = []

            def registrar_carga(self, quadro):
                self.ordem.append(quadro)

            def remover(self, quadro):
                self.ordem.remove(quadro)

            def escolher_vitima(self, fixados):
                livres = [q for q in self.ordem if q not in fixados]
                return livres[-1] if livres else None

        sistema = montar(processo(1, [mem(0), mem(4), mem(8), mem(0)]),
                         tamanho_pagina=4, molduras=2)
        sistema.memoria = GerenciadorMemoria(sistema, 4, 2, 5, MaisRecente())
        sistema.memoria.registrar_pcb(sistema.processos[1].pcb)
        metricas = sistema.executar()

        # FIFO teria 4 faltas; LIFO preserva a página 0
        self.assertEqual(metricas.faltas_pagina, 3)
        self.assertIn("substituicao LIFO", linhas(sistema, "PAGINA_SUBSTITUIDA")[0])


class TestESRegressao(unittest.TestCase):
    def test_await_espera_todas_as_operacoes_do_rotulo(self):
        sistema = montar(processo(1, [
            {"tipo": "IO_ASYNC", "dispositivo": "terminal", "rotulo": "a"},
            {"tipo": "IO_ASYNC", "dispositivo": "disco", "rotulo": "a"},
            {"tipo": "AWAIT", "rotulo": "a"},
            cpu(1),
        ]), tempo_terminal=3, tempo_disco=10)

        self.assertEqual(sistema.executar().tempo_total, 11)

    def test_rotulo_pode_ser_reusado_depois_do_await(self):
        ciclo = [
            {"tipo": "IO_ASYNC", "dispositivo": "terminal", "rotulo": "a"},
            {"tipo": "AWAIT", "rotulo": "a"},
        ]
        self.assertEqual(
            montar(processo(1, ciclo * 2), tempo_terminal=3).executar().tempo_total, 6
        )

    def test_politica_de_atendimento_eh_plugavel(self):
        class MenorPrimeiro(PoliticaAtendimento):
            def __init__(self):
                self.itens = []

            def adicionar(self, requisicao):
                self.itens.append(requisicao)
                self.itens.sort(key=lambda r: r["tamanho"])

            def retirar_proxima(self):
                return self.itens.pop(0)

            def vazia(self):
                return not self.itens

        threads = [[{"tipo": "IO", "dispositivo": "disco", "tamanho": n}]
                   for n in (1, 9, 2)]
        sistema = montar(processo(1, *threads))
        sistema.dispositivos["disco"] = DispositivoBloco(1, MenorPrimeiro())
        sistema.executar()

        ordem = [l.split("thread=")[1].split(",")[0]
                 for l in linhas(sistema, "IO_INICIO")]
        self.assertEqual(ordem, ["P1.T1", "P1.T3", "P1.T2"])


class TestBlocosDeControle(unittest.TestCase):
    def test_instante_de_criacao_eh_a_chegada(self):
        sistema = montar(processo(1, [cpu(1)], chegada=7))
        sistema.executar()

        self.assertEqual(sistema.processos[1].pcb.instante_criacao, 7)

    def test_pilha_guarda_a_chamada_bloqueante(self):
        sistema = montar(processo(1, [cpu(2), {"tipo": "IO", "dispositivo": "disco"}]))
        tcb = sistema.processos[1].pcb.threads[0]
        pilhas = []
        sistema.simulacao.agendar_em_instante(
            5, "OBSERVACAO", lambda: pilhas.append(list(tcb.pilha))
        )
        sistema.executar()

        self.assertEqual(pilhas, [[
            {"causa": "E/S bloqueante em disco", "contador_programa": 1}
        ]])
        self.assertEqual(tcb.pilha, [])

    def test_registradores_sao_preservados_na_preempcao(self):
        sistema = montar(
            processo(1, [mem(4100), cpu(4)], prioridade=5),
            processo(2, [cpu(3)], prioridade=1, chegada=8),
            tempo_falta_pagina=5,
        )
        sistema.executar()
        primeiro = sistema.processos[1].pcb.threads[0]
        segundo = sistema.processos[2].pcb.threads[0]

        # página 1 no quadro 0 -> físico 4; 1 u.t. de MEM + 4 de CPU; 1 bloqueio
        self.assertEqual(primeiro.registradores, {"R0": 0, "R1": 4, "R2": 5, "R3": 1})
        self.assertEqual(segundo.registradores, {"R0": 0, "R1": 0, "R2": 3, "R3": 0})

    def test_pcb_guarda_ultimo_contexto(self):
        sistema = montar(processo(1, [cpu(2), cpu(3)]))
        sistema.executar()
        pcb = sistema.processos[1].pcb

        self.assertEqual(pcb.contador_programa, 2)
        self.assertEqual(pcb.registradores["R2"], 5)


class TestArquivosRegressao(unittest.TestCase):
    def test_operacoes_invalidas_sao_registradas_e_a_thread_prossegue(self):
        sistema = montar(processo(1, [
            {"tipo": "ARQ_CRIAR", "caminho": "/a", "arquivo_tipo": "arquivo",
             "permissoes": "r"},
            {"tipo": "ARQ_ABRIR", "caminho": "/a", "modo": "w", "rotulo": "w"},
            {"tipo": "ARQ_ABRIR", "caminho": "/a", "modo": "r", "rotulo": "f"},
            {"tipo": "ARQ_FECHAR", "rotulo": "f"},
            {"tipo": "ARQ_LER", "rotulo": "f", "bytes": 1},
            {"tipo": "ARQ_REMOVER", "caminho": "/nao_existe"},
            cpu(2),
        ]))
        metricas = sistema.executar()
        erros = linhas(sistema, "ARQ_ERRO")

        self.assertEqual(len(erros), 3)
        self.assertIn("PermissaoNegada", erros[0])
        self.assertIn("rotulo de arquivo nao aberto", erros[1])
        self.assertIn("caminho inexistente", erros[2])
        self.assertEqual(metricas.tempo_total, 2)
        tcb = sistema.processos[1].pcb.threads[0]
        self.assertEqual(tcb.registradores["R0"], -1)


class TestEntradaESaidaDaCLI(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def gravar(self, *processos):
        caminho = self.pasta / "carga.json"
        caminho.write_text(json.dumps({"processos": processos}), encoding="utf-8")
        return caminho

    def executar(self, *argumentos):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            codigo = main([str(a) for a in argumentos])
        return codigo, saida.getvalue(), erro.getvalue()

    def test_await_de_rotulo_de_outra_thread_eh_rejeitado(self):
        caminho = self.gravar(processo(
            1,
            [{"tipo": "IO_ASYNC", "dispositivo": "disco", "rotulo": "a"}],
            [{"tipo": "AWAIT", "rotulo": "a"}],
        ))
        with self.assertRaises(ErroCarga):
            carregar_carga(caminho)

    def test_bytes_negativos_tem_mensagem_coerente(self):
        caminho = self.gravar(processo(1, [
            {"tipo": "ARQ_ABRIR", "caminho": "/a", "modo": "r", "rotulo": "f"},
            {"tipo": "ARQ_LER", "rotulo": "f", "bytes": -1},
        ]))
        with self.assertRaises(ErroCarga) as ctx:
            carregar_carga(caminho)
        self.assertIn("bytes deve ser >= 0", str(ctx.exception))

    def test_valores_nao_textuais_sao_erros_de_carga(self):
        for passo in ({"tipo": []}, {"tipo": "IO", "dispositivo": {}},
                      {"tipo": "IO_ASYNC", "dispositivo": [], "rotulo": "a"}):
            with self.subTest(passo=passo), self.assertRaises(ErroCarga):
                carregar_carga(self.gravar(processo(1, [passo])))

    def test_carga_ilegivel_eh_erro_de_carga(self):
        binario = self.pasta / "binario.json"
        binario.write_bytes(b"\xff\xfe\x00")
        for caminho in (binario, self.pasta):
            with self.subTest(caminho=caminho), self.assertRaises(ErroCarga):
                carregar_carga(caminho)

    def test_falha_ao_gravar_saida_retorna_erro_sem_resultados(self):
        caminho = self.gravar(processo(1, [cpu(1)]))
        for opcao in ("--log", "--metricas-json"):
            with self.subTest(opcao=opcao):
                codigo, saida, erro = self.executar(
                    "--carga", caminho, opcao, self.pasta
                )
                self.assertEqual(codigo, 2)
                self.assertEqual(saida, "")
                self.assertTrue(erro.startswith("erro: nao foi possivel gravar"))

    def test_operacao_invalida_de_arquivo_nao_perde_o_log(self):
        caminho = self.gravar(processo(
            1, [{"tipo": "ARQ_REMOVER", "caminho": "/x"}, cpu(1)]
        ))
        log = self.pasta / "saida.log"
        codigo, _, _ = self.executar("--carga", caminho, "--log", log)

        self.assertEqual(codigo, 0)
        self.assertIn("ARQ_ERRO", log.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
