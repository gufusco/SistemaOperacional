"""Os experimentos são reproduzíveis e variam só o que declaram."""
import json
import tempfile
import unittest
from pathlib import Path

from experimentos.executar import CONFIGURACOES, executar, montar_configuracao


class TestExperimentos(unittest.TestCase):
    def test_duas_execucoes_geram_os_mesmos_arquivos(self):
        resultados = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as pasta:
                executar(pasta)
                resultados.append({
                    p.name: p.read_bytes() for p in Path(pasta).iterdir()
                })
        self.assertEqual(resultados[0], resultados[1])
        self.assertIn("tabelas.md", resultados[0])

    def test_cenario_nao_pode_alterar_parametro_fora_do_estudo(self):
        base = json.loads(CONFIGURACOES.read_text(encoding="utf-8"))["base"]
        experimento = {"id": "x", "varia": ["molduras"]}
        with self.assertRaises(ValueError):
            montar_configuracao(base, experimento, {"nome": "a", "troca_contexto": 5})


if __name__ == "__main__":
    unittest.main()
