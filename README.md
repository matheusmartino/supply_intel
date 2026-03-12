# SUPPLY INTEL

Sistema de inteligência de compras com análise tributária, ranking de fornecedores e dashboard executivo. Desenvolvido em Django, com suporte multi-tenant por empresa.

---

## Funcionalidades

- **Gestão de cotações** – criação, adição de itens e processamento automatizado
- **Motor financeiro** – calcula o desembolso real considerando IVA, reduções e crédito tributário estimado por NCM
- **Score de fornecedores** – ranking por desembolso total; melhor fornecedor sempre pontua 100
- **IET – Índice de Eficiência Tributária** – métrica composta (0–100) por item e histórico por fornecedor
- **Consolidação estratégica** – fornecedor vencedor, ranking geral com IET médio e economia por cotação
- **Inteligência tributária** – análise de impacto fiscal por produto e percentual de economia tributária
- **Dashboard executivo** – KPIs (cotações, itens, economia total) + 3 gráficos Chart.js
- **Upload em lote (CSV)** – importação de itens por planilha com relatório de erros por linha
- **Parametrização IET por empresa** – pesos e fatores de regime configuráveis; cada empresa define sua metodologia
- **Parametrização de NCM por empresa** – IVA, redução, seletivo, ST e monofásico configuráveis por tenant
- **Multi-tenant** – todos os dados isolados por `Empresa`; usuários vinculados a uma empresa
- **Autenticação por e-mail** – login com e-mail em vez de username

---

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | Django 5.1 |
| Banco (dev) | SQLite |
| Banco (prod) | a definir |
| Frontend | Bootstrap 5 (CDN) + Chart.js (CDN) |
| Testes | pytest + pytest-django |
| Python | 3.11+ |

---

## Estrutura do projeto

```
suply_tax/
├── apps/
│   ├── accounts/          # CustomUser (login por e-mail), LoginView, LogoutView
│   ├── compras/           # app principal de negócio
│   │   ├── models/        # Fornecedor, Produto, NCMBase, NCMEmpresa,
│   │   │                  # ParametrizacaoIET, Cotacao, ItemCotacao
│   │   ├── services/      # MotorFinanceiroMVP, ScoreService, CotacaoService,
│   │   │                  # IETService, PlanilhaImportService
│   │   ├── selectors/     # DashboardSelector, CotacaoSelector (queries de leitura)
│   │   ├── repositories/  # CotacaoRepository (queries filtradas por empresa)
│   │   ├── views/         # dashboard_views.py + __init__.py (demais views FBV)
│   │   ├── forms.py
│   │   └── urls.py
│   └── core/
│       ├── models.py      # Empresa (anchor multi-tenant)
│       └── management/commands/seed_full.py
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── prod.py
│   └── urls.py
├── templates/             # Templates globais (base.html + por app)
├── manage.py
├── pytest.ini
└── requirements.txt
```

---

## Pré-requisitos

- Python 3.11+
- pip

---

## Instalação

```bash
# 1. Clone o repositório
git clone <url-do-repositorio>
cd suply_tax

# 2. Crie e ative o ambiente virtual
python -m venv _venv
source _venv/bin/activate        # Linux/Mac
_venv\Scripts\activate           # Windows

# 3. Instale as dependências
pip install -r requirements.txt
pip install pytest pytest-django  # ferramentas de teste

# 4. Aplique as migrations
python manage.py migrate --settings=config.settings.dev

# 5. Inicie o servidor
python manage.py runserver --settings=config.settings.dev
```

---

## Seed de demonstração

O comando `seed_full` popula o banco com dados realistas para avaliação:

```bash
python manage.py seed_full --settings=config.settings.dev
```

O que é criado:

| Item | Quantidade |
|---|---|
| Empresa demo | 1 |
| NCMs globais | 25 |
| Fornecedores | 5 |
| Produtos | 30 |
| Cotações (processadas) | 5 |
| Itens de cotação | 150 |

**Credenciais de acesso:**

| Perfil | E-mail | Senha |
|---|---|---|
| Admin | `admin@demo.supplyintel.com` | `demo1234` |
| Operador | `operador01@demo.supplyintel.com` | `demo1234` |

Para resetar e re-executar:

```bash
python manage.py seed_full --reset --settings=config.settings.dev
```

---

## Testes

```bash
pytest
```

`pytest.ini` já configura `DJANGO_SETTINGS_MODULE=config.settings.dev`. Todos os 25 testes devem passar.

---

## Rotas principais

| URL | Descrição |
|---|---|
| `/login/` | Autenticação por e-mail |
| `/logout/` | Encerrar sessão (POST) |
| `/compras/dashboard/` | Dashboard executivo com KPIs e gráficos |
| `/compras/cotacoes/` | Listagem de cotações |
| `/compras/cotacoes/nova/` | Nova cotação |
| `/compras/cotacoes/<pk>/` | Detalhe + consolidação estratégica + IET |
| `/compras/cotacoes/<pk>/processar/` | Aciona motor financeiro + IET |
| `/compras/cotacoes/<pk>/item/novo/` | Adicionar item à cotação |
| `/compras/cotacoes/upload/` | Upload de CSV em lote |
| `/compras/fornecedores/<pk>/` | Perfil do fornecedor com IET histórico |
| `/compras/parametrizacao/iet/` | Configurar pesos e fatores do IET |
| `/compras/ncm/` | Listar NCMs parametrizados da empresa |
| `/compras/ncm/novo/` | Cadastrar NCM da empresa |
| `/compras/ncm/<pk>/editar/` | Editar NCM da empresa |

