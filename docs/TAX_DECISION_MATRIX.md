# Matriz de Decisão Tributária
(TAX_DECISION_MATRIX)

Este documento define as regras tributárias utilizadas pelo motor de cálculo
do sistema de Inteligência Tributária em Compras.

O objetivo desta matriz NÃO é reproduzir 100% da legislação fiscal brasileira,
mas sim estimar com alta precisão o impacto tributário no custo real de aquisição.

A matriz cobre aproximadamente 80%–90% dos cenários comuns de compras.

---

# Variáveis Utilizadas

As regras tributárias são determinadas pela combinação das seguintes variáveis:

- tipo_operacao
- perfil_produto
- regime_empresa
- regime_fornecedor
- estado_origem
- estado_destino

---

# Tipos de Operação

Valores possíveis:

INTERNA  
INTERESTADUAL

Importação será tratada em versão futura.

---

# Perfis Tributários de Produto

Os produtos devem ser classificados em um dos seguintes perfis:

NORMAL  
ST  
MONOFASICO  
ISENTO

A classificação normalmente é baseada na NCM.

---

# Regimes Tributários da Empresa

LUCRO_REAL  
LUCRO_PRESUMIDO  
SIMPLES

---

# Regimes Tributários do Fornecedor

LUCRO_REAL  
LUCRO_PRESUMIDO  
SIMPLES

---

# Matriz de Regras

| Regra | Operação | Produto | Regime Fornecedor | Crédito ICMS | Crédito PIS | Crédito COFINS | Aplica ST | Observação |
|------|----------|---------|------------------|--------------|-------------|---------------|-----------|-----------|
1 | INTERNA | NORMAL | LUCRO_REAL/PRESUMIDO | SIM | DEPENDE REGIME EMPRESA | DEPENDE REGIME EMPRESA | NÃO | regra padrão |
2 | INTERESTADUAL | NORMAL | LUCRO_REAL/PRESUMIDO | SIM | DEPENDE REGIME EMPRESA | DEPENDE REGIME EMPRESA | NÃO | ICMS interestadual |
3 | INTERNA | NORMAL | SIMPLES | NÃO | NÃO | NÃO | NÃO | fornecedor simples |
4 | INTERESTADUAL | NORMAL | SIMPLES | NÃO | NÃO | NÃO | NÃO | fornecedor simples |
5 | INTERNA | ST | QUALQUER | NÃO | DEPENDE REGIME EMPRESA | DEPENDE REGIME EMPRESA | SIM | calcular ICMS ST |
6 | INTERESTADUAL | ST | QUALQUER | NÃO | DEPENDE REGIME EMPRESA | DEPENDE REGIME EMPRESA | SIM | calcular ST com IVA |
7 | INTERNA | MONOFASICO | QUALQUER | SIM | NÃO | NÃO | NÃO | PIS/COFINS zero |
8 | INTERESTADUAL | MONOFASICO | QUALQUER | SIM | NÃO | NÃO | NÃO | monofásico |
9 | INTERNA | ISENTO | QUALQUER | NÃO | NÃO | NÃO | NÃO | sem tributação |
10 | INTERESTADUAL | ISENTO | QUALQUER | NÃO | NÃO | NÃO | NÃO | sem tributação |

---

# Regras de Crédito PIS/COFINS

| Regime Empresa | Crédito PIS | Crédito COFINS |
|----------------|-------------|---------------|
LUCRO_REAL | SIM | SIM |
LUCRO_PRESUMIDO | NÃO | NÃO |
SIMPLES | NÃO | NÃO |

---

# Regras de ICMS Simplificadas

Para fins de análise de compras:

Operação INTERNA  
→ utilizar alíquota interna do estado destino (ex: 18%)

Operação INTERESTADUAL  
→ utilizar alíquota interestadual padrão (12% ou 7%)

Na primeira versão do sistema pode-se considerar 12%.

---

# Regra de Substituição Tributária (ST)

Se perfil_produto = ST:

base_ST = preço × (1 + IVA)

ICMS_total = base_ST × alíquota_ICMS_destino

ICMS_próprio = preço × alíquota_ICMS_origem

ICMS_ST = ICMS_total − ICMS_próprio

ICMS_ST é considerado imposto não recuperável.

---

# Regra de Monofásico

Se perfil_produto = MONOFASICO:

crédito_PIS = 0  
crédito_COFINS = 0  

ICMS permanece normal.

---

# Regra de Fornecedor Simples Nacional

Se regime_fornecedor = SIMPLES:

crédito_ICMS = 0  
crédito_PIS = 0  
crédito_COFINS = 0  

---

# Cálculo do Crédito Fiscal

crédito_total =

crédito_ICMS  
+ crédito_PIS  
+ crédito_COFINS

---

# Imposto Não Recuperável

imposto_nao_recuperável =

ICMS_ST  
+ impostos sem crédito

---

# Cálculo do Custo Real

custo_real =

preço  
+ imposto_nao_recuperável  
− crédito_total

---

# Objetivo do Cálculo

O custo_real é utilizado para:

- comparação entre fornecedores
- cálculo de economia tributária
- cálculo do IET (Índice de Eficiência Tributária)
- geração de insights de compras