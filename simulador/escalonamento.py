from abc import ABC, abstractmethod
import heapq
from simulador.processos import Estado


class PoliticaEscalonamento(ABC):
    """Política abstrata de escalonamento."""
    
    def __init__(self):
        self.nome = "base"
        self.preemptiva_por_prioridade = False
    
    @abstractmethod
    def adicionar(self, tcb, ordem):
        """Adiciona uma thread à fila."""
        pass
    
    @abstractmethod
    def retirar_proximo(self):
        """Remove e devolve a próxima thread, ou None se vazio."""
        pass
    
    @abstractmethod
    def espiar_proximo(self):
        """Retorna a próxima thread sem remover, ou None se vazio."""
        pass
    
    @abstractmethod
    def vazia(self):
        """Retorna True se a fila está vazia."""
        pass
    
    @abstractmethod
    def __len__(self):
        """Retorna o número de elementos na fila."""
        pass
    
    def quantum(self):
        """Retorna None (sem fatia de tempo) ou valor inteiro."""
        return None
    
    def deve_preemptar(self, em_execucao, candidato):
        """Retorna True se candidato deve preemptar quem está em execução."""
        return False


class PoliticaFCFS(PoliticaEscalonamento):
    """First-Come-First-Served: fila FIFO simples."""
    
    def __init__(self):
        super().__init__()
        self.nome = "fcfs"
        self._fila = []
    
    def adicionar(self, tcb, ordem):
        """Adiciona ao final da fila."""
        self._fila.append((ordem, tcb))
    
    def retirar_proximo(self):
        """Remove e retorna do início da fila."""
        if self._fila:
            _, tcb = self._fila.pop(0)
            return tcb
        return None
    
    def espiar_proximo(self):
        """Retorna a próxima thread sem remover."""
        if self._fila:
            _, tcb = self._fila[0]
            return tcb
        return None
    
    def vazia(self):
        """Verifica se a fila está vazia."""
        return len(self._fila) == 0
    
    def __len__(self):
        """Retorna tamanho da fila."""
        return len(self._fila)


class PoliticaRoundRobin(PoliticaEscalonamento):
    """Round-Robin com quantum de tempo."""
    
    def __init__(self, quantum_val):
        super().__init__()
        if not isinstance(quantum_val, int) or quantum_val < 1:
            raise ValueError("quantum deve ser inteiro >= 1")
        self.nome = "rr"
        self._quantum = quantum_val
        self._fila = []
    
    def adicionar(self, tcb, ordem):
        """Adiciona ao final da fila."""
        self._fila.append((ordem, tcb))
    
    def retirar_proximo(self):
        """Remove e retorna do início da fila."""
        if self._fila:
            _, tcb = self._fila.pop(0)
            return tcb
        return None
    
    def espiar_proximo(self):
        """Retorna a próxima thread sem remover."""
        if self._fila:
            _, tcb = self._fila[0]
            return tcb
        return None
    
    def vazia(self):
        """Verifica se a fila está vazia."""
        return len(self._fila) == 0
    
    def __len__(self):
        """Retorna tamanho da fila."""
        return len(self._fila)
    
    def quantum(self):
        """Retorna o quantum de tempo."""
        return self._quantum


class PoliticaPrioridade(PoliticaEscalonamento):
    """Escalonamento preemptivo por prioridade."""
    
    def __init__(self):
        super().__init__()
        self.nome = "prioridade"
        self.preemptiva_por_prioridade = True
        self._heap = []
        self._tamanho = 0
    
    def adicionar(self, tcb, ordem):
        """Adiciona à fila de prioridade usando heap."""
        prioridade = tcb.processo.pcb.prioridade
        heapq.heappush(self._heap, (prioridade, ordem, tcb.id, tcb))
        self._tamanho += 1
    
    def retirar_proximo(self):
        """Remove e retorna o TCB com maior prioridade (menor número)."""
        if self._heap:
            _, _, _, tcb = heapq.heappop(self._heap)
            self._tamanho -= 1
            return tcb
        return None
    
    def espiar_proximo(self):
        """Retorna o TCB com maior prioridade sem remover."""
        if self._heap:
            _, _, _, tcb = self._heap[0]
            return tcb
        return None
    
    def vazia(self):
        """Verifica se a fila está vazia."""
        return len(self._heap) == 0
    
    def __len__(self):
        """Retorna tamanho da fila."""
        return self._tamanho
    
    def deve_preemptar(self, em_execucao, candidato):
        """Retorna True se candidato tem prioridade ESTRITAMENTE menor."""
        return candidato.processo.pcb.prioridade < em_execucao.processo.pcb.prioridade


def criar_politica(nome, quantum=None):
    """Fábrica de políticas de escalonamento.
    
    Args:
        nome: string "fcfs", "rr" ou "prioridade"
        quantum: inteiro >= 1, necessário para "rr"
    
    Returns:
        Instância de PoliticaEscalonamento
    
    Levanta:
        ValueError se nome inválido ou quantum inválido para "rr"
    """
    if nome == "fcfs":
        return PoliticaFCFS()
    elif nome == "rr":
        if quantum is None:
            raise ValueError("'rr' requer quantum")
        return PoliticaRoundRobin(quantum)
    elif nome == "prioridade":
        return PoliticaPrioridade()
    else:
        raise ValueError(f"politica desconhecida: {nome}")


class Escalonador:
    """Mecanismo de escalonamento."""
    
    def __init__(self, politica):
        """Inicializa com uma política de escalonamento.
        
        Args:
            politica: instância de PoliticaEscalonamento
        """
        self._politica = politica
        self._ordem = 0
    
    def tornar_pronto(self, tcb, clock, log, causa, ja_pronto=False):
        """Transiciona thread para PRONTO e adiciona à fila de prontos.
        
        Args:
            tcb: thread a tornar pronta
            clock: instante atual
            log: instância de Log
            causa: string explicando motivo
            ja_pronto: bool, se True assume que TCB já está PRONTO
        
        Levanta:
            TransicaoInvalida se transição for inválida
        """
        if not ja_pronto:
            tcb.mudar_estado(Estado.PRONTO, causa, clock, log)
        self._politica.adicionar(tcb, self._ordem)
        self._ordem += 1
    
    def escolher_proximo(self):
        """Escolhe a próxima thread a executar.
        
        Returns:
            TCB ou None se nenhuma thread pronta
        """
        return self._politica.retirar_proximo()
    
    def espiar_proximo(self):
        """Espiar a próxima thread sem remover.
        
        Returns:
            TCB ou None se nenhuma thread pronta
        """
        return self._politica.espiar_proximo()
    
    def ha_prontos(self):
        """Retorna True se há threads prontas."""
        return not self._politica.vazia()
    
    def quantum(self):
        """Retorna o quantum de tempo, ou None se sem limite."""
        return self._politica.quantum()
    
    def deve_preemptar(self, em_execucao, candidato):
        """Verifica se candidato deve preemptar quem está em execução."""
        return self._politica.deve_preemptar(em_execucao, candidato)
    
    def nome_politica(self):
        """Retorna o nome da política."""
        return self._politica.nome
