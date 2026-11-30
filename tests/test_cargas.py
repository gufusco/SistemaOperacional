"""Integração: as cargas prontas executam por completo e têm o perfil esperado."""
import unittest
from pathlib import Path

from simulador.carga import carregar_carga
from simulador.configuracao import Configuracao
from simulador.sistema import Sistema

CARGAS = Path(__file__).resolve().parent.parent / "cargas"
POLITICAS = ({"politica": "fcfs"}, {"politica": "rr", "quantum": 4},
             {"politica": "prioridade"})


def executar(nome, **configuracao):
    config = Configuracao(troca_contexto=1, **configuracao)
    config.validar()
    sistema = Sistema(config, carregar_carga(CARGAS / f"{nome}.json"))
    return sistema, sistema.executar()


class TestCargasProntas(unittest.TestCase):
    def cada_politica(self, nome, **configuracao):
        for politica in POLITICAS:
            with self.subTest(carga=nome, politica=politica["politica"]):
                yield executar(nome, **politica, **configuracao)

    def test_executam_sem_operacoes_invalidas(self):
        for nome in ("cpu_bound", "io_bound", "mista"):
            for sistema, metricas in self.cada_politica(nome):
                log = sistema.simulacao.log.linhas()
                self.assertFalse([l for l in log if "ARQ_ERRO" in l])
                self.assertEqual(len(metricas.metricas_processos), 6)

    def test_cpu_bound_usa_so_cpu(self):
        for _, metricas in self.cada_politica("cpu_bound"):
            self.assertGreater(metricas.utilizacao_cpu, 0.7)
            self.assertEqual(metricas.utilizacao_dispositivos["disco"], 0)

    def test_io_bound_eh_limitada_por_es(self):
        for _, metricas in self.cada_politica("io_bound"):
            self.assertLess(metricas.utilizacao_cpu, 0.4)
            self.assertGreater(metricas.utilizacao_dispositivos["disco"], 0.8)
            self.assertGreater(metricas.utilizacao_dispositivos["terminal"], 0.4)

    def test_mista_exercita_todos_os_subsistemas(self):
        for sistema, metricas in self.cada_politica("mista", molduras=4):
            self.assertTrue(0.5 < metricas.utilizacao_cpu < 0.9)
            self.assertGreater(metricas.utilizacao_dispositivos["disco"], 0.3)
            self.assertGreater(metricas.utilizacao_dispositivos["terminal"], 0)
            self.assertTrue(0 < metricas.taxa_faltas < 1)
            log = "\n".join(sistema.simulacao.log.linhas())
            for evento in ("PAGINA_SUBSTITUIDA", "ACERTO_PAGINA", "IO_FIM",
                           "ARQ_ESCREVER", "ARQ_LER", "ARQ_REMOVER"):
                self.assertIn(evento, log)

    def test_mista_com_mais_molduras_tem_menos_faltas(self):
        faltas = [executar("mista", molduras=n)[1].faltas_pagina
                  for n in (2, 8, 16)]
        self.assertEqual(faltas, sorted(faltas, reverse=True))
        self.assertEqual(len(set(faltas)), 3)


if __name__ == "__main__":
    unittest.main()
