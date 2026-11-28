import unittest
from simulador.configuracao import Configuracao, ErroConfiguracao


class TestConfiguracao(unittest.TestCase):
    """Testes da classe Configuracao."""
    
    def test_validar_politica_invalida(self):
        """Deve rejeitar política desconhecida."""
        config = Configuracao(politica="invalida")
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("politica deve estar em", str(cm.exception))
    
    def test_validar_rr_sem_quantum(self):
        """RR sem quantum deve falhar."""
        config = Configuracao(politica="rr", quantum=None)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("rr", str(cm.exception))
        self.assertIn("quantum", str(cm.exception))
    
    def test_validar_rr_quantum_invalido(self):
        """RR com quantum inválido deve falhar."""
        config = Configuracao(politica="rr", quantum=0)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("quantum", str(cm.exception))
        self.assertIn(">=", str(cm.exception))
    
    def test_validar_quantum_nao_inteiro(self):
        """Quantum não inteiro deve falhar."""
        config = Configuracao(politica="rr", quantum=2.5)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("quantum", str(cm.exception))
    
    def test_validar_quantum_bool(self):
        """Quantum bool deve falhar (mesmo que True)."""
        config = Configuracao(politica="rr", quantum=True)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("quantum", str(cm.exception))
    
    def test_validar_troca_contexto_negativa(self):
        """Troca negativa deve falhar."""
        config = Configuracao(troca_contexto=-1)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("troca_contexto", str(cm.exception))
    
    def test_validar_tamanho_pagina_zero(self):
        """Tamanho página zero deve falhar."""
        config = Configuracao(tamanho_pagina=0)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("tamanho_pagina", str(cm.exception))
    
    def test_validar_molduras_zero(self):
        """Molduras zero deve falhar."""
        config = Configuracao(molduras=0)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("molduras", str(cm.exception))
    
    def test_validar_tempo_falta_pagina_invalido(self):
        """Tempo falta página < 1 deve falhar."""
        config = Configuracao(tempo_falta_pagina=0)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("tempo_falta_pagina", str(cm.exception))
    
    def test_validar_tempo_disco_invalido(self):
        """Tempo disco < 1 deve falhar."""
        config = Configuracao(tempo_disco=0)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("tempo_disco", str(cm.exception))
    
    def test_validar_tempo_terminal_invalido(self):
        """Tempo terminal < 1 deve falhar."""
        config = Configuracao(tempo_terminal=0)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("tempo_terminal", str(cm.exception))
    
    def test_validar_tipos_bool(self):
        """Bool não deve ser aceito em campos inteiros."""
        config = Configuracao(troca_contexto=False)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("bool", str(cm.exception))
        
        config = Configuracao(tamanho_pagina=True)
        with self.assertRaises(ErroConfiguracao) as cm:
            config.validar()
        self.assertIn("bool", str(cm.exception))
    
    def test_validar_fcfs_valida(self):
        """FCFS com configuração padrão deve passar."""
        config = Configuracao(politica="fcfs")
        config.validar()  # não deve lançar
    
    def test_validar_rr_valida(self):
        """RR com quantum válido deve passar."""
        config = Configuracao(politica="rr", quantum=5)
        config.validar()  # não deve lançar
    
    def test_validar_prioridade_valida(self):
        """Prioridade com config padrão deve passar."""
        config = Configuracao(politica="prioridade")
        config.validar()  # não deve lançar
    
    def test_como_dict_ordem_campos(self):
        """como_dict deve retornar campos na ordem correta."""
        config = Configuracao(
            politica="rr",
            quantum=3,
            troca_contexto=1,
            tamanho_pagina=2048,
            molduras=4,
            tempo_falta_pagina=2,
            tempo_disco=20,
            tempo_terminal=5,
            semente=42
        )
        d = config.como_dict()
        chaves = list(d.keys())
        
        self.assertEqual(chaves[0], "politica")
        self.assertEqual(chaves[1], "quantum")
        self.assertEqual(chaves[2], "troca_contexto")
        self.assertEqual(chaves[3], "tamanho_pagina")
        self.assertEqual(chaves[4], "molduras")
        self.assertEqual(chaves[5], "tempo_falta_pagina")
        self.assertEqual(chaves[6], "tempo_disco")
        self.assertEqual(chaves[7], "tempo_terminal")
        self.assertEqual(chaves[8], "semente")
        
        self.assertEqual(d["politica"], "rr")
        self.assertEqual(d["quantum"], 3)
        self.assertEqual(d["troca_contexto"], 1)
        self.assertEqual(d["semente"], 42)


if __name__ == "__main__":
    unittest.main()
