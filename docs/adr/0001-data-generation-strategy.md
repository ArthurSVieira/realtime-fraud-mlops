# ADR-0001: Estratégia de Geração de Dados e Schema de Eventos

- **Status:** Accepted
- **Autor:** Arthur
- **Data:** 2026-10-30

---

## 1. Contexto
Precisamos de uma fonte de dados de transações de cartão de crédito que suporte simultaneamente:
1. Treinamento offline com histórico de longo prazo (Cold Path / Batch).
2. Cálculo de agregações em janelas temporais curtas por entidade em tempo real (Hot Path / Streaming).
3. Simulação de ataques de fraude realistas e injeção controlada de *Concept/Data Drift* na Fase 4.

## 2. Opções Consideradas

### Opção A: Dataset Kaggle ULB (`V1..V28`)
- **Prós:** Dados reais de transações bancárias.
- **Contras:** As colunas foram anonimizadas via PCA e não existe coluna `card_id` ou `user_id`, logo não seria possível calcular quantas compras foram feitas em determinado intervalo de tempo. Além disso, não temos informações para calcular a localização geográfica da transação ou da loja.

### Opção B: Dataset Público Estático (IEEE-CIS)
- **Prós:** Grande volume e variedade de atributos.
- **Contras:** As colunas mascaradas fazem com que, se a API precisar cruzar dados da requisição com o CSV, haja um custo computacional elevado para recuperar o estado da transação. Como o CSV é estático, qualquer alteração estrutural exige a recarga do cache. Além disso, ao tentar injetar *drift* estatístico em colunas mascaradas, corremos o risco de inserir ruído cego em colunas críticas sem significado de negócio claro.

### Opção C: Gerador Sintético Baseado em Perfis (Batch + Streaming)
- **Prós:** Ao construirmos um simulador determinístico, temos total controle sobre os atributos das transações (`user_id`, `card_id`, `merchant_id`, `amount`, `timestamp`, `lat/lon`, `country`, `category`, `device_id`). Podemos gerar tanto o *Batch* do histórico quanto o *Streaming* contínuo, programar cenários reais de ataque e escalar o volume simulando uma *Black Friday*.
- **Contras:** Risco de gerar padrões artificiais/fáceis demais se não houver sobreposição entre classes.

## 3. Decisão
Escolhemos a **Opção C (Gerador Sintético Baseado em Perfis)**.
Para evitar um dataset artificialmente fácil, o gerador implementará **variedade comportamental (sobreposição de classes)**:
- Clientes honestos que viajam para o exterior ou compram uma TV de `R$ 4.000` de madrugada (parece fraude, mas é `is_fraud = 0`).
- Fraudadores discretos que fazem compras de `R$ 80` no mesmo bairro da vítima (parece compra normal, mas é `is_fraud = 1`).
É essa variedade que obriga o LightGBM a combinar *Hot Path* + *Cold Path* para tomar uma decisão inteligente.

## 4. Contrato de Dados Brutos (Raw Transaction Schema)
É importante distinguir **dados brutos do evento** (que chegam no *payload* da transação) de **features agregadas** (como valor acumulado, que serão calculadas pelo pipeline de *Streaming* / *Feature Store*).

O evento bruto conterá:
- **Identificadores:** `transaction_id`, `card_id`, `user_id`, `merchant_id`
- **Dados Monetários e Temporais:** `amount`, `timestamp`
- **Contexto Geográfico e Lojista:** `lat`, `lon`, `country`, `card_country`, `mcc`
- **Target (Apenas Offline/Avaliação):** `is_fraud` (`0` ou `1`).

## 5. Consequências
- **Positivas:**
  - **Privacidade:** Não dependemos de dados reais sigilosos (zero PII).
  - **Batch + Streaming:** O mesmo gerador sustenta as duas abordagens de dados sem divergência de schema.
  - **Teste de MLOps:** Podemos injetar novos padrões de fraude sob demanda e verificar se o monitoramento de *drift* continua funcionando.
- **Negativas / Trade-offs:**
  - **Engenharia inicial adicional:** Temos que programar e calibrar o script gerador de dados antes de treinar o modelo de *Machine Learning*.
  - **Simulation Bias:** Dados sintéticos são uma aproximação matemática; logo, nunca terão 100% da complexidade caótica de transações do mundo real, e as métricas do nosso modelo valem dentro do ecossistema simulado.