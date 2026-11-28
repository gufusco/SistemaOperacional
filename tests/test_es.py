import unittest
from simulador.configuracao import Configuracao
from simulador.carga import Carga
from simulador.sistema import Sistema


class TestIO(unittest.TestCase):
    """Testes para IO bloqueante, IO_ASYNC, AWAIT e metricas de dispositivos."""

    def test_io_bloqueante_basico(self):
        """IO bloqueante: thread bloqueia, dispositivo processa, thread desbloqueia."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=10,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {
                        "id": 1,
                        "passos": [
                            {"tipo": "CPU", "duracao": 2},
                            {"tipo": "IO", "dispositivo": "disco", "tamanho": 1},
                            {"tipo": "CPU", "duracao": 1}
                        ]
                    }
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # P1: CPU 0-2, IO 2-12 (tempo_base=10, tamanho=1 -> 10*1=10), CPU 12-13
        # tempo_total = 13
        self.assertEqual(metricas.tempo_total, 13)
        self.assertEqual(metricas.metricas_processos[1]["retorno"], 13)

        # Verifica log com IO_INICIO e IO_FIM
        log_texto = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("IO_INICIO", log_texto)
        self.assertIn("IO_FIM", log_texto)

    def test_io_com_tamanho(self):
        """IO com tamanho 3: duracao = tempo_base * tamanho = 10 * 3 = 30."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=10,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {
                        "id": 1,
                        "passos": [
                            {"tipo": "IO", "dispositivo": "disco", "tamanho": 3}
                        ]
                    }
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # IO 0-30 (10 * 3 = 30)
        self.assertEqual(metricas.tempo_total, 30)

    def test_io_fcfs_duas_requisicoes_sequenciais(self):
        """Duas threads ao mesmo disco sao FCFS: segunda comeca so apos fim da primeira."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=5,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {"id": 1, "passos": [{"tipo": "IO", "dispositivo": "disco", "tamanho": 2}]}
                ]
            },
            {
                "id": 2,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {"id": 2, "passos": [{"tipo": "IO", "dispositivo": "disco", "tamanho": 3}]}
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # P1: IO 0-10 (5 * 2)
        # P2: IO 10-25 (5 * 3)
        # tempo_total = 25
        self.assertEqual(metricas.tempo_total, 25)

    def test_io_fcfs_preservado_ao_desbloquear_thread(self):
        """Um IO iniciado durante o desbloqueio entra depois dos pedidos já na fila."""
        config = Configuracao(tempo_disco=3)
        config.validar()
        carga = Carga([{
            "id": 1, "chegada": 0, "prioridade": 0,
            "threads": [
                {"id": 1, "passos": [
                    {"tipo": "IO", "dispositivo": "disco"},
                    {"tipo": "IO", "dispositivo": "disco"},
                ]},
                {"id": 2, "passos": [{"tipo": "IO", "dispositivo": "disco"}]},
            ],
        }])

        sistema = Sistema(config, carga)
        sistema.executar()

        inicios = [linha for linha in sistema.simulacao.log.linhas()
                   if "IO_INICIO" in linha]
        self.assertIn("t=0", inicios[0])
        self.assertIn("thread=P1.T1", inicios[0])
        self.assertIn("t=3", inicios[1])
        self.assertIn("thread=P1.T2", inicios[1])
        self.assertIn("t=6", inicios[2])
        self.assertIn("thread=P1.T1", inicios[2])

    def test_disco_terminal_paralelo(self):
        """Disco e terminal funcionam em paralelo (eventos discretos)."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=10,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {"id": 1, "passos": [{"tipo": "IO", "dispositivo": "disco", "tamanho": 1}]}
                ]
            },
            {
                "id": 2,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {"id": 2, "passos": [{"tipo": "IO", "dispositivo": "terminal", "tamanho": 1}]}
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # P1: IO disco 0-10
        # P2: IO terminal 0-5 (paralelo ao disco)
        # tempo_total = 10 (max dos dois)
        self.assertEqual(metricas.tempo_total, 10)

    def test_io_async_permite_cpu_avanco(self):
        """IO_ASYNC permite CPU avancar antes da conclusao."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=50,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {
                        "id": 1,
                        "passos": [
                            {"tipo": "IO_ASYNC", "dispositivo": "disco", "rotulo": "a"},
                            {"tipo": "CPU", "duracao": 10}
                        ]
                    }
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # IO_ASYNC comeca em 0, CPU avanca imediatamente em 0-10
        # IO completa em 50, thread ja terminou em 10
        # tempo_total = 50
        self.assertEqual(metricas.tempo_total, 50)

    def test_await_nao_concluido_bloqueia(self):
        """AWAIT nao concluido bloqueia sem polling ate interrup cao."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=50,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {
                        "id": 1,
                        "passos": [
                            {"tipo": "IO_ASYNC", "dispositivo": "disco", "rotulo": "x"},
                            {"tipo": "AWAIT", "rotulo": "x"}
                        ]
                    }
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # IO_ASYNC comeca em 0, AWAIT bloqueia em 0
        # IO completa em 50, thread desbloqueia e termina
        # tempo_total = 50
        self.assertEqual(metricas.tempo_total, 50)
        self.assertEqual(metricas.metricas_processos[1]["retorno"], 50)

    def test_await_concluido_nao_bloqueia(self):
        """AWAIT concluido retorna imediatamente sem bloquear."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=5,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {
                        "id": 1,
                        "passos": [
                            {"tipo": "IO_ASYNC", "dispositivo": "disco", "rotulo": "y"},
                            {"tipo": "CPU", "duracao": 10},
                            {"tipo": "AWAIT", "rotulo": "y"}
                        ]
                    }
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # IO_ASYNC comeca em 0 (duracao 5)
        # CPU 0-10
        # IO completa em 5, flag marcada completa
        # AWAIT em 10 retorna imediatamente (flag ja completa)
        # tempo_total = 10
        self.assertEqual(metricas.tempo_total, 10)

    def test_metricas_utilizacao_dispositivos(self):
        """Metricas incluem utilizacao por dispositivo (tempo_ocupado / tempo_total)."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=10,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {"id": 1, "passos": [{"tipo": "IO", "dispositivo": "disco", "tamanho": 2}]}
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # Disco: 10 * 2 = 20 unidades ocupadas em tempo_total = 20
        # Utilizacao = 20 / 20 = 1.0
        self.assertIn("disco", metricas.utilizacao_dispositivos)
        self.assertAlmostEqual(metricas.utilizacao_dispositivos["disco"], 1.0, places=2)

        # Terminal nao foi usado
        self.assertIn("terminal", metricas.utilizacao_dispositivos)
        self.assertEqual(metricas.utilizacao_dispositivos["terminal"], 0.0)

    def test_metricas_utilizacao_parcial(self):
        """Utilizacao parcial quando dispositivo nao fica ocioso o tempo inteiro."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=10,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {
                        "id": 1,
                        "passos": [
                            {"tipo": "IO", "dispositivo": "disco", "tamanho": 1},
                            {"tipo": "CPU", "duracao": 10}
                        ]
                    }
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # Disco: 10 unidades ocupadas em tempo_total = 20
        # Utilizacao = 10 / 20 = 0.5
        self.assertAlmostEqual(
            metricas.utilizacao_dispositivos["disco"],
            0.5,
            places=2
        )

    def test_io_async_multiplos_raus(self):
        """IO_ASYNC multiplas operacoes em paralelo com rotulos distintos."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=10,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {
                        "id": 1,
                        "passos": [
                            {"tipo": "IO_ASYNC", "dispositivo": "disco", "rotulo": "op1"},
                            {"tipo": "IO_ASYNC", "dispositivo": "terminal", "rotulo": "op2"},
                            {"tipo": "CPU", "duracao": 3},
                            {"tipo": "AWAIT", "rotulo": "op1"},
                            {"tipo": "AWAIT", "rotulo": "op2"}
                        ]
                    }
                ]
            }
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        # op1 (disco): 0-10
        # op2 (terminal): 0-5
        # CPU: 0-3
        # AWAIT op1: bloqueia em 3, desbloqueia em 10
        # AWAIT op2: passa imediatamente em 10 (ja completa)
        # tempo_total = 10
        self.assertEqual(metricas.tempo_total, 10)

    def test_log_determinisitico_ordem(self):
        """Log eh determinisitico para carga identica."""
        config = Configuracao(
            politica="fcfs",
            troca_contexto=0,
            tempo_disco=5,
            tempo_terminal=5
        )
        config.validar()

        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {"id": 1, "passos": [{"tipo": "IO", "dispositivo": "disco", "tamanho": 1}]}
                ]
            }
        ])

        sistema = Sistema(config, carga)
        sistema.executar()
        repeticao = Sistema(config, carga)
        repeticao.executar()

        log_texto = "\n".join(sistema.simulacao.log.linhas())

        # Verifica orden de eventos: CHEGADA, ADMISSAO, DESPACHO, IO_INICIO, BLOQUEIO,
        # (IO acontece), DESBLOQUEIO, INTERRUPCAO, IO_FIM, FINALIZACAO
        self.assertIn("CHEGADA", log_texto)
        self.assertIn("ADMISSAO", log_texto)
        self.assertIn("DESPACHO", log_texto)
        self.assertIn("IO_INICIO", log_texto)
        self.assertIn("BLOQUEIO", log_texto)
        self.assertIn("DESBLOQUEIO", log_texto)
        self.assertIn("IO_FIM", log_texto)
        self.assertIn("INTERRUPCAO", log_texto)
        self.assertIn("FINALIZACAO", log_texto)
        linhas = sistema.simulacao.log.linhas()
        fim = next(i for i, linha in enumerate(linhas) if "IO_FIM" in linha)
        interrupcao = next(i for i, linha in enumerate(linhas) if "INTERRUPCAO" in linha)
        desbloqueio = next(i for i, linha in enumerate(linhas) if "DESBLOQUEIO" in linha)
        self.assertLess(fim, interrupcao)
        self.assertLess(interrupcao, desbloqueio)
        self.assertEqual(
            sistema.simulacao.log.linhas(),
            repeticao.simulacao.log.linhas()
        )


if __name__ == "__main__":
    unittest.main()
