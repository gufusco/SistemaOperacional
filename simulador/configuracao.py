from dataclasses import dataclass


class ErroConfiguracao(Exception):
    """Exceção levantada quando há erro na configuração."""
    pass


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
        # Política
        if self.politica not in {"fcfs", "rr", "prioridade"}:
            raise ErroConfiguracao(
                f"politica deve estar em {{fcfs,rr,prioridade}}, nao '{self.politica}'"
            )
        
        # Quantum (obrigatório para RR)
        if self.politica == "rr":
            if self.quantum is None:
                raise ErroConfiguracao("politica 'rr' exige quantum inteiro >= 1")
            if not isinstance(self.quantum, int) or isinstance(self.quantum, bool):
                raise ErroConfiguracao("quantum deve ser inteiro")
            if self.quantum < 1:
                raise ErroConfiguracao("quantum deve ser >= 1")
        
        # Tipos: todos devem ser inteiros (não bool)
        if isinstance(self.troca_contexto, bool):
            raise ErroConfiguracao("troca_contexto nao pode ser bool")
        if not isinstance(self.troca_contexto, int):
            raise ErroConfiguracao("troca_contexto deve ser inteiro")
        if self.troca_contexto < 0:
            raise ErroConfiguracao("troca_contexto deve ser >= 0")
        
        if isinstance(self.tamanho_pagina, bool):
            raise ErroConfiguracao("tamanho_pagina nao pode ser bool")
        if not isinstance(self.tamanho_pagina, int):
            raise ErroConfiguracao("tamanho_pagina deve ser inteiro")
        if self.tamanho_pagina < 1:
            raise ErroConfiguracao("tamanho_pagina deve ser >= 1")
        
        if isinstance(self.molduras, bool):
            raise ErroConfiguracao("molduras nao pode ser bool")
        if not isinstance(self.molduras, int):
            raise ErroConfiguracao("molduras deve ser inteiro")
        if self.molduras < 1:
            raise ErroConfiguracao("molduras deve ser >= 1")
        
        if isinstance(self.tempo_falta_pagina, bool):
            raise ErroConfiguracao("tempo_falta_pagina nao pode ser bool")
        if not isinstance(self.tempo_falta_pagina, int):
            raise ErroConfiguracao("tempo_falta_pagina deve ser inteiro")
        if self.tempo_falta_pagina < 1:
            raise ErroConfiguracao("tempo_falta_pagina deve ser >= 1")
        
        if isinstance(self.tempo_disco, bool):
            raise ErroConfiguracao("tempo_disco nao pode ser bool")
        if not isinstance(self.tempo_disco, int):
            raise ErroConfiguracao("tempo_disco deve ser inteiro")
        if self.tempo_disco < 1:
            raise ErroConfiguracao("tempo_disco deve ser >= 1")
        
        if isinstance(self.tempo_terminal, bool):
            raise ErroConfiguracao("tempo_terminal nao pode ser bool")
        if not isinstance(self.tempo_terminal, int):
            raise ErroConfiguracao("tempo_terminal deve ser inteiro")
        if self.tempo_terminal < 1:
            raise ErroConfiguracao("tempo_terminal deve ser >= 1")
        
        if isinstance(self.semente, bool):
            raise ErroConfiguracao("semente nao pode ser bool")
        if not isinstance(self.semente, int):
            raise ErroConfiguracao("semente deve ser inteiro")
    
    def como_dict(self):
        """Retorna a configuração como dicionário na ordem dos campos."""
        return {
            "politica": self.politica,
            "quantum": self.quantum,
            "troca_contexto": self.troca_contexto,
            "tamanho_pagina": self.tamanho_pagina,
            "molduras": self.molduras,
            "tempo_falta_pagina": self.tempo_falta_pagina,
            "tempo_disco": self.tempo_disco,
            "tempo_terminal": self.tempo_terminal,
            "semente": self.semente,
        }
