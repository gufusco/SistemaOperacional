import unittest
from simulador.escalonamento import (
    PoliticaEscalonamento, PoliticaFCFS, PoliticaRoundRobin,
    PoliticaPrioridade, criar_politica, Escalonador
)
from simulador.processos import Processo, Estado
from simulador.nucleo import Log


class TestPoliticaFCFS(unittest.TestCase):
    """Testa FCFS: ordem FIFO simples."""
    
    def setUp(self):
        self.politica = PoliticaFCFS()
        self.log = Log()
        self.procs = [
            Processo(1, 0, 0, [{"id": 1, "passos": []}], 0, self.log),
            Processo(2, 0, 0, [{"id": 1, "passos": []}], 0, self.log),
            Processo(3, 0, 0, [{"id": 1, "passos": []}], 0, self.log),
        ]
    
    def test_ordem_fcfs(self):
        """Verifica que o primeiro adicionado é o primeiro retirado."""
        tcbs = [p.pcb.threads[0] for p in self.procs]
        
        self.politica.adicionar(tcbs[0], 0)
        self.politica.adicionar(tcbs[1], 1)
        self.politica.adicionar(tcbs[2], 2)
        
        self.assertEqual(self.politica.retirar_proximo(), tcbs[0])
        self.assertEqual(self.politica.retirar_proximo(), tcbs[1])
        self.assertEqual(self.politica.retirar_proximo(), tcbs[2])
        self.assertIsNone(self.politica.retirar_proximo())


class TestPoliticaRoundRobin(unittest.TestCase):
    """Testa Round-Robin com quantum."""
    
    def setUp(self):
        self.politica = PoliticaRoundRobin(10)
        self.log = Log()
        self.procs = [
            Processo(1, 0, 0, [{"id": 1, "passos": []}], 0, self.log),
            Processo(2, 0, 0, [{"id": 1, "passos": []}], 0, self.log),
        ]
    
    def test_ordem_rr_fifo(self):
        """RR mantém ordem FIFO entre adições."""
        tcbs = [p.pcb.threads[0] for p in self.procs]
        
        self.politica.adicionar(tcbs[0], 0)
        self.politica.adicionar(tcbs[1], 1)
        
        self.assertEqual(self.politica.retirar_proximo(), tcbs[0])
        self.assertEqual(self.politica.retirar_proximo(), tcbs[1])
    
    def test_quantum_invalido(self):
        """Levanta ValueError se quantum < 1."""
        with self.assertRaises(ValueError):
            PoliticaRoundRobin(0)
        
        with self.assertRaises(ValueError):
            PoliticaRoundRobin(-1)
    
    def test_quantum_devolve_valor(self):
        """quantum() devolve o valor configurado."""
        self.assertEqual(self.politica.quantum(), 10)


