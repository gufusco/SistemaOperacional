"""Parâmetros de execução do simulador e sua validação."""
from dataclasses import asdict, dataclass


class ErroConfiguracao(Exception):
    """Exceção levantada quando há erro na configuração."""
    pass


# Campo inteiro -> valor mínimo (None: sem limite)
_MINIMOS = {
    "troca_contexto": 0,
    "tamanho_pagina": 1,
    "molduras": 1,
    "tempo_falta_pagina": 1,
    "tempo_disco": 1,
    "tempo_terminal": 1,
    "semente": None,
}


@dataclass
class Configuracao:
    """Configuração do simulador."""
    politica: str = "fcfs"
    quantum: int = None
    troca_contexto: int = 0
    tamanho_pagina: int = 4096
    molduras: int = 8
    tempo_falta_pagina: int = 5
    tempo_disco: int = 10
    tempo_terminal: int = 3
    semente: int = 0

    def validar(self):
        """Valida a configuração.

        Levanta:
            ErroConfiguracao com mensagem objetiva se houver erro
        """
        if self.politica not in {"fcfs", "rr", "prioridade"}:
            raise ErroConfiguracao(
                f"politica deve estar em {{fcfs,rr,prioridade}}, nao '{self.politica}'"
            )
        if self.politica == "rr":
            if self.quantum is None:
                raise ErroConfiguracao("politica 'rr' exige quantum inteiro >= 1")
            self._validar_inteiro("quantum", 1)
        for nome, minimo in _MINIMOS.items():
            self._validar_inteiro(nome, minimo)

    def _validar_inteiro(self, nome, minimo):
        valor = getattr(self, nome)
        if isinstance(valor, bool):
            raise ErroConfiguracao(f"{nome} nao pode ser bool")
        if not isinstance(valor, int):
            raise ErroConfiguracao(f"{nome} deve ser inteiro")
        if minimo is not None and valor < minimo:
            raise ErroConfiguracao(f"{nome} deve ser >= {minimo}")

    def como_dict(self):
        """Retorna a configuração como dicionário na ordem dos campos."""
        return asdict(self)
