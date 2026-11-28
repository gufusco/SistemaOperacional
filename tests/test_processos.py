import unittest
from simulador.processos import (
    Estado, TransicaoInvalida, TCB, PCB, Processo
)
from simulador.nucleo import Log, Relogio


class TestEstado(unittest.TestCase):
    """Testa o enum Estado."""
    
    def test_estados_existem(self):
        """Testa que todos os estados existem."""
        self.assertEqual(Estado.NOVO.value, "NOVO")
        self.assertEqual(Estado.PRONTO.value, "PRONTO")
        self.assertEqual(Estado.EXECUTANDO.value, "EXECUTANDO")
        self.assertEqual(Estado.BLOQUEADO.value, "BLOQUEADO")
        self.assertEqual(Estado.FINALIZADO.value, "FINALIZADO")


class TestTCB(unittest.TestCase):
    """Testa a classe TCB."""
    
    def setUp(self):
        """Prepara objetos para os testes."""
        self.log = Log()
        self.clock = 0
        self.pcb = PCB(1, 2, self.clock)
        self.tcb = TCB(1, self.pcb, [])
    
    def test_tcb_criacao(self):
        """Testa criação de TCB."""
        self.assertEqual(self.tcb.id, 1)
        self.assertEqual(self.tcb.estado, Estado.NOVO)
        self.assertEqual(self.tcb.contador_programa, 0)
        self.assertEqual(self.tcb.tempo_espera_total, 0)
        self.assertIsNone(self.tcb.instante_primeira_cpu)
    
    def test_tcb_registradores_iniciais(self):
        """Testa inicialização dos registradores."""
        self.assertIn("R0", self.tcb.registradores)
        self.assertEqual(len(self.tcb.registradores), 4)
    
    def test_mudar_estado_valido_novo_pronto(self):
        """Testa transição válida NOVO -> PRONTO."""
        self.tcb.mudar_estado(Estado.PRONTO, "teste", self.clock, self.log)
        self.assertEqual(self.tcb.estado, Estado.PRONTO)
    
    def test_mudar_estado_valido_pronto_executando(self):
        """Testa transição válida PRONTO -> EXECUTANDO."""
        self.tcb.estado = Estado.PRONTO
        self.tcb.instante_entrou_pronto = 0
        
        self.tcb.mudar_estado(Estado.EXECUTANDO, "executada", 5, self.log)
        self.assertEqual(self.tcb.estado, Estado.EXECUTANDO)
        self.assertEqual(self.tcb.tempo_espera_total, 5)
    
    def test_mudar_estado_valido_executando_pronto(self):
        """Testa transição válida EXECUTANDO -> PRONTO."""
        self.tcb.estado = Estado.EXECUTANDO
        self.tcb.mudar_estado(Estado.PRONTO, "preempcao", self.clock, self.log)
        self.assertEqual(self.tcb.estado, Estado.PRONTO)
    
    def test_mudar_estado_valido_executando_bloqueado(self):
        """Testa transição válida EXECUTANDO -> BLOQUEADO."""
        self.tcb.estado = Estado.EXECUTANDO
        self.tcb.mudar_estado(Estado.BLOQUEADO, "IO", self.clock, self.log)
        self.assertEqual(self.tcb.estado, Estado.BLOQUEADO)
    
    def test_mudar_estado_valido_executando_finalizado(self):
        """Testa transição válida EXECUTANDO -> FINALIZADO."""
        self.tcb.estado = Estado.EXECUTANDO
        self.tcb.mudar_estado(Estado.FINALIZADO, "fim", self.clock, self.log)
        self.assertEqual(self.tcb.estado, Estado.FINALIZADO)
    
    def test_mudar_estado_valido_bloqueado_pronto(self):
        """Testa transição válida BLOQUEADO -> PRONTO."""
        self.tcb.estado = Estado.BLOQUEADO
        self.tcb.mudar_estado(Estado.PRONTO, "IO completo", self.clock, self.log)
        self.assertEqual(self.tcb.estado, Estado.PRONTO)
    
    def test_mudar_estado_inválido(self):
        """Testa transição inválida levanta exceção."""
        self.tcb.estado = Estado.NOVO
        with self.assertRaises(TransicaoInvalida):
            self.tcb.mudar_estado(Estado.EXECUTANDO, "inválido", self.clock, self.log)
    
    def test_mudar_estado_sem_causa_erro(self):
        """Testa que transição sem causa levanta ValueError."""
        self.tcb.estado = Estado.NOVO
        with self.assertRaises(ValueError):
            self.tcb.mudar_estado(Estado.PRONTO, "", self.clock, self.log)
    
    def test_mudar_estado_log_registra(self):
        """Testa que transição registra no log."""
        self.tcb.mudar_estado(Estado.PRONTO, "teste", 10, self.log)
        
        linhas = self.log.linhas()
        self.assertTrue(any("ESTADO" in linha for linha in linhas))
        self.assertTrue(any("NOVO->PRONTO" in linha for linha in linhas))
    
    def test_tempo_espera_acumula(self):
        """Testa que tempo_espera_total acumula."""
        self.tcb.estado = Estado.PRONTO
        self.tcb.instante_entrou_pronto = 0
        
        # Sai de PRONTO em t=5
        self.tcb.mudar_estado(Estado.EXECUTANDO, "executa", 5, self.log)
        self.assertEqual(self.tcb.tempo_espera_total, 5)
        
        # Volta a PRONTO em t=10
        self.tcb.estado = Estado.EXECUTANDO
        self.tcb.mudar_estado(Estado.PRONTO, "preempcao", 10, self.log)
        self.assertEqual(self.tcb.instante_entrou_pronto, 10)
        
        # Sai de PRONTO novamente em t=15
        self.tcb.mudar_estado(Estado.EXECUTANDO, "executa", 15, self.log)
        self.assertEqual(self.tcb.tempo_espera_total, 10)  # 5 + 5


