import unittest
from simulador.nucleo import Evento, FilaEventos, Relogio, Log, Simulacao


class TestEvento(unittest.TestCase):
    """Testa a classe Evento."""
    
    def test_evento_criacao(self):
        """Testa criação de um evento."""
        acao = lambda: None
        evento = Evento(tempo=10, tipo="CPU", acao=acao, descricao="teste")
        self.assertEqual(evento.tempo, 10)
        self.assertEqual(evento.tipo, "CPU")
        self.assertEqual(evento.acao, acao)
        self.assertEqual(evento.descricao, "teste")
        self.assertFalse(evento.cancelado)
    
    def test_evento_ordenacao_por_tempo(self):
        """Testa que eventos são ordenados por tempo."""
        e1 = Evento(10, "CPU", lambda: None)
        e2 = Evento(5, "IO", lambda: None)
        e3 = Evento(10, "MEM", lambda: None)
        
        self.assertFalse(e1 < e2)
        self.assertTrue(e2 < e1)
    
    def test_evento_ordenacao_mesmo_tempo_prioridade(self):
        """Testa que mesmo tempo ordena por prioridade."""
        e1 = Evento(10, "CPU", lambda: None, prioridade=1)
        e2 = Evento(10, "IO", lambda: None, prioridade=0)
        
        self.assertTrue(e2 < e1)  # e2 (prio 0) deve vir antes de e1 (prio 1)
        self.assertFalse(e1 < e2)
    
    def test_evento_ordenacao_mesmo_tempo_prio_ordem_criacao(self):
        """Testa desempate por ordem de criação."""
        e1 = Evento(10, "CPU", lambda: None, prioridade=0, ordem=0)
        e2 = Evento(10, "IO", lambda: None, prioridade=0, ordem=1)
        self.assertFalse(e2 < e1)


class TestFilaEventos(unittest.TestCase):
    """Testa a classe FilaEventos."""
    
    def test_fila_vazia(self):
        """Testa fila vazia no início."""
        fila = FilaEventos()
        self.assertTrue(fila.vazia())
        self.assertEqual(len(fila), 0)
    
    def test_agendar_evento(self):
        """Testa agendamento de evento."""
        fila = FilaEventos()
        evento = fila.agendar(10, "CPU", lambda: None, "teste")
        
        self.assertFalse(fila.vazia())
        self.assertEqual(len(fila), 1)
        self.assertIsInstance(evento, Evento)
    
    def test_proximo_evento_ordem_tempo(self):
        """Testa que proximo() retorna eventos em ordem de tempo."""
        fila = FilaEventos()
        fila.agendar(10, "CPU", lambda: None)
        fila.agendar(5, "IO", lambda: None)
        fila.agendar(15, "MEM", lambda: None)
        
        e1 = fila.proximo()
        self.assertEqual(e1.tempo, 5)
        
        e2 = fila.proximo()
        self.assertEqual(e2.tempo, 10)
        
        e3 = fila.proximo()
        self.assertEqual(e3.tempo, 15)
    
    def test_cancelar_evento(self):
        """Testa cancelamento de evento."""
        fila = FilaEventos()
        e1 = fila.agendar(10, "CPU", lambda: None)
        e2 = fila.agendar(20, "IO", lambda: None)
        
        fila.cancelar(e1)
        
        evento = fila.proximo()
        self.assertEqual(evento.tempo, 20)
        self.assertFalse(evento.cancelado)
    
    def test_cancelar_ignorado_em_proximo(self):
        """Testa que eventos cancelados são ignorados em proximo()."""
        fila = FilaEventos()
        e1 = fila.agendar(5, "CPU", lambda: None)
        e2 = fila.agendar(5, "IO", lambda: None)
        e3 = fila.agendar(5, "MEM", lambda: None)
        
        fila.cancelar(e1)
        fila.cancelar(e3)
        
        evento = fila.proximo()
        self.assertEqual(evento.id, e2.id)


class TestRelogio(unittest.TestCase):
    """Testa a classe Relogio."""
    
    def test_relogio_inicial(self):
        """Testa relógio inicia em 0."""
        relogio = Relogio()
        self.assertEqual(relogio.agora, 0)
    
    def test_avancar_para_frente(self):
        """Testa avanço do relógio para frente."""
        relogio = Relogio()
        relogio.avancar_para(10)
        self.assertEqual(relogio.agora, 10)
    
    def test_avancar_mesmo_tempo(self):
        """Testa avanço para o mesmo tempo (permitido)."""
        relogio = Relogio()
        relogio.avancar_para(10)
        relogio.avancar_para(10)
        self.assertEqual(relogio.agora, 10)
    
    def test_avancar_para_tras_erro(self):
        """Testa que avanço para trás lança ValueError."""
        relogio = Relogio()
        relogio.avancar_para(10)
        
        with self.assertRaises(ValueError):
            relogio.avancar_para(5)