---

## Upload em lote (CSV)

O arquivo deve ser CSV com as seguintes colunas obrigatórias:

```
codigo_erp,fornecedor_cnpj,preco_unitario,quantidade
```

- `codigo_erp` – código do produto cadastrado na empresa
- `fornecedor_cnpj` – CNPJ do fornecedor cadastrado na empresa
- `preco_unitario` – valor numérico (aceita vírgula ou ponto como separador decimal)
- `quantidade` – valor numérico positivo

O serviço acumula erros por linha sem interromper o processamento das demais e exibe um relatório ao final. Arquivos exportados pelo Excel (BOM UTF-8) são suportados.

---

## Motor financeiro

O `MotorFinanceiroMVP` é uma classe pura (sem ORM) que recebe valores numéricos e retorna o custo real de cada item:

```
IVA efetivo       = IVA médio do NCM − redução
Imposto estimado  = preço unitário × IVA efetivo
Crédito estimado  = preço unitário × percentual de crédito do fornecedor
Imposto não recup.= max(imposto estimado − crédito estimado, 0)
Desembolso unit.  = preço unitário + imposto não recuperável
Desembolso total  = desembolso unitário × quantidade
```

O score do fornecedor é calculado como:

```
score = (melhor desembolso do grupo / desembolso do item) × 100
```

O fornecedor com menor desembolso total sempre recebe score 100.

---

## IET – Índice de Eficiência Tributária

Métrica composta (0–100) calculada por item após o processamento da cotação:

```
score_credito = credito_estimado / preco_unitario
score_custo   = melhor_desembolso_produto / desembolso_total
penalidade    = 1 se incide imposto seletivo (fornecedor ou NCM), 0 caso contrário
fator_regime  = conforme regime tributário do fornecedor

IET = (peso_credito × score_credito
     + peso_custo   × score_custo
     − peso_seletivo × penalidade
     + peso_regime  × fator_regime) × 100
```

Resultado normalizado entre 0 e 100. Os pesos e fatores são configuráveis por empresa em **Inteligência Tributária → Parametrização IET**.

O IET histórico de cada fornecedor é a média ponderada por desembolso das últimas 10 cotações processadas.

**Defaults:**

| Componente | Peso padrão | Fator padrão |
|---|---|---|
| Crédito fiscal | 0,35 | — |
| Custo relativo | 0,45 | — |
| Imposto seletivo | 0,10 | — |
| Regime tributário | 0,10 | Lucro Real: 1,0 / Lucro Presumido: 0,8 / Simples: 0,4 / MEI: 0,3 |

---

## Parametrização tributária por empresa

### Parametrização IET (`/compras/parametrizacao/iet/`)

Cada empresa pode ajustar os pesos e fatores do IET sem alterar código. A soma dos pesos deve ser exatamente 1,0. Ao processar uma cotação, o sistema usa automaticamente os parâmetros configurados.

### NCMs da Empresa (`/compras/ncm/`)

Permite sobrepor os valores globais da tabela `NCMBase` com parametrizações específicas do tenant:

| Campo | Descrição |
|---|---|
| `iva_medio` | Alíquota efetiva antes da redução |
| `reducao_iva` | Redução sobre o IVA (IVA aplicado = IVA médio − redução) |
| `incide_seletivo` | Sinaliza para o IETService aplicar penalidade |
| `sujeito_st` | Sujeito à substituição tributária |
| `monofasico` | Tributação monofásica |
| `ativo` | Inativar preserva histórico; apenas NCMs ativos são usados no processamento |

**Prioridade de lookup no processamento:** `NCMEmpresa` (se ativo) → `NCMBase` (global) → fallback zero.

---

## Arquitetura

```
Request → View (FBV)
            ├── Form (validação / filtragem por empresa)
            ├── Selector (queries de leitura, sem efeitos colaterais)
            ├── Repository (acesso a dados filtrado por empresa)
            └── Service → Motor Financeiro / IETService (lógica pura, testável)
```

- Regras de negócio ficam exclusivamente nos **services**
- Queries complexas de leitura ficam nos **selectors**
- Os **models** são estrutura de dados sem lógica de negócio
- Todo acesso ao banco filtra por `empresa` (multi-tenant)

---

## Variáveis de ambiente (produção)

Crie um arquivo `.env` ou configure as variáveis antes de usar `config.settings.prod`:

```
SECRET_KEY=<sua-secret-key>
DEBUG=False
ALLOWED_HOSTS=<seu-dominio>
DATABASE_URL=<url-do-banco>
```