class TestPCB(unittest.TestCase):
    """Testa a classe PCB."""
    
    def setUp(self):
        """Prepara objetos para os testes."""
        self.log = Log()
        self.clock = 0
        self.pcb = PCB(1, 2, self.clock)
    
    def test_pcb_criacao(self):
        """Testa criação de PCB."""
        self.assertEqual(self.pcb.pid, 1)
        self.assertEqual(self.pcb.prioridade, 2)
        self.assertEqual(self.pcb.estado, Estado.NOVO)
        self.assertEqual(len(self.pcb.threads), 0)
        self.assertIsNone(self.pcb.espaco_enderecamento)
    
    def test_pcb_tabela_arquivos_vazia(self):
        """Testa que tabela de arquivos inicia vazia."""
        self.assertEqual(len(self.pcb.tabela_arquivos_abertos), 0)
    
    def test_pcb_mudar_estado_valido(self):
        """Testa mudança de estado do PCB."""
        self.pcb.mudar_estado(Estado.PRONTO, "criação", self.clock, self.log)
        self.assertEqual(self.pcb.estado, Estado.PRONTO)
    
    def test_pcb_mudar_estado_sem_causa_erro(self):
        """Testa que mudança sem causa levanta ValueError."""
        with self.assertRaises(ValueError):
            self.pcb.mudar_estado(Estado.PRONTO, "", self.clock, self.log)