class TestLog(unittest.TestCase):
    """Testa a classe Log."""
    
    def test_log_registrar_linha(self):
        """Testa registro de uma linha no log."""
        log = Log()
        log.registrar(10, "CPU", "thread=1", "execução")
        
        linhas = log.linhas()
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0], "[t=10] CPU thread=1 | execução")
    
    def test_log_registrar_sem_descricao(self):
        """Testa registro sem descrição."""
        log = Log()
        log.registrar(5, "IO", "dispositivo=disco")
        
        linhas = log.linhas()
        self.assertEqual(linhas[0], "[t=5] IO dispositivo=disco")
    
    def test_log_config_bloco(self):
        """Testa registro de bloco CONFIG."""
        log = Log()
        config = {"quantum": "10", "politica": "RR"}
        log.registrar_config(config)
        
        linhas = log.linhas()
        self.assertEqual(len(linhas), 2)
        self.assertEqual(linhas[0], "CONFIG quantum=10")
        self.assertEqual(linhas[1], "CONFIG politica=RR")
    
    def test_log_config_depois_registrar(self):
        """Testa que CONFIG fica no início mesmo se chamado depois."""
        log = Log()
        log.registrar(0, "INICIO", "sim")
        
        config = {"quantum": "10"}
        log.registrar_config(config)
        
        linhas = log.linhas()
        # CONFIG fica no início porque linhas() concatena config primeiro
        self.assertEqual(linhas[0], "CONFIG quantum=10")
        self.assertEqual(linhas[1], "[t=0] INICIO sim")


class TestSimulacao(unittest.TestCase):
    """Testa a classe Simulacao."""
    
    def test_simulacao_criacao(self):
        """Testa criação de simulacao."""
        sim = Simulacao()
        self.assertEqual(sim.relogio.agora, 0)
        self.assertTrue(sim.fila_eventos.vazia())
    
    def test_agendar_em_delta(self):
        """Testa agendamento relativo."""
        sim = Simulacao()
        sim.relogio.avancar_para(5)
        
        evento = sim.agendar_em(3, "CPU", lambda: None)
        self.assertEqual(evento.tempo, 8)
    
    def test_agendar_em_instante(self):
        """Testa agendamento absoluto."""
        sim = Simulacao()
        evento = sim.agendar_em_instante(15, "CPU", lambda: None)
        self.assertEqual(evento.tempo, 15)
    
    def test_executar_eventos(self):
        """Testa execução de eventos."""
        sim = Simulacao()
        contador = [0]
        
        def acao():
            contador[0] += 1
        
        sim.agendar_em_instante(0, "CPU", acao)
        sim.agendar_em_instante(5, "IO", acao)
        sim.agendar_em_instante(10, "MEM", acao)
        
        sim.executar()
        
        self.assertEqual(contador[0], 3)
        self.assertEqual(sim.relogio.agora, 10)
    
    def test_executar_com_limite(self):
        """Testa execução com limite de eventos."""
        sim = Simulacao()
        contador = [0]
        
        def acao():
            contador[0] += 1
        
        sim.agendar_em_instante(0, "CPU", acao)
        sim.agendar_em_instante(5, "IO", acao)
        sim.agendar_em_instante(10, "MEM", acao)
        
        sim.executar(limite=2)
        
        self.assertEqual(contador[0], 2)
    
    def test_executar_seguranca_limite_eventos(self):
        """Testa aborto por limite de segurança."""
        sim = Simulacao(limite_seguranca=1000)

        def acao():
            sim.agendar_em(1, "CPU", acao)
        
        sim.agendar_em_instante(0, "CPU", acao)
        
        with self.assertRaises(ValueError) as ctx:
            sim.executar()
        
        self.assertIn("Limite de segurança", str(ctx.exception))


class TestEventoOrdenacao(unittest.TestCase):
    """Testes de ordenação complexa de eventos."""
    
    def test_ordenacao_tempo_criacao(self):
        """Eventos no mesmo instante saem da fila na ordem de agendamento."""
        fila = FilaEventos()
        e1 = fila.agendar(10, "CPU", lambda: None)
        e2 = fila.agendar(10, "IO", lambda: None)
        e3 = fila.agendar(10, "MEM", lambda: None)

        self.assertEqual([fila.proximo(), fila.proximo(), fila.proximo()], [e1, e2, e3])


if __name__ == '__main__':
    unittest.main()
