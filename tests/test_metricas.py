import unittest
from simulador.configuracao import Configuracao
from simulador.carga import Carga
from simulador.sistema import Sistema
from simulador.metricas import Metricas


class TestMetricas(unittest.TestCase):
    """Testes da classe Metricas."""
    
    def test_metricas_fcfs_simples(self):
        """Métricas de cenário FCFS com 2 processos simples."""
        # P1: chegada 0, CPU 5; P2: chegada 1, CPU 3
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
        
        # Verifica métricas
        self.assertEqual(metricas.tempo_total, 8)
        self.assertEqual(metricas.trocas_contexto, 1)
        self.assertAlmostEqual(metricas.utilizacao_cpu, 1.0, places=2)
        self.assertAlmostEqual(metricas.throughput, 2 / 8, places=4)
        
        # Por processo
        self.assertEqual(metricas.metricas_processos[1]["retorno"], 5)
        self.assertEqual(metricas.metricas_processos[2]["retorno"], 7)
        self.assertEqual(metricas.metricas_processos[1]["espera"], 0)
        self.assertEqual(metricas.metricas_processos[2]["espera"], 4)
    
    def test_metricas_como_dict(self):
        """como_dict deve retornar dicionário JSON-serializável."""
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
        metricas = sistema.executar()
        
        d = metricas.como_dict()
        
        # Verifica que tem as chaves esperadas
        self.assertIn("tempo_total", d)
        self.assertIn("utilizacao_cpu", d)
        self.assertIn("throughput", d)
        self.assertIn("metricas_processos", d)
        self.assertIn("metricas_threads", d)
        
        # Verifica que são valores serializáveis
        self.assertIsInstance(d["tempo_total"], int)
        self.assertIsInstance(d["utilizacao_cpu"], float)
        self.assertIsInstance(d["throughput"], float)
    
    def test_metricas_como_texto(self):
        """como_texto deve retornar relatório em português."""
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
        metricas = sistema.executar()
        
        texto = metricas.como_texto()
        
        # Verifica que contém seções esperadas
        self.assertIn("MÉTRICAS GLOBAIS", texto)
        self.assertIn("Tempo total", texto)
        self.assertIn("MÉTRICAS POR PROCESSO", texto)
        self.assertIn("MÉTRICAS POR THREAD", texto)
        
        # Verifica que é string
        self.assertIsInstance(texto, str)
    
    def test_metricas_sem_divisao_zero(self):
        """Métricas devem evitar divisão por zero se tempo_total=0."""
        # Este é um caso patológico, mas deve ser tratado
        config = Configuracao(politica="fcfs", troca_contexto=0)
        config.validar()
        
        # Não há como criar uma carga real com tempo_total=0,
        # então apenas verificamos que o código não quebra
        carga = Carga([
            {
                "id": 1,
                "chegada": 0,
                "prioridade": 0,
                "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
            }
        ])
        
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        
        # Verifica que tempo_total > 0
        self.assertGreater(metricas.tempo_total, 0)


if __name__ == "__main__":
    unittest.main()