class TestProcesso(unittest.TestCase):
    """Testa a classe Processo."""
    
    def setUp(self):
        """Prepara objetos para os testes."""
        self.log = Log()
        self.clock = 0
    
    def test_processo_uma_thread(self):
        """Testa criação de processo com uma thread."""
        threads_config = [
            {"id": 1, "passos": [{"tipo": "CPU", "duracao": 5}]}
        ]
        
        processo = Processo(1, 0, 2, threads_config, self.clock, self.log)
        
        self.assertEqual(processo.pcb.pid, 1)
        self.assertEqual(processo.pcb.prioridade, 2)
        self.assertEqual(len(processo.pcb.threads), 1)
        self.assertEqual(processo.pcb.threads[0].id, 1)
        self.assertEqual(processo.pcb.threads[0].estado, Estado.NOVO)

    def test_admissao_move_processo_e_threads_para_pronto(self):
        """Admissão leva PCB e TCBs de NOVO para PRONTO, com log."""
        processo = Processo(1, 0, 2, [{"id": 1, "passos": []}, {"id": 2, "passos": []}],
                            self.clock, self.log)
        processo.admitir(3, self.log)

        self.assertEqual(processo.pcb.estado, Estado.PRONTO)
        self.assertTrue(all(t.estado == Estado.PRONTO for t in processo.pcb.threads))
        self.assertEqual(len([l for l in self.log.linhas() if "admissao" in l]), 3)
        """Testa criação de processo com duas threads."""
        threads_config = [
            {"id": 1, "passos": []},
            {"id": 2, "passos": []}
        ]
        
        processo = Processo(1, 0, 2, threads_config, self.clock, self.log)
        
        self.assertEqual(len(processo.pcb.threads), 2)
        self.assertEqual(processo.pcb.threads[0].id, 1)
        self.assertEqual(processo.pcb.threads[1].id, 2)
    
    def test_processo_thread_herda_chegada(self):
        """Testa que thread herda instante de chegada."""
        threads_config = [{"id": 1, "passos": []}]
        chegada = 5
        
        processo = Processo(1, chegada, 2, threads_config, self.clock, self.log)
        
        self.assertEqual(processo.pcb.threads[0].instante_chegada, chegada)
    
    def test_todas_threads_finalizadas_false(self):
        """Testa que todas_threads_finalizadas retorna False se ainda há PRONTO."""
        threads_config = [{"id": 1, "passos": []}]
        processo = Processo(1, 0, 2, threads_config, self.clock, self.log)
        
        self.assertFalse(processo.todas_threads_finalizadas())
    
    def test_todas_threads_finalizadas_true(self):
        """Testa que todas_threads_finalizadas retorna True se todas finalizam."""
        threads_config = [
            {"id": 1, "passos": []},
            {"id": 2, "passos": []}
        ]
        processo = Processo(1, 0, 2, threads_config, self.clock, self.log)
        
        # Marca ambas como FINALIZADO
        processo.pcb.threads[0].estado = Estado.FINALIZADO
        processo.pcb.threads[1].estado = Estado.FINALIZADO
        
        self.assertTrue(processo.todas_threads_finalizadas())
    
    def _processo_em_execucao(self, quantidade_threads):
        """Cria um processo admitido cuja primeira thread está executando."""
        config = [{"id": i, "passos": []} for i in range(1, quantidade_threads + 1)]
        processo = Processo(1, 0, 2, config, self.clock, self.log)
        processo.admitir(0, self.log)
        processo.pcb.threads[0].mudar_estado(Estado.EXECUTANDO, "despacho", 0, self.log)
        processo.sincronizar_estado_pcb(0, self.log)
        return processo

    def test_encerrar_processo(self):
        """Processo com uma thread encerra quando ela finaliza."""
        processo = self._processo_em_execucao(1)
        processo.pcb.threads[0].mudar_estado(Estado.FINALIZADO, "fim dos passos", 5, self.log)

        processo.encerrar(5, self.log)

        self.assertEqual(processo.pcb.estado, Estado.FINALIZADO)

    def test_encerrar_so_quando_todas_finalizadas(self):
        """Com uma thread ainda ativa, o processo não encerra."""
        processo = self._processo_em_execucao(2)
        processo.pcb.threads[0].mudar_estado(Estado.FINALIZADO, "fim dos passos", 5, self.log)

        processo.encerrar(5, self.log)

        self.assertNotEqual(processo.pcb.estado, Estado.FINALIZADO)

    def test_processo_multiplas_threads_todas_finalizadas(self):
        """Processo com 3 threads só encerra após a última finalizar."""
        processo = self._processo_em_execucao(3)
        threads = processo.pcb.threads
        threads[0].mudar_estado(Estado.FINALIZADO, "fim", 4, self.log)
        for t in threads[1:]:
            t.mudar_estado(Estado.EXECUTANDO, "despacho", 4, self.log)
            t.mudar_estado(Estado.FINALIZADO, "fim", 6, self.log)

        self.assertTrue(processo.todas_threads_finalizadas())
        processo.encerrar(10, self.log)
        self.assertEqual(processo.pcb.estado, Estado.FINALIZADO)

    def test_sincronizar_estado_pcb_bloqueado(self):
        """PCB fica BLOQUEADO quando a única thread bloqueia."""
        processo = self._processo_em_execucao(1)
        processo.pcb.threads[0].mudar_estado(Estado.BLOQUEADO, "E/S", 2, self.log)
        processo.sincronizar_estado_pcb(2, self.log)

        self.assertEqual(processo.pcb.estado, Estado.BLOQUEADO)


if __name__ == '__main__':
    unittest.main()
