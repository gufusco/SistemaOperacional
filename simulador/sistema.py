from simulador.nucleo import Simulacao
from simulador.processos import Processo, Estado
from simulador.escalonamento import criar_politica, Escalonador
from simulador.metricas import Metricas
from simulador.memoria import GerenciadorMemoria
from simulador.es import DispositivoBloco, DispositivoCaractere
from simulador.arquivos import SistemaArquivos, OperacaoInvalida


class ResultadoPasso:
    """Resultado da execução de um passo."""
    CONCLUIDO = "CONCLUIDO"
    CONSUMIR_CPU = "CONSUMIR_CPU"
    BLOQUEOU = "BLOQUEOU"
    
    def __init__(self, tipo, unidades=0, avancar_pc=True):
        """
        Args:
            tipo: CONCLUIDO, CONSUMIR_CPU ou BLOQUEOU
            unidades: número de unidades de CPU (para CONSUMIR_CPU)
            avancar_pc: se True, avança o programa counter após passo
        """
        self.tipo = tipo
        self.unidades = unidades
        self.avancar_pc = avancar_pc


class Sistema:
    """Núcleo da CPU que integra escalonador, processos e simulação."""
    
    def __init__(self, configuracao, carga):
        """Inicializa o sistema.
        
        Args:
            configuracao: instância de Configuracao validada
            carga: instância de Carga
        """
        self.configuracao = configuracao
        self.carga = carga
        self.simulacao = Simulacao()
        self.memoria = GerenciadorMemoria(
            self, configuracao.tamanho_pagina, configuracao.molduras,
            configuracao.tempo_falta_pagina
        )
        
        # Cria a política e o escalonador
        politica = criar_politica(
            configuracao.politica,
            configuracao.quantum
        )
        self.escalonador = Escalonador(politica)
        
        # Registra configuração no log
        self.simulacao.log.registrar_config(configuracao.como_dict())
        
        # Estado da CPU
        self.em_execucao = None
        self.trocando = False
        self.ultima_thread = None
        self.inicio_fatia = 0
        self.quantum_restante = None
        self.evento_fim_fatia = None
        
        # Contadores globais
        self.trocas_contexto = 0
        self.tempo_troca_total = 0
        
        # Dict pid -> Processo
        self.processos = {}
        
        # Tratadores de passos por tipo
        self._tratadores = {}
        
        # Registra tratador padrão para CPU
        self.registrar_tratador("CPU", self._tratador_cpu)
        self.registrar_tratador("MEM", self._tratador_mem)

        # Dispositivos de E/S
        self.disco = DispositivoBloco(configuracao.tempo_disco)
        self.terminal = DispositivoCaractere(configuracao.tempo_terminal)
        self.dispositivos = {
            'disco': self.disco,
            'terminal': self.terminal
        }
        self.arquivos = SistemaArquivos()
        self.sistema_arquivos = self.arquivos

        # Flags e aguardo para IO_ASYNC
        self.flags_async = {}
        self.aguardando_async = {}

        # Registra tratadores para IO
        self.registrar_tratador("IO", self._tratador_io)
        self.registrar_tratador("IO_ASYNC", self._tratador_io_async)
        self.registrar_tratador("AWAIT", self._tratador_await)
        for tipo in ("ARQ_CRIAR", "ARQ_ABRIR", "ARQ_ESCREVER", "ARQ_LER",
                     "ARQ_FECHAR", "ARQ_REMOVER", "ARQ_LISTAR"):
            self.registrar_tratador(tipo, self._tratador_arquivo)
        
        # Cria processos
        self._criar_processos()
    
    def _criar_processos(self):
        """Cria os processos da carga."""
        clock = self.simulacao.relogio.agora
        
        for proc_config in self.carga.processos:
            pid = proc_config["id"]
            chegada = proc_config["chegada"]
            prioridade = proc_config["prioridade"]
            threads_config = proc_config["threads"]
            
            processo = Processo(
                pid, chegada, prioridade, threads_config, clock, self.simulacao.log
            )
            self.processos[pid] = processo
            self.memoria.registrar_pcb(processo.pcb)
            
            # Agenda evento de CHEGADA
            self.simulacao.agendar_em_instante(
                chegada,
                "CHEGADA",
                lambda p=processo: self._evento_chegada(p),
                f"chegada do processo {pid}"
            )
    
    def _evento_chegada(self, processo):
        """Handler do evento CHEGADA."""
        clock = self.simulacao.relogio.agora
        pid = processo.pcb.pid
        
        # Log de chegada
        self.simulacao.log.registrar(
            clock,
            "CHEGADA",
            f"processo={pid}",
            f"processo {pid} chegou"
        )
        
        # Admissão
        processo.admitir(clock, self.simulacao.log)
        self.simulacao.log.registrar(
            clock,
            "ADMISSAO",
            f"processo={pid}",
            f"processo {pid} admitido"
        )
        
        # Torna todas as threads prontas
        for tcb in processo.pcb.threads:
            self.escalonador.tornar_pronto(
                tcb, clock, self.simulacao.log, "chegada do processo",
                ja_pronto=True
            )
        
        # Sincroniza estado do PCB
        processo.sincronizar_estado_pcb(clock, self.simulacao.log)
        
        # Se CPU está livre, despacha
        if self.em_execucao is None and not self.trocando:
            self._despachar()
        # Se há thread executando, verifica preempção
        elif self.em_execucao is not None:
            proxima = self.escalonador.espiar_proximo()
            if proxima and self.escalonador.deve_preemptar(self.em_execucao, proxima):
                self._preemptar(causa="preempcao por prioridade")
    
    def registrar_tratador(self, tipo, funcao):
        """Registra um tratador para um tipo de passo.
        
        Args:
            tipo: string (ex: "CPU", "IO")
            funcao: callable(tcb, passo) -> ResultadoPasso
        """
        self._tratadores[tipo] = funcao
    
    def _tratador_cpu(self, tcb, passo):
        """Tratador padrão para passos de CPU."""
        duracao = passo.get("duracao", 0)
        return ResultadoPasso(ResultadoPasso.CONSUMIR_CPU, unidades=duracao)

    def _tratador_mem(self, tcb, passo):
        """Executa uma referencia de memoria logica."""
        acertou = self.memoria.referenciar(tcb, passo["endereco"])
        if acertou:
            return ResultadoPasso(ResultadoPasso.CONSUMIR_CPU, unidades=1)
        return ResultadoPasso(ResultadoPasso.BLOQUEOU, avancar_pc=False)


    def _tratador_io(self, tcb, passo):
        """Handler para IO bloqueante."""
        dispositivo_nome = passo.get("dispositivo")
        if dispositivo_nome not in self.dispositivos:
            raise ValueError(f"dispositivo invalido: {dispositivo_nome}")

        tamanho = passo.get("tamanho", 1)
        dispositivo = self.dispositivos[dispositivo_nome]

        requisicao = {
            "tipo": "IO",
            "thread": tcb,
            "rotulo": None,
            "tamanho": tamanho,
            "sistema": self
        }

        dispositivo.submeter(requisicao)
        self.bloquear(tcb, f"E/S bloqueante em {dispositivo_nome}")
        return ResultadoPasso(ResultadoPasso.BLOQUEOU, avancar_pc=True)

    def _tratador_io_async(self, tcb, passo):
        """Handler para IO assincrono (nao bloqueia)."""
        dispositivo_nome = passo.get("dispositivo")
        rotulo = passo.get("rotulo")

        if dispositivo_nome not in self.dispositivos:
            raise ValueError(f"dispositivo invalido: {dispositivo_nome}")

        if not rotulo:
            raise ValueError("IO_ASYNC requer campo rotulo")

        dispositivo = self.dispositivos[dispositivo_nome]

        chave_flag = (tcb, rotulo)
        self.flags_async[chave_flag] = {"completo": False}

        requisicao = {
            "tipo": "IO_ASYNC",
            "thread": tcb,
            "rotulo": rotulo,
            "tamanho": 1,
            "sistema": self
        }

        dispositivo.submeter(requisicao)
        return ResultadoPasso(ResultadoPasso.CONCLUIDO)

    def _tratador_await(self, tcb, passo):
        """Handler para AWAIT de IO assincrono."""
        rotulo = passo.get("rotulo")

        if not rotulo:
            raise ValueError("AWAIT requer campo rotulo")

        chave_flag = (tcb, rotulo)

        if chave_flag not in self.flags_async:
            raise ValueError(f"rotulo nao declarado em IO_ASYNC: {rotulo}")

        if self.flags_async[chave_flag]["completo"]:
            return ResultadoPasso(ResultadoPasso.CONCLUIDO)

        self.bloquear(tcb, f"AWAIT em {rotulo}")
        self.aguardando_async[chave_flag] = tcb
        return ResultadoPasso(ResultadoPasso.BLOQUEOU, avancar_pc=False)

    def _tratador_arquivo(self, tcb, passo):
        """Executa metadados e agenda a E/S de READ/WRITE no disco."""
        tipo = passo["tipo"]
        instante = self.simulacao.relogio.agora
        if tipo == "ARQ_CRIAR":
            no = self.arquivos.criar(
                passo["caminho"], passo["arquivo_tipo"],
                passo.get("permissoes", "rw"), instante
            )
            self.simulacao.log.registrar(
                instante, tipo,
                f"arquivo={self.arquivos.caminho_de(no)}, tipo={no.tipo}, "
                f"permissoes={no.permissoes}",
                "objeto criado"
            )
            return ResultadoPasso(ResultadoPasso.CONCLUIDO)
        if tipo == "ARQ_ABRIR":
            if passo["rotulo"] in tcb.pcb.tabela_arquivos_abertos:
                raise OperacaoInvalida(
                    f"rotulo de arquivo ja aberto: {passo['rotulo']}"
                )
            descritor = self.arquivos.abrir(passo["caminho"], passo["modo"], instante)
            tcb.pcb.tabela_arquivos_abertos[passo["rotulo"]] = descritor
            self.simulacao.log.registrar(
                instante, tipo,
                f"arquivo={self.arquivos.caminho_de(descritor.no)}, "
                f"rotulo={passo['rotulo']}, modo={descritor.modo}",
                "descritor aberto"
            )
            return ResultadoPasso(ResultadoPasso.CONCLUIDO)
        if tipo in {"ARQ_ESCREVER", "ARQ_LER"}:
            rotulo = passo["rotulo"]
            if rotulo not in tcb.pcb.tabela_arquivos_abertos:
                raise OperacaoInvalida(f"rotulo de arquivo nao aberto: {rotulo}")
            descritor = tcb.pcb.tabela_arquivos_abertos[rotulo]
            quantidade = passo["bytes"]
            efetivo = (self.arquivos.escrever(descritor, quantidade, instante)
                       if tipo == "ARQ_ESCREVER"
                       else self.arquivos.ler(descritor, quantidade, instante))
            self.simulacao.log.registrar(
                instante, tipo,
                f"arquivo={self.arquivos.caminho_de(descritor.no)}, "
                f"rotulo={rotulo}, bytes={efetivo}",
                f"operacao solicitada ({efetivo} bytes)"
            )
            if efetivo == 0:
                return ResultadoPasso(ResultadoPasso.CONCLUIDO)
            dispositivo = self.disco
            dispositivo.submeter({"tipo": "IO", "thread": tcb, "rotulo": rotulo,
                                  "tamanho": efetivo, "sistema": self})
            self.bloquear(tcb, f"E/S de {tipo} em disco")
            return ResultadoPasso(ResultadoPasso.BLOQUEOU, avancar_pc=True)
        if tipo == "ARQ_FECHAR":
            rotulo = passo["rotulo"]
            descritor = tcb.pcb.tabela_arquivos_abertos.pop(rotulo, None)
            if descritor is None:
                raise OperacaoInvalida(f"rotulo de arquivo nao aberto: {rotulo}")
            self.arquivos.fechar(descritor)
            self.simulacao.log.registrar(
                instante, tipo,
                f"arquivo={self.arquivos.caminho_de(descritor.no)}, rotulo={rotulo}",
                "descritor fechado"
            )
            return ResultadoPasso(ResultadoPasso.CONCLUIDO)
        if tipo == "ARQ_REMOVER":
            self.arquivos.remover(passo["caminho"])
            self.simulacao.log.registrar(
                instante, tipo, f"caminho={passo['caminho']}", "objeto removido"
            )
        elif tipo == "ARQ_LISTAR":
            nomes = self.arquivos.listar(passo["caminho"])
            tcb.registradores["R0"] = len(nomes)
            self.simulacao.log.registrar(
                instante, tipo,
                f"caminho={passo['caminho']}, entradas={nomes}",
                f"{len(nomes)} entrada(s)"
            )
        return ResultadoPasso(ResultadoPasso.CONCLUIDO)

    def _despachar(self):
        """Escolhe a próxima thread e inicia execução."""
        clock = self.simulacao.relogio.agora

        # Se não há prontos, CPU fica ociosa
        if not self.escalonador.ha_prontos():
            self.em_execucao = None
            return
        
        tcb = self.escalonador.escolher_proximo()
        
        # Verifica se precisa de troca de contexto
        troca_necessaria = (
            self.ultima_thread is not None
            and self.ultima_thread != tcb
            and self.configuracao.troca_contexto > 0
        )
        
        if troca_necessaria:
            # Log TROCA_INICIO
            self.simulacao.log.registrar(
                clock,
                "TROCA_INICIO",
                f"de={self.ultima_thread.nome} para={tcb.nome}",
                f"troca de contexto comecando"
            )
            
            self.trocando = True
            custo = self.configuracao.troca_contexto
            
            # Agenda TROCA_FIM
            self.simulacao.agendar_em(
                custo,
                "TROCA_FIM",
                lambda t=tcb: self._evento_troca_fim(t),
                f"troca para {tcb.nome} termina"
            )
            
            # Contabiliza troca
            self.trocas_contexto += 1
            self.tempo_troca_total += custo
        elif self.configuracao.troca_contexto > 0 and self.ultima_thread is not None and self.ultima_thread != tcb:
            # Troca com custo 0 ainda conta (sem eventos)
            self.trocas_contexto += 1
            self._iniciar_execucao(tcb)
        else:
            # Mesma thread ou primeira execução, inicia imediatamente
            self._iniciar_execucao(tcb)
    
    def _evento_troca_fim(self, tcb):
        """Handler do evento TROCA_FIM."""
        clock = self.simulacao.relogio.agora
        
        self.simulacao.log.registrar(
            clock,
            "TROCA_FIM",
            f"thread={tcb.nome}",
            f"troca para {tcb.nome} concluida"
        )
        
        self.trocando = False
        
        # Verifica se outro thread pronto deve preemptar
        proxima = self.escalonador.espiar_proximo()
        if proxima and proxima != tcb and self.escalonador.deve_preemptar(tcb, proxima):
            # Devolve tcb aos prontos (com estado PRONTO)
            self.escalonador.tornar_pronto(
                tcb, clock, self.simulacao.log, "preempcao apos troca",
                ja_pronto=True
            )
            self._despachar()
        else:
            self._iniciar_execucao(tcb)

    
    def _iniciar_execucao(self, tcb):
        """Inicia a execução de uma thread."""
        clock = self.simulacao.relogio.agora
        
        tcb.mudar_estado(
            Estado.EXECUTANDO, "despacho", clock, self.simulacao.log
        )
        
        self.simulacao.log.registrar(
            clock,
            "DESPACHO",
            f"thread={tcb.nome}",
            f"{tcb.nome} despachada"
        )
        
        if tcb.instante_primeira_cpu is None:
            tcb.instante_primeira_cpu = clock
        
        self.quantum_restante = self.escalonador.quantum()
        self.ultima_thread = tcb
        self.em_execucao = tcb
        
        tcb.processo.sincronizar_estado_pcb(clock, self.simulacao.log)
        
        self._executar_passo(tcb)
    
    def _executar_passo(self, tcb):
        """Executa o próximo passo da thread."""
        clock = self.simulacao.relogio.agora
        
        # Se terminou todos os passos
        if tcb.contador_programa >= len(tcb.passos):
            self._finalizar(tcb)
            return
        
        passo = tcb.passos[tcb.contador_programa]
        tipo_passo = passo.get("tipo", "CPU")
        
        # Se há resto do passo atual, continua com ele
        if tcb.restante_passo_atual > 0:
            self._consumir(tcb, tcb.restante_passo_atual)
            return
        
        # Obtém o tratador
        if tipo_passo not in self._tratadores:
            raise NotImplementedError(f"passo {tipo_passo} ainda nao suportado")
        
        tratador = self._tratadores[tipo_passo]
        resultado = tratador(tcb, passo)
        
        # Processa resultado
        if resultado.tipo == ResultadoPasso.CONCLUIDO:
            # Passo instantâneo, avança e continua
            if resultado.avancar_pc:
                tcb.contador_programa += 1
            self._executar_passo(tcb)
        elif resultado.tipo == ResultadoPasso.CONSUMIR_CPU:
            # Consome CPU
            self._consumir(tcb, resultado.unidades)
        elif resultado.tipo == ResultadoPasso.BLOQUEOU:
            # Tratador já chamou bloquear
            if resultado.avancar_pc:
                tcb.contador_programa += 1
    
    def _consumir(self, tcb, unidades):
        """Consome unidades de CPU."""
        clock = self.simulacao.relogio.agora
        
        # Fatia é o mínimo entre unidades pedidas e quantum restante
        if self.quantum_restante is not None:
            fatia = min(unidades, self.quantum_restante)
        else:
            fatia = unidades
        
        tcb.restante_passo_atual = unidades
        self.inicio_fatia = clock
        
        # Agenda FIM_FATIA
        self.evento_fim_fatia = self.simulacao.agendar_em(
            fatia,
            "FIM_FATIA",
            lambda f=fatia: self._evento_fim_fatia(f),
            f"fatia de {fatia} para {tcb.nome}"
        )
    
    def _evento_fim_fatia(self, fatia):
        """Handler do evento FIM_FATIA."""
        clock = self.simulacao.relogio.agora
        tcb = self.em_execucao
        
        if tcb is None:
            return
        
        # Atualiza tempo de CPU
        tcb.tempo_cpu_util += fatia
        tcb.restante_passo_atual -= fatia
        
        if self.quantum_restante is not None:
            self.quantum_restante -= fatia
        
        # Verifica se o passo terminou
        passo_terminou = tcb.restante_passo_atual == 0
        
        if passo_terminou:
            tcb.contador_programa += 1
        
        # Se fim de quantum e há outros prontos
        if (self.quantum_restante == 0 and self.quantum_restante is not None
            and tcb.contador_programa < len(tcb.passos)):
            
            self.simulacao.log.registrar(
                clock,
                "QUANTUM_FIM",
                f"thread={tcb.nome}",
                f"quantum expirado para {tcb.nome}"
            )
            
            if self.escalonador.ha_prontos():
                self._preemptar(causa="fim de quantum")
            else:
                # Renova quantum e continua
                self.quantum_restante = self.escalonador.quantum()
                self._executar_passo(tcb)
        else:
            # Continua execução
            self._executar_passo(tcb)
    
    def _preemptar(self, causa):
        """Preempta a thread em execução."""
        clock = self.simulacao.relogio.agora
        tcb = self.em_execucao
        
        if tcb is None:
            self._despachar()
            return
        
        # Se preempção por prioridade, contabiliza tempo já executado na fatia
        if causa == "preempcao por prioridade" and self.inicio_fatia is not None:
            executado = clock - self.inicio_fatia
            tcb.tempo_cpu_util += executado
            tcb.restante_passo_atual -= executado
            if tcb.restante_passo_atual == 0:
                # a fatia acabou neste mesmo instante: o passo já está completo
                tcb.contador_programa += 1
        
        # Cancela evento de FIM_FATIA se existe
        if self.evento_fim_fatia is not None:
            self.simulacao.fila_eventos.cancelar(self.evento_fim_fatia)
            self.evento_fim_fatia = None
        
        self.simulacao.log.registrar(
            clock,
            "PREEMPCAO",
            f"thread={tcb.nome}",
            f"{causa}"
        )
        
        tcb.mudar_estado(
            Estado.PRONTO, f"preempcao ({causa})", clock, self.simulacao.log
        )
        
        self.escalonador.tornar_pronto(
            tcb, clock, self.simulacao.log, f"preempcao ({causa})",
            ja_pronto=True
        )
        
        self.em_execucao = None
        tcb.processo.sincronizar_estado_pcb(clock, self.simulacao.log)
        
        self._despachar()
    
    def bloquear(self, tcb, causa):
        """API pública: bloqueia uma thread.
        
        Args:
            tcb: thread a bloquear
            causa: motivo do bloqueio
        """
        clock = self.simulacao.relogio.agora
        
        tcb.mudar_estado(Estado.BLOQUEADO, causa, clock, self.simulacao.log)
        
        self.simulacao.log.registrar(
            clock,
            "BLOQUEIO",
            f"thread={tcb.nome}",
            f"{causa}"
        )
        
        # Libera CPU
        if self.em_execucao == tcb:
            self.em_execucao = None
            if self.evento_fim_fatia is not None:
                self.simulacao.fila_eventos.cancelar(self.evento_fim_fatia)
                self.evento_fim_fatia = None
        
        tcb.processo.sincronizar_estado_pcb(clock, self.simulacao.log)
        
        self._despachar()
    
    def desbloquear(self, tcb, causa):
        """API pública: desbloqueia uma thread.
        
        Args:
            tcb: thread a desbloquear
            causa: motivo do desbloqueio
        """
        clock = self.simulacao.relogio.agora
        
        self.escalonador.tornar_pronto(
            tcb, clock, self.simulacao.log, causa
        )
        
        self.simulacao.log.registrar(
            clock,
            "DESBLOQUEIO",
            f"thread={tcb.nome}",
            f"{causa}"
        )
        
        tcb.processo.sincronizar_estado_pcb(clock, self.simulacao.log)
        
        # Se CPU livre, despacha
        if self.em_execucao is None and not self.trocando:
            self._despachar()
        # Se há thread executando, verifica preempção
        elif self.em_execucao is not None:
            proxima = self.escalonador.espiar_proximo()
            if proxima and self.escalonador.deve_preemptar(self.em_execucao, proxima):
                self._preemptar(causa="preempcao por prioridade")
    
    def _finalizar(self, tcb):
        """Finaliza uma thread."""
        clock = self.simulacao.relogio.agora
        
        tcb.mudar_estado(
            Estado.FINALIZADO, "fim dos passos", clock, self.simulacao.log
        )
        
        tcb.instante_fim = clock
        
        self.simulacao.log.registrar(
            clock,
            "FINALIZACAO",
            f"thread={tcb.nome}",
            f"{tcb.nome} finalizada"
        )
        
        # Verifica se todas as threads do processo terminaram
        if tcb.processo.todas_threads_finalizadas():
            for rotulo, descritor in list(tcb.pcb.tabela_arquivos_abertos.items()):
                self.arquivos.fechar(descritor)
                self.simulacao.log.registrar(
                    clock, "ARQ_FECHAR",
                    f"arquivo={self.arquivos.caminho_de(descritor.no)}, "
                    f"rotulo={rotulo}, automatico=sim",
                    "descritor fechado na finalizacao do processo"
                )
            tcb.pcb.tabela_arquivos_abertos.clear()
            tcb.processo.encerrar(clock, self.simulacao.log)
        else:
            tcb.processo.sincronizar_estado_pcb(clock, self.simulacao.log)
        
        # Libera CPU
        self.em_execucao = None
        if self.evento_fim_fatia is not None:
            self.simulacao.fila_eventos.cancelar(self.evento_fim_fatia)
            self.evento_fim_fatia = None
        
        self._despachar()
    
    def executar(self):
        """Executa a simulação.
        
        Returns:
            Metricas calculadas ao final
        
        Levanta:
            RuntimeError se houver thread travada no final
        """
        self.simulacao.executar()
        
        # Verifica se há thread travada
        for pid, processo in self.processos.items():
            for tcb in processo.pcb.threads:
                if tcb.estado != Estado.FINALIZADO:
                    raise RuntimeError(
                        f"{tcb.nome} do processo {pid} nao finalizou "
                        f"(estado: {tcb.estado.value})"
                    )
        
        return Metricas(self)
