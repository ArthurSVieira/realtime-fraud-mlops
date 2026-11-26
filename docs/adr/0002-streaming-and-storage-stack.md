# ADR-0002: Stack de Mensageria, Streaming, Feature Store e Modelagem

- **Status:** Accepted
- **Autor:** Arthur
- **Data:** 2026-11-25

---

## 1. Contexto
Precisamos definir as tecnologias concretas que sustentarão a Arquitetura Lambda (Hot Path em tempo real, Cold Path em batch, Feature Store Online/Offline e Serving) respeitando os SLAs da RFC-0001 (`p99 <= 200ms` na API e `freshness < 2s` no streaming) e maximizando aderência a padrões de mercado em produção.

## 2. Decisões e Trade-offs

### 2.1 Mensageria (Broker): Apache Kafka (KRaft) vs. Redpanda
- **Decisão:** Apache Kafka em modo KRaft (sem ZooKeeper).
- **Justificativa:**
  - **Padrão de Indústria e Ecossistema:** Ampla maturidade operacional, garantias sólidas de entrega (*at-least-once*) e compatibilidade nativa com conectores de streaming e armazenamento.
  - **Simplificação Operacional (KRaft):** A remoção do ZooKeeper elimina uma dependência distribuída crítica, reduzindo a latência de eleição de metadados e cortando o overhead de infraestrutura e memória em ambiente containerizado.
- **Trade-off aceito:** O Kafka exige tuning explícito de memória heap (KAFKA_HEAP_OPTS) e garbage collection para evitar pausas (stop-the-world) em ambientes com recursos limitados, ao contrário de brokers escritos em C++. Aceitamos esse custo operacional pela ubiquidade do Kafka em arquiteturas corporativas de dados.

### 2.2 Stream Processing (Hot Path): PySpark Structured Streaming vs. PyFlink vs. Bytewax
- **Decisão:** PySpark Structured Streaming.
- **Justificativa:** 

Semântica Temporal e Tolerância a Falhas: Suporte nativo a event-time processing, watermarking e checkpointing garantem consistência no cálculo de janelas mesmo diante de atrasos na rede ou reinicialização de workers.

Unificação Batch/Streaming: A mesma engine e API de transformação podem ser reaproveitadas tanto no fluxo contínuo quanto em reprocessamentos históricos (backfilling).
- **Trade-off aceito:** O Structured Streaming opera por micro-batches (na ordem de centenas de milissegundos a poucos segundos), não oferecendo processamento evento-a-evento sub-milissegundo.

### 2.3 Feature Store & Cold Path: DuckDB + Parquet + Redis vs. Feast
- **Decisão:** Arquitetura leve com **Parquet + DuckDB** (Offline Store / Batch) e **Redis** (Online Store), sem a camada de abstração do Feast.
- **Justificativa:** 


Baixa Latência e Expiração Nativa (Redis): Estruturas chave-valor em memória entregam leituras na casa de 1–2 ms, e o suporte nativo a TTL expira automaticamente janelas inativas sem exigir jobs de limpeza.

Performance Analítica e Point-in-Time Join (Parquet + DuckDB): O armazenamento colunar em Parquet reduz custos de I/O, enquanto o DuckDB executa consultas SQL vetorizadas e ASOF JOIN diretamente sobre os arquivos para alinhar timestamps de transações e features no treino, sem necessidade de manter um cluster de Data Warehouse ativo.
- **Trade-off aceito:** Sem um orquestrador como o Feast gerenciando automaticamente a sincronização entre as stores, a responsabilidade de garantir que os nomes, tipos e lógicas das features sejam idênticos no treino (DuckDB) e na inferência (Redis) recai sobre testes automatizados de contrato (Pydantic + Pytest) no pipeline de CI.

### 2.4 Modelagem, Serving e Observabilidade
- **Modelagem & Tracking:** LightGBM (baixa latência de inferência em CPU tabular) + Optuna + SHAP + MLflow.
- **Serving Online:** FastAPI (async, Pydantic, baixa latência).
- **Observabilidade:** Evidently AI (Data/Concept Drift) + Streamlit/Grafana.

## 3. Consequências
- **Positivas:** Do ponto de vista positivo, a arquitetura alcança um desacoplamento eficiente entre o caminho crítico de decisão e o processamento pesado, permitindo que a API em FastAPI leia features pré-computadas no Redis e execute a inferência do LightGBM em poucos milissegundos para garantir o SLA de latência p99 abaixo de 200 ms, mesmo sob picos de tráfego. Além disso, a escolha por Apache Kafka, PySpark, Parquet, DuckDB e MLflow alinha o sistema aos padrões consolidados do mercado financeiro, garantindo resiliência com capacidade de replay de eventos, consistência temporal livre de data leakage no treinamento via point-in-time joins e total auditabilidade das decisões de bloqueio através de explicabilidade com SHAP e versionamento no Model Registry.
- **Negativas / Riscos:** Por outro lado, essa robustez introduz um custo operacional e de recursos elevado, exigindo tuning explícito de memória das JVMs do Kafka e do Spark para evitar gargalos em ambientes containerizados locais de 16 GB de RAM, além de ser superdimensionada para cenários de baixo volume transacional. Arquiteturalmente, o sistema assume uma consistência eventual nas features comportamentais — já que o processamento por micro-batches do PySpark gera um atraso de poucos segundos até a atualização refletir no Redis — e transfere para a engenharia a responsabilidade de prevenir o desvio de esquema entre treino e inferência (online/offline skew) por meio de testes automatizados de contrato, devido à ausência de um framework dedicado de Feature Store.