class TestPoliticaPrioridade(unittest.TestCase):
    """Testa prioridade preemptiva."""
    
    def setUp(self):
        self.politica = PoliticaPrioridade()
        self.log = Log()
        self.procs = [
            Processo(1, 0, 2, [{"id": 1, "passos": []}], 0, self.log),
            Processo(2, 0, 1, [{"id": 1, "passos": []}], 0, self.log),
            Processo(3, 0, 3, [{"id": 1, "passos": []}], 0, self.log),
        ]
    
    def test_ordem_por_prioridade(self):
        """Ordem menor = maior prioridade."""
        tcbs = [p.pcb.threads[0] for p in self.procs]
        
        self.politica.adicionar(tcbs[0], 0)  # prioridade 2
        self.politica.adicionar(tcbs[1], 1)  # prioridade 1
        self.politica.adicionar(tcbs[2], 2)  # prioridade 3
        
        # Esperado: 1, 0, 2 (ordem de prioridade: 1, 2, 3)
        self.assertEqual(self.politica.retirar_proximo(), tcbs[1])
        self.assertEqual(self.politica.retirar_proximo(), tcbs[0])
        self.assertEqual(self.politica.retirar_proximo(), tcbs[2])
    
    def test_desempate_por_ordem_entrada(self):
        """Se mesma prioridade, desempata por ordem de entrada."""
        log = Log()
        procs = [
            Processo(1, 0, 1, [{"id": 1, "passos": []}], 0, log),
            Processo(2, 0, 1, [{"id": 1, "passos": []}], 0, log),
        ]
        tcbs = [p.pcb.threads[0] for p in procs]
        
        self.politica.adicionar(tcbs[0], 0)
        self.politica.adicionar(tcbs[1], 1)
        
        self.assertEqual(self.politica.retirar_proximo(), tcbs[0])
        self.assertEqual(self.politica.retirar_proximo(), tcbs[1])
    
    def test_desempate_por_id_thread(self):
        """Terceiro desempate: por id da thread."""
        log = Log()
        procs = [
            Processo(1, 0, 1, [{"id": 2, "passos": []}], 0, log),
            Processo(2, 0, 1, [{"id": 1, "passos": []}], 0, log),
        ]
        tcbs = [p.pcb.threads[0] for p in procs]
        
        self.politica.adicionar(tcbs[0], 0)  # mesmo prioridade, ordem, mas id=2
        self.politica.adicionar(tcbs[1], 0)  # mesmo prioridade, ordem, mas id=1
        
        self.assertEqual(self.politica.retirar_proximo().id, 1)
        self.assertEqual(self.politica.retirar_proximo().id, 2)
    
    def test_preemptiva_por_prioridade(self):
        """Atributo preemptiva_por_prioridade deve ser True."""
        self.assertTrue(self.politica.preemptiva_por_prioridade)
    
    def test_deve_preemptar_prioridade_menor(self):
        """deve_preemptar retorna True se candidato tem prioridade menor."""
        log = Log()
        procs = [
            Processo(1, 0, 2, [{"id": 1, "passos": []}], 0, log),
            Processo(2, 0, 1, [{"id": 1, "passos": []}], 0, log),
        ]
        tcbs = [p.pcb.threads[0] for p in procs]
        
        # candidato tem prioridade 1, em_execucao tem prioridade 2
        # 1 < 2 = True (deve preemptar)
        self.assertTrue(self.politica.deve_preemptar(tcbs[0], tcbs[1]))
    
    def test_nao_deve_preemptar_prioridade_maior_ou_igual(self):
        """deve_preemptar retorna False se candidato não tem prioridade menor."""
        log = Log()
        procs = [
            Processo(1, 0, 1, [{"id": 1, "passos": []}], 0, log),
            Processo(2, 0, 2, [{"id": 1, "passos": []}], 0, log),
        ]
        tcbs = [p.pcb.threads[0] for p in procs]
        
        # candidato tem prioridade 2, em_execucao tem prioridade 1
        # 2 < 1 = False (não deve preemptar)
        self.assertFalse(self.politica.deve_preemptar(tcbs[0], tcbs[1]))


class TestCriarPolitica(unittest.TestCase):
    """Testa fábrica de políticas."""
    
    def test_criar_fcfs(self):
        """Cria política FCFS."""
        politica = criar_politica("fcfs")
        self.assertIsInstance(politica, PoliticaFCFS)
        self.assertEqual(politica.nome, "fcfs")
    
    def test_criar_rr(self):
        """Cria política Round-Robin."""
        politica = criar_politica("rr", quantum=5)
        self.assertIsInstance(politica, PoliticaRoundRobin)
        self.assertEqual(politica.quantum(), 5)
    
    def test_criar_rr_sem_quantum(self):
        """Levanta ValueError se 'rr' sem quantum."""
        with self.assertRaises(ValueError):
            criar_politica("rr")
    
    def test_criar_prioridade(self):
        """Cria política de prioridade."""
        politica = criar_politica("prioridade")
        self.assertIsInstance(politica, PoliticaPrioridade)
    
    def test_criar_nome_invalido(self):
        """Levanta ValueError se nome inválido."""
        with self.assertRaises(ValueError) as ctx:
            criar_politica("xyz")
        self.assertIn("desconhecida", str(ctx.exception))


