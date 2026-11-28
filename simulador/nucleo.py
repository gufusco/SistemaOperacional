import heapq


class Evento:
    """Evento no simulador com tempo, tipo, ação e descrição."""
    
    def __init__(self, tempo, tipo, acao, descricao="", prioridade=0, ordem=0):
        self.tempo = tempo
        self.tipo = tipo
        self.acao = acao
        self.descricao = descricao
        self.prioridade = prioridade
        self.ordem = ordem
        self.cancelado = False
    
    def __lt__(self, outro):
        if self.tempo != outro.tempo:
            return self.tempo < outro.tempo
        if self.prioridade != outro.prioridade:
            return self.prioridade < outro.prioridade
        return self.ordem < outro.ordem
    
    @property
    def id(self):
        """Identificador único do evento (alias para ordem)."""
        return self.ordem
    
    def __eq__(self, outro):
        if not isinstance(outro, Evento):
            return False
        return self.ordem == outro.ordem


class FilaEventos:
    """Fila de eventos com heapq; suporta cancelamento."""
    
    def __init__(self):
        self._heap = []
        self._tamanho = 0
        self._proxima_ordem = 0
    
    def agendar(self, tempo, tipo, acao, descricao="", prioridade=0):
        """Agenda um evento; retorna a instância de Evento."""
        evento = Evento(tempo, tipo, acao, descricao, prioridade, self._proxima_ordem)
        self._proxima_ordem += 1
        heapq.heappush(self._heap, evento)
        self._tamanho += 1
        return evento
    
    def proximo(self):
        """Retorna o próximo evento não cancelado; ignora cancelados."""
        while self._heap:
            evento = heapq.heappop(self._heap)
            self._tamanho -= 1
            if not evento.cancelado:
                return evento
        return None
    
    def vazia(self):
        """Retorna True se a fila está vazia."""
        return len(self._heap) == 0
    
    def cancelar(self, evento):
        """Marca um evento como cancelado (será ignorado em proximo)."""
        evento.cancelado = True
    
    def __len__(self):
        """Retorna o tamanho da fila."""
        return self._tamanho


class Relogio:
    """Relógio lógico do simulador."""
    
    def __init__(self):
        self.agora = 0
    
    def avancar_para(self, t):
        """Avança o relógio para o instante t; erro se t < agora."""
        if t < self.agora:
            raise ValueError(f"Relógio não pode voltar: {t} < {self.agora}")
        self.agora = t


class Log:
    """Log de eventos do simulador."""
    
    def __init__(self):
        self._linhas_config = []
        self._linhas_eventos = []
        self._config_registrada = False
    
    def registrar_config(self, config_dict):
        """Registra bloco CONFIG no início (chave=valor em ordem de inserção)."""
        self._config_registrada = True
        for chave, valor in config_dict.items():
            self._linhas_config.append(f"CONFIG {chave}={valor}")
    
    def registrar(self, clock, tipo, objetos, descricao=""):
        """Registra uma linha de log no formato [t=<clock>] <TIPO> <objetos> | <descricao>."""
        linha = f"[t={clock}] {tipo} {objetos}"
        if descricao:
            linha += f" | {descricao}"
        self._linhas_eventos.append(linha)
    
    def linhas(self):
        """Retorna a lista de linhas do log (CONFIG primeiro, depois eventos)."""
        return self._linhas_config + self._linhas_eventos
    
    def salvar(self, caminho):
        """Salva o log em um arquivo."""
        with open(caminho, 'w', encoding='utf-8') as f:
            for linha in self.linhas():
                f.write(linha + '\n')


class Simulacao:
    """Simulador de eventos discretos com relógio, fila de eventos e log."""
    
    LIMITE_EVENTOS_SEGURANCA = 10_000_000
    
    def __init__(self, limite_seguranca=LIMITE_EVENTOS_SEGURANCA):
        self.limite_seguranca = limite_seguranca
        self.relogio = Relogio()
        self.fila_eventos = FilaEventos()
        self.log = Log()
        self._eventos_processados = 0
    
    def agendar_em(self, delta, tipo, acao, descricao=""):
        """Agenda evento em delta unidades a partir de agora."""
        tempo = self.relogio.agora + delta
        return self.fila_eventos.agendar(tempo, tipo, acao, descricao)
    
    def agendar_em_instante(self, tempo, tipo, acao, descricao=""):
        """Agenda evento em instante absoluto."""
        return self.fila_eventos.agendar(tempo, tipo, acao, descricao)
    
    def executar(self, limite=None):
        """Executa eventos até a fila ficar vazia ou atingir limite.
        
        Levanta ValueError se passar de LIMITE_EVENTOS_SEGURANCA.
        """
        while not self.fila_eventos.vazia():
            if self._eventos_processados >= self.limite_seguranca:
                raise ValueError(
                    f"Limite de segurança atingido: {self.limite_seguranca} eventos"
                )
            
            evento = self.fila_eventos.proximo()
            if evento is None:
                break
            
            self.relogio.avancar_para(evento.tempo)
            evento.acao()
            self._eventos_processados += 1
            
            if limite is not None and self._eventos_processados >= limite:
                break
