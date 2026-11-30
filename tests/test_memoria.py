import unittest

from simulador.carga import Carga
from simulador.configuracao import Configuracao
from simulador.sistema import Sistema


def executar(passos, **configuracao):
    config = Configuracao(**configuracao)
    config.validar()
    carga = Carga([{
        "id": 1, "chegada": 0, "prioridade": 0,
        "threads": [{"id": 1, "passos": passos}],
    }])
    sistema = Sistema(config, carga)
    return sistema, sistema.executar()


class TestMemoriaPaginada(unittest.TestCase):
    def test_referencia_e_retry_contam_uma_falta(self):
        sistema, metricas = executar(
            [{"tipo": "MEM", "endereco": 0}, {"tipo": "MEM", "endereco": 0}],
            tamanho_pagina=4, molduras=1, tempo_falta_pagina=5,
        )
        self.assertEqual(metricas.referencias_totais, 2)
        self.assertEqual(metricas.faltas_pagina, 1)
        self.assertEqual(metricas.taxa_faltas, 0.5)
        self.assertEqual(sistema.simulacao.relogio.agora, 7)

    def test_endereco_calcula_pagina_e_deslocamento(self):
        sistema, metricas = executar(
            [{"tipo": "MEM", "endereco": 7}, {"tipo": "MEM", "endereco": 10}],
            tamanho_pagina=4, molduras=2, tempo_falta_pagina=2,
        )
        self.assertEqual(metricas.faltas_pagina, 2)
        log = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("PAGINA_CARREGADA processo=1 pagina=1 quadro=0", log)
        self.assertIn("PAGINA_CARREGADA processo=1 pagina=2 quadro=1", log)

    def test_fifo_substitui_na_ordem_de_carga(self):
        sistema, metricas = executar(
            [{"tipo": "MEM", "endereco": 0}, {"tipo": "MEM", "endereco": 4},
             {"tipo": "MEM", "endereco": 0}],
            tamanho_pagina=4, molduras=1, tempo_falta_pagina=1,
        )
        self.assertEqual(metricas.faltas_pagina, 3)
        substituicoes = [l for l in sistema.simulacao.log.linhas() if "PAGINA_SUBSTITUIDA" in l]
        self.assertEqual(len(substituicoes), 2)
        self.assertIn("antiga=P1:0 nova=P1:1", substituicoes[0])
        self.assertIn("antiga=P1:1 nova=P1:0", substituicoes[1])

    def test_duas_threads_compartilham_carga_pendente(self):
        config = Configuracao(politica="rr", quantum=1, tamanho_pagina=4,
                              molduras=1, tempo_falta_pagina=3)
        config.validar()
        carga = Carga([{"id": 1, "chegada": 0, "prioridade": 0, "threads": [
            {"id": 1, "passos": [{"tipo": "MEM", "endereco": 0}]},
            {"id": 2, "passos": [{"tipo": "MEM", "endereco": 0}]},
        ]}])
        sistema = Sistema(config, carga)
        metricas = sistema.executar()
        self.assertEqual(metricas.referencias_totais, 2)
        self.assertEqual(metricas.faltas_pagina, 2)
        self.assertEqual(metricas.taxa_faltas, 1.0)
        self.assertEqual(sum("PAGINA_CARREGADA" in l for l in sistema.simulacao.log.linhas()), 1)
        self.assertEqual(sum("FALTA_PAGINA" in l for l in sistema.simulacao.log.linhas()), 2)

    def test_enderecos_iguais_de_processos_diferentes_sao_papeados_separadamente(self):
        config = Configuracao(tamanho_pagina=4, molduras=2, tempo_falta_pagina=1)
        config.validar()
        carga = Carga([
            {"id": pid, "chegada": 0, "prioridade": 0,
             "threads": [{"id": 1, "passos": [{"tipo": "MEM", "endereco": 0}]}]}
            for pid in (1, 2)
        ])

        sistema = Sistema(config, carga)
        metricas = sistema.executar()

        self.assertEqual(metricas.referencias_totais, 2)
        self.assertEqual(metricas.faltas_pagina, 2)
        log = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("PAGINA_CARREGADA processo=1 pagina=0 quadro=0", log)
        self.assertIn("PAGINA_CARREGADA processo=2 pagina=0 quadro=1", log)

    def test_execucoes_identicas_geram_logs_identicos(self):
        passos = [{"tipo": "MEM", "endereco": endereco} for endereco in (0, 4, 8, 0)]
        primeira, _ = executar(passos, tamanho_pagina=4, molduras=2,
                               tempo_falta_pagina=2)
        segunda, _ = executar(passos, tamanho_pagina=4, molduras=2,
                              tempo_falta_pagina=2)

        self.assertEqual(primeira.simulacao.log.linhas(), segunda.simulacao.log.linhas())


if __name__ == "__main__":
    unittest.main()