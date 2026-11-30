from enum import Enum


class Estado(Enum):
    """Estados de um processo ou thread."""
    NOVO = "NOVO"
    PRONTO = "PRONTO"
    EXECUTANDO = "EXECUTANDO"
    BLOQUEADO = "BLOQUEADO"
    FINALIZADO = "FINALIZADO"


class TransicaoInvalida(Exception):
    """Exceção para transição de estado inválida."""
    pass


# Transições válidas: (de, para)
TRANSICOES_VALIDAS = {
    (Estado.NOVO, Estado.PRONTO),
    (Estado.PRONTO, Estado.EXECUTANDO),
    (Estado.EXECUTANDO, Estado.PRONTO),
    (Estado.EXECUTANDO, Estado.BLOQUEADO),
    (Estado.EXECUTANDO, Estado.FINALIZADO),
    (Estado.BLOQUEADO, Estado.PRONTO),
}


def _validar_transicao(estado_atual, novo_estado):
    """Valida se a transição é permitida."""
    if (estado_atual, novo_estado) not in TRANSICOES_VALIDAS:
        raise TransicaoInvalida(
            f"Transição inválida: {estado_atual.value} -> {novo_estado.value}"
        )


class TCB:
    """Bloco de Controle de Thread."""
    
    def __init__(self, tid, pcb, passos):
        self.id = tid
        self.pcb = pcb
        self.estado = Estado.NOVO
        self.contador_programa = 0
        self.registradores = {"R0": 0, "R1": 0, "R2": 0, "R3": 0}
        self.pilha = []
        self.passos = passos
        self.restante_passo_atual = 0
        self.instante_chegada = None
        self.instante_primeira_cpu = None
        self.tempo_espera_total = 0
        self.instante_entrou_pronto = None
        self.tempo_cpu_util = 0
        self.instante_fim = None
        self.processo = None  # Será definido pelo Processo
    
    @property
    def nome(self):
        """Identificação única da thread no log, ex.: P1.T2."""
        return f"P{self.pcb.pid}.T{self.id}"

    def mudar_estado(self, novo_estado, causa, clock, log):
        """Muda o estado da thread com validação e registro no log.
        
        Args:
            novo_estado: novo Estado
            causa: string não vazia explicando motivo
            clock: instante atual (Relogio.agora)
            log: instância de Log
        
        Levanta ValueError se causa for vazia.
        Levanta TransicaoInvalida se transição for inválida.
        """
        if not causa or causa.strip() == "":
            raise ValueError("causa não pode ser vazia")
        
        estado_antigo = self.estado
        _validar_transicao(estado_antigo, novo_estado)
        
        # Acumula tempo de espera quando sai de PRONTO
        if estado_antigo == Estado.PRONTO and novo_estado != Estado.PRONTO:
            if self.instante_entrou_pronto is not None:
                self.tempo_espera_total += clock - self.instante_entrou_pronto
                self.instante_entrou_pronto = None
        
        # Registra quando entra em PRONTO
        if novo_estado == Estado.PRONTO:
            if self.instante_entrou_pronto is None:
                self.instante_entrou_pronto = clock
        
        self.estado = novo_estado
        
        # Log da transição
        log.registrar(
            clock,
            "ESTADO",
            f"thread={self.nome}",
            f"{estado_antigo.value}->{novo_estado.value}: {causa}"
        )


class PCB:
    """Bloco de Controle de Processo."""
    
    def __init__(self, pid, prioridade, clock):
        self.pid = pid
        self.estado = Estado.NOVO
        self.prioridade = prioridade
        self.instante_criacao = clock
        self.contador_programa = 0
        self.registradores = {"R0": 0, "R1": 0, "R2": 0, "R3": 0}
        self.espaco_enderecamento = None
        self.threads = []
        self.tabela_arquivos_abertos = {}
    
    def mudar_estado(self, novo_estado, causa, clock, log):
        """Muda o estado do processo com validação e registro no log.
        
        Args:
            novo_estado: novo Estado
            causa: string não vazia explicando motivo
            clock: instante atual (Relogio.agora)
            log: instância de Log
        
        Levanta ValueError se causa for vazia.
        Levanta TransicaoInvalida se transição for inválida.
        """
        if not causa or causa.strip() == "":
            raise ValueError("causa não pode ser vazia")
        
        estado_antigo = self.estado
        _validar_transicao(estado_antigo, novo_estado)
        
        self.estado = novo_estado
        
        # Log da transição
        log.registrar(
            clock,
            "ESTADO",
            f"processo={self.pid}",
            f"{estado_antigo.value}->{novo_estado.value}: {causa}"
        )


class Processo:
    """Agregador de PCB e suas threads."""
    
    def __init__(self, pid, chegada, prioridade, threads_config, clock, log):
        """Cria um processo e suas threads.
        
        Args:
            pid: identificador do processo
            chegada: instante de chegada
            prioridade: nível de prioridade
            threads_config: lista de dicts com chaves "id" e "passos"
            clock: instante atual (Relogio.agora)
            log: instância de Log
        """
        self.pcb = PCB(pid, prioridade, clock)
        self.chegada = chegada
        self.instante_fim = None

        for config in threads_config:
            tcb = TCB(config["id"], self.pcb, config["passos"])
            tcb.instante_chegada = chegada
            tcb.processo = self  # Define referência ao Processo
            self.pcb.threads.append(tcb)

    def admitir(self, clock, log):
        """Admissão: processo e threads saem de NOVO para PRONTO."""
        self.pcb.instante_criacao = clock
        self.pcb.mudar_estado(Estado.PRONTO, "admissao do processo", clock, log)
        for tcb in self.pcb.threads:
            tcb.mudar_estado(Estado.PRONTO, "admissao da thread", clock, log)

    def sincronizar_estado_pcb(self, clock, log):
        """Deriva o estado do PCB das threads e registra a mudança, se houver."""
        estados = {t.estado for t in self.pcb.threads}
        if estados == {Estado.FINALIZADO}:
            return
        if Estado.EXECUTANDO in estados:
            novo = Estado.EXECUTANDO
        elif Estado.PRONTO in estados:
            novo = Estado.PRONTO
        elif Estado.BLOQUEADO in estados:
            novo = Estado.BLOQUEADO
        else:
            return
        if novo != self.pcb.estado:
            self.pcb.mudar_estado(novo, "estado das threads mudou", clock, log)
    
    def todas_threads_finalizadas(self):
        """Retorna True se todas as threads do processo finalizaram."""
        if not self.pcb.threads:
            return False
        return all(t.estado == Estado.FINALIZADO for t in self.pcb.threads)
    
    def encerrar(self, clock, log):
        """Encerra o processo após todas as threads finalizarem."""
        if self.todas_threads_finalizadas():
            self.instante_fim = clock
            self.pcb.mudar_estado(
                Estado.FINALIZADO,
                "todas as threads finalizadas",
                clock,
                log
            )
