"""Modulo de entrada-saida: dispositivos bloco e caractere com politica de atendimento plugavel."""
from abc import ABC, abstractmethod
from collections import deque


class PoliticaAtendimento(ABC):
    """Fila de requisicoes; decide qual sera atendida a seguir."""

    @abstractmethod
    def adicionar(self, requisicao):
        """Enfileira uma requisicao."""

    @abstractmethod
    def retirar_proxima(self):
        """Remove e devolve a proxima requisicao."""

    @abstractmethod
    def vazia(self):
        """Retorna True se nao ha requisicoes."""


class AtendimentoFCFS(PoliticaAtendimento):
    """Atende na ordem de chegada."""

    def __init__(self):
        self._fila = deque()

    def adicionar(self, requisicao):
        self._fila.append(requisicao)

    def retirar_proxima(self):
        return self._fila.popleft()

    def vazia(self):
        return not self._fila


class Dispositivo:
    """Classe base para dispositivos de E/S."""

    def __init__(self, nome, tempo_base, politica=None):
        """Inicializa um dispositivo.

        Args:
            nome: string (ex: 'disco', 'terminal')
            tempo_base: unidade de tempo para servir requisicao de tamanho 1
            politica: PoliticaAtendimento (padrao: FCFS)
        """
        self.nome = nome
        self.tempo_base = tempo_base
        self.fila = politica if politica is not None else AtendimentoFCFS()
        self.em_servico = None
        self.tempo_ocupado = 0

    def submeter(self, requisicao):
        """Submete uma requisicao a este dispositivo.

        Args:
            requisicao: dict com chaves: thread (TCB), rotulo (str ou None),
                       tamanho (int >= 1), sistema (Sistema) e ao_concluir
                       (callable chamado ao fim do servico)
        """
        self.fila.adicionar(requisicao)
        self._processar_fila()

    def _processar_fila(self):
        """Se nao ha servico em andamento e ha fila, comeca o proximo servico."""
        if self.em_servico is not None or self.fila.vazia():
            return

        requisicao = self.fila.retirar_proxima()
        self.em_servico = requisicao

        tamanho = requisicao.get("tamanho", 1)
        duracao = self.tempo_base * tamanho
        sistema = requisicao["sistema"]
        clock = sistema.simulacao.relogio.agora
        tcb = requisicao["thread"]

        # Log IO_INICIO
        rotulo_texto = f", rotulo={requisicao['rotulo']}" if requisicao["rotulo"] else ""
        sistema.simulacao.log.registrar(
            clock,
            "IO_INICIO",
            f"dispositivo={self.nome}, thread={tcb.nome}{rotulo_texto}, duracao={duracao}",
            f"E/S em {self.nome} comecada"
        )

        # Agenda evento de fim de servico
        sistema.simulacao.agendar_em(
            duracao,
            "IO_FIM",
            lambda s=sistema, r=requisicao, d=duracao: self._evento_fim_servico(s, r, d),
            f"fim de servico em {self.nome} para {tcb.nome}"
        )

    def _evento_fim_servico(self, sistema, requisicao, duracao):
        """Handler do evento de fim de servico."""
        clock = sistema.simulacao.relogio.agora
        tcb = requisicao["thread"]

        self.tempo_ocupado += duracao
        self.em_servico = None

        # Log IO_FIM
        rotulo_texto = f", rotulo={requisicao['rotulo']}" if requisicao["rotulo"] else ""
        sistema.simulacao.log.registrar(
            clock,
            "IO_FIM",
            f"dispositivo={self.nome}, thread={tcb.nome}{rotulo_texto}",
            f"E/S em {self.nome} concluida"
        )

        sistema.simulacao.log.registrar(
            clock,
            "INTERRUPCAO",
            f"dispositivo={self.nome}, thread={tcb.nome}",
            f"conclusao de E/S notificada"
        )

        # Inicie o proximo servico antes de o desbloqueio executar mais passos.
        self._processar_fila()
        requisicao["ao_concluir"]()


class DispositivoBloco(Dispositivo):
    """Dispositivo de bloco (disco)."""

    def __init__(self, tempo_base, politica=None):
        super().__init__("disco", tempo_base, politica)


class DispositivoCaractere(Dispositivo):
    """Dispositivo de caractere (terminal)."""

    def __init__(self, tempo_base, politica=None):
        super().__init__("terminal", tempo_base, politica)
