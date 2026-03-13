# CLAUDE.md
Memória arquitetural do projeto de Inteligência Tributária em Compras.

Este arquivo fornece contexto para agentes de IA (Claude, Codex, Cursor etc)
sobre como o sistema funciona, quais são suas convenções e como evoluir o
projeto sem quebrar a arquitetura.

Este documento deve ser lido antes de qualquer geração de código.

---

# Visão do Sistema

Este projeto implementa um sistema de **Inteligência Tributária aplicada a Compras**.

O objetivo é calcular o impacto tributário de cada item de cotação e transformar
essa informação em **insights para decisão de compras**.

O sistema NÃO tem como objetivo realizar apuração fiscal oficial.

Ele calcula **estimativas de custo tributário** para comparar fornecedores.

Principais objetivos:

- calcular custo real de aquisição
- identificar economia tributária
- comparar fornecedores
- gerar insights para compras

---

# Arquitetura Geral

O sistema é dividido em duas camadas principais.

## 1. Tax Engine

Responsável por calcular o impacto tributário da operação.

Entrada:

- produto
- NCM
- estado origem
- estado destino
- regime tributário empresa
- regime tributário fornecedor
- preço

Saída:

- crédito fiscal estimado
- imposto não recuperável
- custo real

---

## 2. Tax Intelligence Layer

Responsável por transformar o resultado tributário em insights de compras.

Exemplos:

- IET (Índice de Eficiência Tributária)
- economia tributária
- ranking de fornecedores
- análise de seletividade fiscal

---

# Estrutura do Projeto

apps/

compras  
modelos de cotação e fornecedores

tax_engine  
motor de cálculo tributário

tax_intelligence  
camada de inteligência de compras

docs  
documentação arquitetural

---

# Estrutura da Tax Engine

tax_engine/

domain  
contexto_tributario.py  
regra_tributaria.py  
resultado_tributario.py  

services  
resolvedor_regras.py  
calculadora_impostos.py  
calculadora_custo.py  

profiles  
perfil_tributario_produto.py

---

# Fluxo de Execução

cotacao_item  
↓  
ContextoTributario  
↓  
ResolvedorRegras  
↓  
CalculadoraImpostos  
↓  
CalculadoraCusto  
↓  
ResultadoTributario  
↓  
Tax Intelligence

---

# Convenções de Código

Todo o código deve ser escrito em **Português (PT-BR)**.

Nunca utilizar nomes de métodos em inglês.

## Classes

PascalCase

Exemplo:

ContextoTributario  
CalculadoraCusto  
ResolvedorRegras  

---

## Métodos

snake_case em português.

Exemplo:

calcular_credito_icms()  
calcular_imposto_nao_recuperavel()  
resolver_regra_tributaria()  

---

## Variáveis

snake_case em português.

Exemplo:

estado_origem  
estado_destino  
regime_fornecedor  
credito_total  

---

# Regras Tributárias

As regras tributárias são definidas no documento:

docs/TAX_DECISION_MATRIX.md

Esse documento define:

- perfis tributários de produto
- regras de crédito
- cálculo de substituição tributária
- cálculo simplificado de impostos

Claude nunca deve inventar novas regras tributárias sem atualizar
TAX_DECISION_MATRIX.md.

---

# Perfis Tributários de Produto

Os produtos devem ser classificados em um dos seguintes perfis:

NORMAL  
ST  
MONOFASICO  
ISENTO

Essa classificação normalmente é derivada da NCM.

---

# Tipos de Operação

INTERNA  
INTERESTADUAL

Importação será implementada em fase futura.

---

# Regimes Tributários

Empresa:

LUCRO_REAL  
LUCRO_PRESUMIDO  
SIMPLES

Fornecedor:

LUCRO_REAL  
LUCRO_PRESUMIDO  
SIMPLES

---

# Fórmula Central do Sistema

Todo cálculo do sistema converge para:

custo_real =

preço  
+ imposto_nao_recuperavel  
- credito_total

---

# O que NÃO faz parte da versão inicial

Para manter simplicidade, os seguintes cenários não são tratados na V1:

- DIFAL
- FCP
- benefícios fiscais regionais
- crédito presumido
- regimes especiais
- importação

Esses cenários serão tratados em versões futuras.

---

# Princípios Arquiteturais

## Separação de responsabilidades

Nunca misturar:

- cálculo tributário
- lógica de compras
- persistência de dados

---

## Regras nunca devem ficar espalhadas no código

Toda regra deve passar pelo:

ResolvedorRegras

---

## Contexto sempre explícito

Todo cálculo deve receber um objeto:

ContextoTributario

Isso evita dependências ocultas.

---

# Evolução do Sistema

O roadmap do projeto está definido em:

docs/ROADMAP.md

---

# Como Claude deve trabalhar neste projeto

Antes de gerar código, Claude deve:

1. Ler CLAUDE.md
2. Ler ARCHITECTURE.md
3. Ler TAX_DECISION_MATRIX.md

---

Claude deve:

- seguir estritamente as convenções de código
- escrever métodos em português
- respeitar separação de camadas
- não adicionar lógica tributária fora do Tax Engine

---

# Padrões de Refatoração

Quando modificar código existente:

- preservar nomes de domínio
- preservar separação de camadas
- evitar duplicação de regras tributárias

---

# Objetivo Final do Sistema

Criar uma plataforma capaz de:

- calcular impacto tributário de cotações
- identificar economia potencial
- melhorar decisões de compra
- gerar inteligência tributária aplicada ao procurement