class TestEscalonador(unittest.TestCase):
    """Testa mecanismo de escalonamento."""
    
    def setUp(self):
        self.log = Log()
        self.politica = PoliticaFCFS()
        self.escalonador = Escalonador(self.politica)
        self.processo = Processo(1, 0, 0, [{"id": 1, "passos": []}], 0, self.log)
    
    def test_tornar_pronto_transiciona_estado(self):
        """tornar_pronto transiciona para PRONTO e adiciona à fila."""
        tcb = self.processo.pcb.threads[0]
        self.assertEqual(tcb.estado, Estado.NOVO)
        
        self.escalonador.tornar_pronto(tcb, 0, self.log, "teste")
        
        self.assertEqual(tcb.estado, Estado.PRONTO)
        self.assertTrue(self.escalonador.ha_prontos())
    
    def test_tornar_pronto_incrementa_ordem(self):
        """Cada tornar_pronto incrementa o contador de ordem."""
        procs = [
            Processo(1, 0, 0, [{"id": 1, "passos": []}], 0, self.log),
            Processo(2, 0, 0, [{"id": 1, "passos": []}], 0, self.log),
        ]
        tcbs = [p.pcb.threads[0] for p in procs]
        
        self.escalonador.tornar_pronto(tcbs[0], 0, self.log, "t1")
        self.escalonador.tornar_pronto(tcbs[1], 1, self.log, "t2")
        
        # Ordem de entrada: 0, 1
        self.assertEqual(self.escalonador.escolher_proximo(), tcbs[0])
        self.assertEqual(self.escalonador.escolher_proximo(), tcbs[1])
    
    def test_tornar_pronto_ja_pronto(self):
        """tornar_pronto com ja_pronto=True não transiciona."""
        tcb = self.processo.pcb.threads[0]
        tcb.estado = Estado.PRONTO
        
        # Não deve lançar exceção de transição inválida
        self.escalonador.tornar_pronto(tcb, 0, self.log, "teste", ja_pronto=True)
        self.assertTrue(self.escalonador.ha_prontos())
    
    def test_escolher_proximo_vazio(self):
        """escolher_proximo retorna None se nenhuma thread pronta."""
        self.assertIsNone(self.escalonador.escolher_proximo())
    
    def test_ha_prontos(self):
        """ha_prontos retorna True/False corretamente."""
        self.assertFalse(self.escalonador.ha_prontos())
        
        tcb = self.processo.pcb.threads[0]
        self.escalonador.tornar_pronto(tcb, 0, self.log, "teste")
        
        self.assertTrue(self.escalonador.ha_prontos())
        self.escalonador.escolher_proximo()
        self.assertFalse(self.escalonador.ha_prontos())
    
    def test_quantum_delegado_a_politica(self):
        """quantum() delega à política."""
        escalonador_rr = Escalonador(PoliticaRoundRobin(7))
        self.assertEqual(escalonador_rr.quantum(), 7)
        
        escalonador_fcfs = Escalonador(PoliticaFCFS())
        self.assertIsNone(escalonador_fcfs.quantum())
    
    def test_deve_preemptar_delegado_a_politica(self):
        """deve_preemptar() delega à política."""
        log = Log()
        procs = [
            Processo(1, 0, 2, [{"id": 1, "passos": []}], 0, log),
            Processo(2, 0, 1, [{"id": 1, "passos": []}], 0, log),
        ]
        tcbs = [p.pcb.threads[0] for p in procs]
        
        escalonador = Escalonador(PoliticaPrioridade())
        
        # Prioridade: 1 < 2, deve preemptar
        self.assertTrue(escalonador.deve_preemptar(tcbs[0], tcbs[1]))
    
    def test_nome_politica(self):
        """nome_politica() devolve nome da política."""
        self.assertEqual(self.escalonador.nome_politica(), "fcfs")
        
        escalonador_rr = Escalonador(PoliticaRoundRobin(5))
        self.assertEqual(escalonador_rr.nome_politica(), "rr")


class TestEscalonadorComPrioridade(unittest.TestCase):
    """Testa escalonador com política de prioridade."""
    
    def test_escalonador_prioridade_ordem_entrada(self):
        """Escalonador com prioridade numera ordem de entrada."""
        log = Log()
        politica = PoliticaPrioridade()
        escalonador = Escalonador(politica)
        
        procs = [
            Processo(1, 0, 1, [{"id": 1, "passos": []}], 0, log),
            Processo(2, 0, 2, [{"id": 1, "passos": []}], 0, log),
            Processo(3, 0, 1, [{"id": 1, "passos": []}], 0, log),
        ]
        tcbs = [p.pcb.threads[0] for p in procs]
        
        # Adicionar em ordem: 0, 1, 2
        escalonador.tornar_pronto(tcbs[0], 0, log, "a")
        escalonador.tornar_pronto(tcbs[1], 1, log, "b")
        escalonador.tornar_pronto(tcbs[2], 2, log, "c")
        
        # Esperado por prioridade: procs[0] e procs[2] (prioridade 1)
        # Desempate: procs[0] chegou antes (ordem 0 < 2)
        self.assertEqual(escalonador.escolher_proximo(), tcbs[0])
        # Depois procs[2]
        self.assertEqual(escalonador.escolher_proximo(), tcbs[2])
        # Depois procs[1]
        self.assertEqual(escalonador.escolher_proximo(), tcbs[1])


if __name__ == '__main__':
    unittest.main()
