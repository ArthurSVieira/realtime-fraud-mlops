# RFC-0001: Real-Time Fraud Detection Platform

- **Status:** Draft
- **Autor:** Arthur
- **Data:** 2026-10-21

---

## 1. Contexto e Escopo de Negócio

### 1.1 Perspectiva de Atuação (PSP)
O sistema opera sob a perspectiva de um **PSP (Payment Service Provider)**, a fim de tratar as demandas de todos os envolvidos no processo da transação, entendendo a taxa de ganhos (*take-rate*) e as penalidades das bandeiras.

### 1.2 Escopo de Decisão (`APPROVE` vs. `BLOCK`)
Adota-se uma decisão binária de `APPROVE` / `BLOCK` por tratar de um volume reduzido de operações neste escopo e porque a alternativa da revisão manual adiciona latência, custos e mais complexidade, visto que um dos focos é o *Real-Time Streaming*. Além disso, ao adotar um SLA de `200ms`, torna-se inviável usar a verificação humana.

---

## 2. Matriz de Custo Financeiro e Métricas de Sucesso

### 2.1 Definição de Classes e Erros
- **Classe Positiva (`1`):** Transação Fraudulenta.
- **Classe Negativa (`0`):** Transação Legítima.

| Decisão vs. Realidade | Fraude (`1`) | Legítima (`0`) |
| :--- | :--- | :--- |
| **Bloquear (`1`)** | **TP (True Positive):** Fraude evitada (`R$ 0,00`) | **FP (False Positive):** Falso bloqueio (Perda de margem + atrito) |
| **Aprovar (`0`)** | **FN (False Negative):** Chargeback (`100% * Vi + Multa`) | **TN (True Negative):** Venda aprovada (`R$ 0,00`) |

### 2.2 Equações de Custo por Transação (`Vi`)

Onde `Vi` representa o valor monetário da transação `i` em reais (`R$`):

- **Custo de Falso Positivo (`C_FP`):**
  > **`C_FP(Vi) = 0.05 * Vi + R$ 10,00`**
  > *(Perda de 5% de take-rate/margem + R$ 10,00 de custo médio ponderado de atrito/risco de churn diluído).*

- **Custo de Falso Negativo (`C_FN`):**
  > **`C_FN(Vi) = 1.00 * Vi + R$ 70,00`**
  > *(Perda de 100% do valor da transação + R$ 70,00 de fee de chargeback).*

### 2.3 Métricas de Negócio e Guardrails
- **North Star Metric (Métrica Financeira):** A métrica principal será a **Economia Líquida (*Net Savings*)**, medindo quanto o modelo economizou em relação a aprovar todas as transações.
- **Guardrail de Produto (Restrição Operacional):** A taxa de Falsos Positivos deve ser mantida abaixo de `1.5%`, pois bloquear mais que isso gera abandono da plataforma pelos lojistas.

### 2.4 Métricas Técnicas de Machine Learning
- **Métricas Principais:** `PR-AUC` e `Recall @ FPR <= 1.5%`.
- **Por que não utilizar Acurácia ou ROC-AUC isoladamente:** Em sistemas reais, menos de 1% das compras são fraudes, o que causa um desbalanceamento severo das classes. Assumindo que 0,5% dos pedidos são fraudes, um modelo que aprova tudo teria 99,5% de acurácia, mas perderia todo o dinheiro, e a `ROC-AUC` também ficaria inflada porque o número de Verdadeiros Negativos é gigante; por isso utiliza-se a `PR-AUC`.

---

## 3. Requisitos Não-Funcionais (SLAs, Latência e Resiliência)

### 3.1 SLA de Latência e Orçamento (Latency Budget)
- **SLA Global de Resposta:** `p99 <= 200ms` e `p50 <= 50ms`.
- **Por que medir pelo p99 e não pela média:** Usar apenas o `p50` (ou a média) pode enganar certas avaliações: apesar de um bom `p50`, o sistema pode ter 1% das requisições demorando `800ms`. Por se tratar de um sistema de detecção de fraude em tempo real, usar o `p99` torna-se muito importante, pois mesmo as transações 1% mais lentas podem causar perdas financeiras e problemas de confiabilidade.

| Componente | Esperado (p50) | Máximo (p99) | Responsabilidade |
| :--- | :---: | :---: | :--- |
| API / FastAPI + Pydantic | 10ms | 35ms | Recebimento HTTP, parsing JSON e validação de schema |
| Feature Store Online (Redis) | 5ms | 25ms | Leitura em memória das features quentes e frias |
| Inferência ML (LightGBM) | 15ms | 60ms | Montagem do vetor de features e predição em CPU |
| Pós-processamento + Log Async | 5ms | 20ms | Threshold de custo e envio de log não-bloqueante |
| Margem de Segurança (Buffer) | — | 60ms | Folga para jitter de rede e Garbage Collection |
| **TOTAL** | **35ms** | **200ms** | **SLA Global** |

### 3.2 SLA de Atualização de Features (Streaming Freshness)
- **Freshness SLA:** `< 2 segundos (p99)` entre o evento chegar no broker e a feature estar atualizada no Redis.
- **Justificativa:** Em ataques de rajada (*card testing*), o fraudador dispara dezenas de compras em poucos segundos; se o contador dos últimos 5 minutos demorar para atualizar no Redis, todas as compras passam antes do modelo perceber.

### 3.3 Throughput e Capacidade
- **Ambiente Local (Docker single-node):** 50 a 100 TPS, 300 TPS em pico.
- **Justificativa da meta local:** Para simular 10.000 TPS, vazão estimada de processadoras de pagamentos do mundo real, seria necessário um cluster com dezenas de máquinas.
- **Escalabilidade em Produção:** Como a API FastAPI é *stateless* e o Kafka/Redpanda é particionado, podemos aumentar as réplicas para escalar linearmente até `5.000+ TPS` em produção.

