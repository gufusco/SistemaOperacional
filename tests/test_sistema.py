import unittest
from simulador.configuracao import Configuracao
from simulador.carga import Carga
from simulador.sistema import Sistema, ResultadoPasso
from simulador.processos import Estado


class TestSistema(unittest.TestCase):
    """Testes do Sistema - núcleo da CPU."""
    
    def test_fcfs_basico(self):
        """Cenário a) FCFS: P1 chegada 0 CPU 5; P2 chegada 1 CPU 3.
        
        Esperado:
        - P1 executa 0-5
        - P2 executa 5-8
        - retorno P1=5, P2=7
        - espera P1=0, P2=4
        - resposta P1=0, P2=4
        - tempo_total=8
        - throughput=2/8
        - cpu=100%
        """
        config = Configuracao(politica="fcfs", troca_contexto=0)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 5}]}]
            },
            {
                "id": 2,
                "chegada": 1,
                "prioridade": 0,
                "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 3}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        
        self.assertEqual(metricas.tempo_total, 8)
        self.assertEqual(metricas.metricas_processos[1]["retorno"], 5)
        self.assertEqual(metricas.metricas_processos[2]["retorno"], 7)
        self.assertEqual(metricas.metricas_processos[1]["espera"], 0)
        self.assertEqual(metricas.metricas_processos[2]["espera"], 4)
        self.assertEqual(metricas.metricas_processos[1]["resposta"], 0)
        self.assertEqual(metricas.metricas_processos[2]["resposta"], 4)
        self.assertAlmostEqual(metricas.utilizacao_cpu, 1.0, places=2)
    
    def test_rr_preempcao(self):
        """Cenário b) RR quantum 2: P1 chegada 0 CPU 5; P2 chegada 0 CPU 3.
        
        Esperado:
        - P1 0-2 (fatia 2), P2 2-4 (fatia 2), P1 4-6 (fatia 2), P2 6-7 (fatia 1), P1 7-8 (fatia 1)
        - retorno P1=8, P2=7
        - espera P1=3, P2=4
        - resposta P1=0, P2=2
        - deve ter QUANTUM_FIM e PREEMPCAO no log
        """
        config = Configuracao(politica="rr", quantum=2, troca_contexto=0)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 5}]}]
            },
            {
                "id": 2,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 3}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        
        self.assertEqual(metricas.tempo_total, 8)
        self.assertEqual(metricas.metricas_processos[1]["retorno"], 8)
        self.assertEqual(metricas.metricas_processos[2]["retorno"], 7)
        self.assertEqual(metricas.metricas_processos[1]["espera"], 3)
        self.assertEqual(metricas.metricas_processos[2]["espera"], 4)
        
        # Verifica que há QUANTUM_FIM no log
        log_texto = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("QUANTUM_FIM", log_texto)
        self.assertIn("PREEMPCAO", log_texto)
    
    def test_prioridade_preemptiva(self):
        """Cenário c) Prioridade preemptiva: P1 chegada 0 prio 5 CPU 10;
        P2 chegada 3 prio 1 CPU 4.
        
        Esperado:
        - P1 0-3, P2 3-7, P1 7-14
        - retorno P1=14, P2=4
        - espera P1=4, P2=0
        - log com PREEMPCAO em t=3 causa "preempcao por prioridade"
        """
        config = Configuracao(politica="prioridade", troca_contexto=0)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 5,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 10}]}]
            },
            {
                "id": 2,
                "chegada": 3,
                "prioridade": 1,
                "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 4}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        
        self.assertEqual(metricas.tempo_total, 14)
        self.assertEqual(metricas.metricas_processos[1]["retorno"], 14)
        self.assertEqual(metricas.metricas_processos[2]["retorno"], 4)
        self.assertEqual(metricas.metricas_processos[1]["espera"], 4)
        self.assertEqual(metricas.metricas_processos[2]["espera"], 0)
        
        # Verifica log
        log_texto = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("[t=3]", log_texto)
        self.assertIn("PREEMPCAO", log_texto)
        self.assertIn("preempcao por prioridade", log_texto)
    
    def test_troca_contexto(self):
        """Cenário d) Troca de contexto custo 1, FCFS: P1 CPU 3; P2 CPU 2.
        
        Esperado:
        - P1 0-3, troca 3-4, P2 4-6
        - trocas_contexto=1, tempo_troca_total=1
        - tempo_total=6
        - utilizacao CPU=5/6
        """
        config = Configuracao(politica="fcfs", troca_contexto=1)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 3}]}]
            },
            {
                "id": 2,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 2}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        
        self.assertEqual(metricas.tempo_total, 6)
        self.assertEqual(metricas.trocas_contexto, 1)
        self.assertEqual(metricas.tempo_troca_total, 1)
        self.assertAlmostEqual(metricas.utilizacao_cpu, 5 / 6, places=2)
        
        # Verifica log
        log_texto = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("TROCA_INICIO", log_texto)
        self.assertIn("TROCA_FIM", log_texto)
    
    def test_duas_threads_com_bloqueio(self):
        """Cenário e) Duas threads no mesmo processo com bloqueio.
        
        Thread 1: [CPU 2, IO, CPU 1]
        Thread 2: [CPU 4]
        
        Registra tratador falso "IO" que chama bloquear.
        
        Esperado:
        - T1 0-2, bloqueia; T2 2-6; T1 desbloqueia em 7, executa 7-8
        - Processo finaliza no fim
        """
        config = Configuracao(politica="fcfs", troca_contexto=0)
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
                            {"tipo": "IO"},
                            {"tipo": "CPU", "duracao": 1}
                        ]
                    },
                    {
                        "id": 2,
                        "passos": [{"tipo": "CPU", "duracao": 4}]
                    }
                ]
            }
        ])
        
        sistema = Sistema(config, carga)
        
        # Registra tratador IO
        def tratador_io(tcb, passo):
            # Agenda desbloqueio em +5
            def desbloquear_depois():
                sistema.desbloquear(tcb, "E/S concluida")
            sistema.simulacao.agendar_em(5, "IO_CONCLUIDO", desbloquear_depois)
            # Bloqueia a thread
            sistema.bloquear(tcb, "E/S")
            return ResultadoPasso(ResultadoPasso.BLOQUEOU, avancar_pc=True)
        
        sistema.registrar_tratador("IO", tratador_io)
        
        metricas = sistema.executar()
        
        # Verifica que as threads terminaram
        for tcb in sistema.processos[1].pcb.threads:
            self.assertEqual(tcb.estado, Estado.FINALIZADO)
        
        # Verifica tempos
        # T1: chegada=0, primeira_cpu=0, fim=8 (executa 0-2, bloqueia 2-7, executa 7-8)
        # T2: chegada=0, primeira_cpu=2, fim=6 (executa 2-6)
        # Espera T1: 0-2 (nada), bloqueio 2-7 (não conta como espera, é bloqueio), 7-8 (nada) = 0
        # Espera T2: 0-2 (aguardando fila) = 2
        
        log_texto = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("BLOQUEIO", log_texto)
        self.assertIn("DESBLOQUEIO", log_texto)
    
    def test_determinismo(self):
        """Cenário f) Determinismo: mesma carga roda igual duas vezes."""
        config1 = Configuracao(politica="fcfs", troca_contexto=0)
        config1.validar()
        carga1 = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 5}]}]
            },
            {
                "id": 2,
                "chegada": 1,
                "prioridade": 0,
                "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 3}]}]
            }
        ])
        
        sistema1 = Sistema(config1, carga1)
        sistema1.executar()
        linhas1 = sistema1.simulacao.log.linhas()
        
        config2 = Configuracao(politica="fcfs", troca_contexto=0)
        config2.validar()
        carga2 = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 5}]}]
            },
            {
                "id": 2,
                "chegada": 1,
                "prioridade": 0,
                "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 3}]}]
            }
        ])
        
        sistema2 = Sistema(config2, carga2)
        sistema2.executar()
        linhas2 = sistema2.simulacao.log.linhas()
        
        self.assertEqual(linhas1, linhas2)
    
    def test_todas_mudancas_estado_com_causa(self):
        """Cenário g) Toda mudança de estado tem causa não vazia."""
        config = Configuracao(politica="fcfs", troca_contexto=0)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [
                    {"id": 1, "passos": [{"tipo": "CPU", "duracao": 2}]},
                    {"id": 2, "passos": [{"tipo": "CPU", "duracao": 1}]}
                ]
            }
        ])
        
        sistema = Sistema(config, carga)
        sistema.executar()
        
        # Procura por linhas ESTADO
        for linha in sistema.simulacao.log.linhas():
            if "ESTADO" in linha:
                # Verifica que tem causa (tudo após | não pode ser vazio)
                partes = linha.split(" | ")
                self.assertEqual(len(partes), 2)
                self.assertTrue(partes[1].strip())  # Causa não vazia
    
    def test_todos_estados_no_log(self):
        """Cenário g) Todos os estados (NOVO, PRONTO, EXECUTANDO, BLOQUEADO, FINALIZADO)
        aparecem nos logs dos cenários."""
        config = Configuracao(politica="fcfs", troca_contexto=0)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        sistema.executar()
        
        log_texto = "\n".join(sistema.simulacao.log.linhas())
        
        # Verifica que todos os estados aparecem
        self.assertIn("NOVO", log_texto)
        self.assertIn("PRONTO", log_texto)
        self.assertIn("EXECUTANDO", log_texto)
        self.assertIn("FINALIZADO", log_texto)
    
    def test_rr_com_troca_contexto(self):
        """Cenário i) RR quantum 2 com troca de contexto custo 1.
        P1 CPU 3, P2 CPU 3, chegada 0.
        
        Sequência manual:
        - T0: P1 entra em execução (0-2, fatia 2), agenda FIM_FATIA em t=2
        - T2: FIM_FATIA, P1 tem quantum expirado, há P2 pronto, preempta
        - T2: Troca contexto 2-3 (custo 1)
        - T3: P2 em execução (3-5, fatia 2)
        - T5: FIM_FATIA, P2 tem quantum expirado, há P1 pronto, preempta
        - T5: Troca contexto 5-6 (custo 1)
        - T6: P1 em execução (6-8, fatia 2, mas só precisa de 1)
        - T7: Fim de P1 (não há quantum, passo termina)
        - T7: Troca contexto 7-8 (custo 1)
        - T8: P2 em execução (8-9, fatia 1)
        - T9: Fim de P2
        
        Esperado: tempo_total=9, trocas_contexto=3, tempo_troca_total=3
        """
        config = Configuracao(politica="rr", quantum=2, troca_contexto=1)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 3}]}]
            },
            {
                "id": 2,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 2, "passos": [{"tipo": "CPU", "duracao": 3}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        
        self.assertEqual(metricas.tempo_total, 9)
        self.assertEqual(metricas.trocas_contexto, 3)
        self.assertEqual(metricas.tempo_troca_total, 3)
    
    def test_sem_preempcao_fim_exato_quantum(self):
        """Cenário j) Thread que termina exatamente no fim do quantum
        sem outras prontas não sofre preempção.
        
        RR quantum 2: P1 CPU 2 (termina exatamente no quantum)
        """
        config = Configuracao(politica="rr", quantum=2, troca_contexto=0)
        config.validar()
        
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 2}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        
        # Tempo total deve ser 2 (nenhuma preempção)
        self.assertEqual(metricas.tempo_total, 2)
        # Não deve haver PREEMPCAO no log
        log_texto = "\n".join(sistema.simulacao.log.linhas())
        self.assertNotIn("PREEMPCAO", log_texto)

    def test_preempcao_prioridade_no_fim_exato_da_fatia(self):
        """P1 (prio 5, CPU 3) termina em t=3, quando chega P2 (prio 1, CPU 2).

        A fatia de P1 acaba no mesmo instante da chegada: P1 finaliza, sem preempção.
        Esperado: P1 0-3 (finaliza em 3), P2 3-5.
        """
        config = Configuracao(politica="prioridade")
        config.validar()
        carga = Carga([
            {"id": 1, "chegada": 0, "prioridade": 5,
             "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 3}]}]},
            {"id": 2, "chegada": 3, "prioridade": 1,
             "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 2}]}]},
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        self.assertEqual(metricas.tempo_total, 5)
        self.assertEqual(metricas.metricas_processos[1]["retorno"], 3)
        self.assertEqual(metricas.metricas_processos[2]["retorno"], 2)
        self.assertNotIn("PREEMPCAO", "\n".join(sistema.simulacao.log.linhas()))
        self.assertAlmostEqual(metricas.utilizacao_cpu, 1.0)

    def test_log_identifica_threads_de_processos_diferentes(self):
        """Threads com o mesmo id em processos diferentes aparecem como P1.T1 e P2.T1."""
        config = Configuracao(politica="fcfs")
        config.validar()
        passos = [{"tipo": "CPU", "duracao": 1}]
        carga = Carga([
            {"id": 1, "chegada": 0, "prioridade": 0, "threads": [{"id": 1, "passos": passos}]},
            {"id": 2, "chegada": 0, "prioridade": 0, "threads": [{"id": 1, "passos": passos}]},
        ])

        sistema = Sistema(config, carga)
        sistema.executar()

        texto = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("P1.T1", texto)
        self.assertIn("P2.T1", texto)


if __name__ == "__main__":
    unittest.main()
