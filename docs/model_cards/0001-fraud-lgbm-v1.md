# Model Card — `fraud-lgbm-v1`

- **Versão:** v1.0.0 (Calibrated LightGBM)
- **Autor:** Arthur
- **Data:** 2026-12-08
- **Experimento MLflow:** `realtime-fraud-detection` (`lgbm_v1_calibrated`)

---

## 1. Propósito e Escopo
- **Objetivo:** Classificação binária em tempo real (`APPROVE` / `BLOCK`) de transações de cartão de crédito sob a perspectiva de um PSP (`p99 <= 200ms`).
- **Dados de Treino:** Dataset sintético (`data/processed/features_offline.parquet`, 100.935 transações, 90 dias, taxa de fraude 1,63%) gerado conforme [ADR-0001](../adr/0001-data-generation-strategy.md).
- **Validação:** Split estritamente cronológico (*Out-of-Time*): 70% Treino / 15% Validação (Calibração Isotônica) / 15% Teste.

## 2. Features Utilizadas (12 Features — Point-in-Time)
- **Hot Path (Streaming):** `tx_count_5m`, `amount_sum_1h`, `dist_from_last_tx_km`, `speed_kmh`
- **Cold Path (Batch):** `avg_ticket_30d`, `amount_to_avg_ticket_ratio`, `foreign_tx_ratio_30d`
- **Payload (Stateless):** `amount`, `is_different_country`, `is_ecommerce`, `hour_sin`, `hour_cos`

## 3. Resultados no Conjunto de Teste (*Out-of-Time*)

| Métrica | Benchmark (Raw Only / Colab) | `fraud-lgbm-v1` (Threshold 0.5) | `fraud-lgbm-v1` (Regra Custo RFC) |
| :--- | :---: | :---: | :---: |
| **PR-AUC** | ~0.52 | 0.8031 | **0.8031** |
| **ROC-AUC** | ~0.77 | 0.9799 | **0.9799** |
| **Recall @ FPR <= 1.5%** | — | 80.77% | **80.77%** |
| **Recall Operacional** | ~54% | 75.48% | **77.40%** |
| **FPR (Guardrail <= 1.5%)** | — | 0.07% | **0.19%** ✅ |
| **Net Savings (R$)** | — | R$ 103.912,05 | **R$ 106.011,05** (+R$ 2.099) |

## 4. Explicabilidade (SHAP) e Limitações
- **Principais Drivers (SHAP):**
  1. `amount_to_avg_ticket_ratio` *(Cold Path — desvio em relação ao ticket médio histórico)*
  2. `amount` *(Payload — valor absoluto da transação)*
  3. `hour_cos` *(Payload — padrão cíclico de horário / madrugada)*
  4. `speed_kmh` *(Hot Path + Geo — detecção de impossible travel)*

![SHAP Summary Plot](../../reports/shap_summary.png)

- **Limitações Conhecidas:**
  - *Simulation Bias:* treinado em dados sintéticos; precisa de recalibração em dados reais.
  - *Subtle Fraud:* fraudes discretas no país doméstico com valor próximo ao ticket médio permanecem difíceis de separar (~20% de FN), exigindo features adicionais de dispositivo/IP em versões futuras.
- **Fallback e Monitoramento:** Em caso de indisponibilidade do Redis ou *stale features*, aciona-se o *Circuit Breaker* da RFC-0001; o monitoramento contínuo de *Data/Concept Drift* será executado via **Evidently AI** (Fase 4).