### 3.4 Disponibilidade e Estratégia de Fallback (Circuit Breaker)
- **Cenários de falha cobertos:** Redis fora do ar / *Timeouts*.
- **Por que não Fail-Closed total (bloquear tudo):** Se todos forem bloqueados, perdemos as 99,5% de transações honestas.
- **Por que não Fail-Open total (aprovar tudo):** Se tudo for aprovado, é possível aproveitar a janela para passar transações fraudulentas.
- **Estratégia adotada (Graceful Degradation):** Timeout de `30ms` no Redis, *circuit breaker* abre, regra heurística *stateless* em memória usando só os dados do *payload* e cache local por instância.
- **Regra heurística de contingência:**

| Prioridade | Condição (dados do próprio payload) | Decisão | Justificativa |
| :---: | :--- | :---: | :--- |
| 1 | Compra acima de R$ 1.500, feita de madrugada, em país estrangeiro | `BLOCK` | Taxa de fraude estimada do segmento > `p* (~5%)` *(hipótese a validar na Fase 1)* |
| 2 | Valor da compra ou soma acumulada do cartão no cache local em memória acima de R$ 2.000 | `BLOCK` | Evita janela para fraudes limitando a exposição por réplica |
| 3 | `DEFAULT` | `APPROVE` | Para uma compra normal, bloquear dá mais prejuízo do que aprovar |

## 4. Arquitetura do Sistema (Hot Path, Cold Path & Serving)

### 4.1 Diagrama de Arquitetura (Fluxo End-to-End)

```mermaid
flowchart LR
    Client["Cliente / Simulador"] -->|"1. HTTP POST (< 200ms)"| API["FastAPI Inference Service"]
    API -->|"2. Leitura O(1) (< 25ms)"| Redis[("Redis - Online Feature Store")]
    API -->|"3. Carrega modelo"| MLflow[("MLflow Model Registry")]
    API -->|"4. Log / Evento Async"| Broker["Kafka"]

    subgraph HotPath ["Hot Path (Streaming < 2s)"]
        Broker --> Stream["Stream Processor (Spark)"]
        Stream -->|"Atualiza janelas 5m/1h"| Redis
    end

    subgraph ColdPath ["Cold Path (Batch & Treino)"]
        Broker --> Storage[("Parquet + DuckDB - Offline Store")]
        Storage -->|"Point-in-Time Join"| Train["Treino LightGBM + Optuna"]
        Train -->|"Registra artefatos"| MLflow
        Storage -->|"Materialização diária (6m)"| Redis
    end

    subgraph Observability ["Observabilidade (MLOps)"]
        Storage --> Drift["Evidently AI (Data/Concept Drift)"]
        API --> Dash["Grafana / Streamlit"]
    end
```

### 4.2 Separação de Caminhos (Hot Path vs. Cold Path)
- **Hot Path (Streaming em Tempo Real):** Contagem de transações do cartão nos últimos 5 minutos (tx_count_5m) e soma do valor gasto na última 1 hora (amount_sum_1h). Essas features capturam ataques de velocidade (card testing ou rajadas de compras fraudulentas após clonagem), exigindo atualização contínua via streaming com freshness inferior a 2 segundos para bloquear a sequência logo na segunda ou terceira tentativa.

- **Cold Path (Batch Histórico):** Ticket médio de gastos do usuário nos últimos 90 dias (avg_ticket_90d) e proporção de transações aprovadas fora do estado de residência nos últimos 6 meses (out_of_state_ratio_180d). Calcular agregações sobre meses de histórico exigiria varreduras massivas de I/O em milhões de registros a cada requisição, estourando o orçamento de latência; por isso, são computadas em lote (DuckDB/Parquet) e pré-carregadas no Redis.

### 4.3 Prevenção de Data Leakage e Training-Serving Skew
- **Point-in-Time Correctness (Evitando Data Leakage):** Suponha que um usuário realize três compras: R$ 50 às 10:00, R$ 100 às 10:02 e R$ 5.000 (fraude) às 10:04. Um JOIN relacional comum pelo `user_id` associaria à compra das 10:00 o valor acumulado final do dia (R$ 5.150), fazendo o modelo aprender com informações que ainda não existiam naquele instante. O Point-in-Time Join (`ASOF JOIN` no DuckDB) garante que, para cada transação no instante `t`, sejam recuperadas apenas as features com timestamp estritamente menor que o da transação (ex: às 10:02, o acumulado visível é estritamente R$ 50).

- **Unificação Online/Offline (Evitando Training-Serving Skew):** As definições de esquema, tipos e nomes das features são centralizadas em contratos compartilhados (Pydantic) e alimentam tanto o pipeline offline (Parquet/DuckDB) quanto a escrita na Online Store (Redis). Como a API consome diretamente os vetores pré-materializados no Redis em vez de reimplementar regras de agregação no código da requisição, elimina-se a divergência entre a lógica usada no treinamento e a executada em produção.

### 4.4 Desacoplamento Síncrono vs. Assíncrono
- No caminho crítico síncrono, a API FastAPI realiza exclusivamente operações de baixa latência: lê o vetor de features pré-computado no Redis (1–2 ms) e executa a inferência do LightGBM em memória (5 ms), garantindo resposta determinística bem abaixo do teto de p99 < 200 ms. A persistência do evento transacional e o disparo do recálculo das janelas de streaming ocorrem de forma assíncrona via publicação não-bloqueante no Apache Kafka, evitando que operações de disco, I/O de rede pesado ou backpressure dos consumidores bloqueiem os workers HTTP da API.