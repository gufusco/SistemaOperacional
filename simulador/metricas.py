class Metricas:
    """Métricas calculadas ao final da simulação."""
    
    def __init__(self, sistema):
        """Calcula as métricas a partir do sistema após simulação.
        
        Args:
            sistema: instância de Sistema após executar()
        """
        self.sistema = sistema
        self._calcular()
    
    def _calcular(self):
        """Calcula todas as métricas."""
        tempo_total = self.sistema.simulacao.relogio.agora
        self.tempo_total = tempo_total if tempo_total > 0 else 0
        
        # Métricas por thread e por processo
        self.metricas_threads = {}
        self.metricas_processos = {}
        
        for pid, processo in self.sistema.processos.items():
            threads_do_proc = []
            for tcb in processo.pcb.threads:
                retorno = tcb.instante_fim - tcb.instante_chegada
                resposta = (tcb.instante_primeira_cpu - tcb.instante_chegada
                           if tcb.instante_primeira_cpu is not None else -1)
                
                self.metricas_threads[tcb.id] = {
                    "thread_id": tcb.id,
                    "processo_id": pid,
                    "retorno": retorno,
                    "espera": tcb.tempo_espera_total,
                    "resposta": resposta,
                }
                threads_do_proc.append((tcb, retorno, resposta))
            
            # Métricas do processo (agregadas das threads)
            if threads_do_proc:
                retorno_proc = processo.instante_fim - processo.chegada
                espera_proc = sum(tcb.tempo_espera_total for tcb, _, _ in threads_do_proc)
                resposta_proc = min((r for _, _, r in threads_do_proc if r >= 0), default=-1)
                
                self.metricas_processos[pid] = {
                    "processo_id": pid,
                    "retorno": retorno_proc,
                    "espera": espera_proc,
                    "resposta": resposta_proc,
                }
        
        # Globais
        tempo_cpu_util = sum(tcb.tempo_cpu_util for p in self.sistema.processos.values()
                            for tcb in p.pcb.threads)
        
        self.tempo_cpu_util = tempo_cpu_util
        self.utilizacao_cpu = (tempo_cpu_util / self.tempo_total 
                               if self.tempo_total > 0 else 0)
        
        # Sobrecarga de troca de contexto
        self.trocas_contexto = self.sistema.trocas_contexto
        self.tempo_troca_total = self.sistema.tempo_troca_total
        self.sobrecarga_troca = self.tempo_troca_total
        self.utilizacao_sobrecarga = (self.tempo_troca_total / self.tempo_total
                                     if self.tempo_total > 0 else 0)
        
        # Throughput
        processos_concluidos = len([p for p in self.sistema.processos.values()
                                   if p.instante_fim is not None])
        self.throughput = (processos_concluidos / self.tempo_total
                          if self.tempo_total > 0 else 0)
        
        # Referencias e faltas de pagina contabilizadas pelo gerenciador.
        self.referencias_totais = self.sistema.memoria.referencias_totais
        self.faltas_pagina = self.sistema.memoria.faltas_pagina
        self.taxa_faltas = (self.faltas_pagina / self.referencias_totais
                            if self.referencias_totais else 0.0)

        self.utilizacao_dispositivos = {}
        # Utilização de dispositivos (vazia por enquanto)

        # Calcula utilizacao de dispositivos
        for nome, dispositivo in self.sistema.dispositivos.items():
            utilizacao = (dispositivo.tempo_ocupado / self.tempo_total
                         if self.tempo_total > 0 else 0)
            self.utilizacao_dispositivos[nome] = round(utilizacao, 4)
    
    def como_dict(self):
        """Retorna as métricas como dicionário JSON-serializável."""
        return {
            "tempo_total": self.tempo_total,
            "tempo_cpu_util": self.tempo_cpu_util,
            "utilizacao_cpu": round(self.utilizacao_cpu, 4),
            "trocas_contexto": self.trocas_contexto,
            "tempo_troca_total": self.tempo_troca_total,
            "sobrecarga_troca": self.sobrecarga_troca,
            "utilizacao_sobrecarga": round(self.utilizacao_sobrecarga, 4),
            "throughput": round(self.throughput, 4),
            "referencias_totais": self.referencias_totais,
            "faltas_pagina": self.faltas_pagina,
            "taxa_faltas": self.taxa_faltas,
            "metricas_threads": self.metricas_threads,
            "metricas_processos": self.metricas_processos,
            "utilizacao_dispositivos": self.utilizacao_dispositivos,
        }
    
    def como_texto(self):
        """Retorna relatório legível em português."""
        linhas = []
        linhas.append("=" * 70)
        linhas.append("RELATÓRIO DE MÉTRICAS")
        linhas.append("=" * 70)
        linhas.append("")
        
        # Globais
        linhas.append("MÉTRICAS GLOBAIS:")
        linhas.append(f"  Tempo total:              {self.tempo_total} u.t.")
        linhas.append(f"  Tempo CPU útil:           {self.tempo_cpu_util} u.t.")
        linhas.append(f"  Utilização CPU:           {self.utilizacao_cpu:.2%}")
        linhas.append(f"  Trocas de contexto:       {self.trocas_contexto}")
        linhas.append(f"  Tempo de troca total:     {self.tempo_troca_total} u.t.")
        linhas.append(f"  Sobrecarga de troca:      {self.sobrecarga_troca} u.t.")
        linhas.append(f"  Utilização sobrecarga:    {self.utilizacao_sobrecarga:.2%}")
        linhas.append(f"  Throughput:               {self.throughput:.4f} proc/u.t.")
        linhas.append(f"  Referências totais:       {self.referencias_totais}")
        linhas.append(f"  Faltas de página:         {self.faltas_pagina}")
        linhas.append(f"  Taxa de faltas:           {self.taxa_faltas:.2%}")
        linhas.append("  Utilização dos dispositivos:")
        for nome, utilizacao in sorted(self.utilizacao_dispositivos.items()):
            linhas.append(f"    {nome}: {utilizacao:.2%}")
        linhas.append("")
        
        # Por processo
        linhas.append("MÉTRICAS POR PROCESSO:")
        linhas.append("-" * 70)
        linhas.append(f"{'Proc':>4} {'Retorno':>10} {'Espera':>10} {'Resposta':>10}")
        linhas.append("-" * 70)
        for pid in sorted(self.metricas_processos.keys()):
            m = self.metricas_processos[pid]
            linhas.append(f"{pid:>4} {m['retorno']:>10} {m['espera']:>10} {m['resposta']:>10}")
        linhas.append("")
        
        # Por thread
        linhas.append("MÉTRICAS POR THREAD:")
        linhas.append("-" * 70)
        linhas.append(f"{'TID':>4} {'PID':>4} {'Retorno':>10} {'Espera':>10} {'Resposta':>10}")
        linhas.append("-" * 70)
        for tid in sorted(self.metricas_threads.keys()):
            m = self.metricas_threads[tid]
            linhas.append(
                f"{tid:>4} {m['processo_id']:>4} {m['retorno']:>10} "
                f"{m['espera']:>10} {m['resposta']:>10}"
            )
        linhas.append("")
        linhas.append("=" * 70)
        
        return "\n".join(linhas)
