"""
Comando: seed_full
==================
Popula o sistema com dados realistas de demonstração para o dashboard executivo.

Uso:
    python manage.py seed_full           # cria dados
    python manage.py seed_full --reset   # apaga seed anterior e recria
"""
import random
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.compras.models import Cotacao, Fornecedor, ItemCotacao, NCMBase, Produto
from apps.compras.services import CotacaoService
from apps.core.models import Empresa

User = get_user_model()

# ──────────────────────────────────────────────────────────────────────────────
# Identificador do seed — usado para detectar/limpar execuções anteriores
# ──────────────────────────────────────────────────────────────────────────────
EMPRESA_SEED_CNPJ = "00.000.000/0001-00"

# ──────────────────────────────────────────────────────────────────────────────
# Dados estáticos
# ──────────────────────────────────────────────────────────────────────────────

# (ncm, descricao, iva_medio, percentual_credito_medio, reducao_percentual)
NCM_DATA = [
    ("27101921", "Gasoil para uso industrial",          "0.3200", "0.0800", "0.0500"),
    ("29011000", "Hidrocarbonetos acíclicos saturados", "0.2800", "0.0700", "0.0400"),
    ("38200000", "Preparações anticongelantes",         "0.2500", "0.0600", "0.0300"),
    ("39020000", "Polipropileno em formas primárias",   "0.2700", "0.0900", "0.0200"),
    ("39041010", "PVC não plastificado",                "0.2600", "0.0800", "0.0300"),
    ("39201019", "Chapas de polietileno",               "0.2400", "0.0900", "0.0200"),
    ("72083600", "Chapas de aço laminadas a quente",    "0.1800", "0.1200", "0.0400"),
    ("72081000", "Bobinas de aço laminadas",            "0.1900", "0.1100", "0.0350"),
    ("76061290", "Chapas de alumínio",                  "0.2200", "0.1100", "0.0300"),
    ("74081100", "Fio de cobre refinado",               "0.2000", "0.1000", "0.0250"),
    ("85340000", "Circuitos impressos",                 "0.3500", "0.1500", "0.0700"),
    ("85423100", "Processadores e controladores",       "0.3800", "0.1800", "0.0800"),
    ("85176200", "Módulos de transmissão de rádio",     "0.3600", "0.1600", "0.0600"),
    ("85081100", "Aspiradores industriais",             "0.2900", "0.1300", "0.0500"),
    ("56031200", "Não-tecidos de fibras sintéticas",    "0.2100", "0.0700", "0.0200"),
    ("48191000", "Caixas de papel ondulado",            "0.1600", "0.0800", "0.0300"),
    ("39231090", "Sacos e embalagens plásticas",        "0.2300", "0.0850", "0.0250"),
    ("27101199", "Óleos lubrificantes",                 "0.3000", "0.0750", "0.0450"),
    ("34021390", "Agentes tensoativos orgânicos",       "0.2200", "0.0900", "0.0300"),
    ("84483200", "Peças para máquinas têxteis",         "0.2400", "0.1050", "0.0350"),
    ("84819090", "Partes de válvulas industriais",      "0.2600", "0.1100", "0.0400"),
    ("84714900", "Unidades de armazenamento de dados",  "0.3200", "0.1400", "0.0600"),
    ("40121190", "Pneumáticos recauchutados",           "0.2700", "0.0950", "0.0350"),
    ("40169300", "Juntas de borracha vulcanizada",      "0.2300", "0.0850", "0.0250"),
    ("34011900", "Sabões e detergentes industriais",    "0.1800", "0.0700", "0.0200"),
]

# (codigo_erp, descricao, ncm_index, base_price)
# ncm_index → posição em NCM_DATA
PRODUTOS_DATA = [
    ("PROD-001", "Gasoil Grau S-500 (barril 200L)",       0,  285.00),
    ("PROD-002", "Nafta petroquímica básica (ton)",        1,  420.00),
    ("PROD-003", "Anticongelante concentrado 20L",         2,   98.50),
    ("PROD-004", "Grânulos de polipropileno homopol. kg",  3,   12.80),
    ("PROD-005", "PVC em pó para extrusão kg",             4,    9.30),
    ("PROD-006", "Chapa polietileno HDPE 10mm",            5,   47.60),
    ("PROD-007", "Chapa de aço A36 3/16\" (chapa)",        6,  230.00),
    ("PROD-008", "Bobina de aço galvanizado 0,80mm",       7,  385.00),
    ("PROD-009", "Chapa alumínio 2024-T3 1,5mm",           8,  195.00),
    ("PROD-010", "Fio de cobre nu 4,0mm² (rolo 100m)",     9,   62.40),
    ("PROD-011", "PCB multicamadas 6 camadas",            10,  145.00),
    ("PROD-012", "Microcontrolador ARM Cortex-M4",        11,   28.90),
    ("PROD-013", "Módulo transceptor 900 MHz",            12,   89.00),
    ("PROD-014", "Aspirador industrial 50L",              13,  620.00),
    ("PROD-015", "Manta não-tecido 100g/m²",              14,    3.75),
    ("PROD-016", "Caixa papelão ondulado 40×30×25cm",     15,    2.80),
    ("PROD-017", "Saco plástico LDPE 60×80cm",            16,    0.48),
    ("PROD-018", "Óleo lubrificante SAE 15W-40 20L",      17,  185.00),
    ("PROD-019", "Detergente neutro industrial 50L",      18,  145.00),
    ("PROD-020", "Pino guia para tear industrial",        19,   22.50),
    ("PROD-021", "Válvula esfera inox 1/2\"",             20,   38.70),
    ("PROD-022", "HD SSD SATA 1TB",                       21,  320.00),
    ("PROD-023", "Pneu industrial 7.50-16",               22,  480.00),
    ("PROD-024", "Junta tórica NBR 40×3mm (pct 100un)",  23,    1.20),
    ("PROD-025", "Detergente alcalino concentrado 5L",    24,   78.00),
    ("PROD-026", "Chapa aço inox AISI 304 2mm",            6,  560.00),
    ("PROD-027", "Bobina alumínio 0,5mm (rolo 100m)",      8,  290.00),
    ("PROD-028", "Fio de cobre estanhado 2,5mm²",          9,   45.80),
    ("PROD-029", "Placa de circuito impresso 4 camadas",  10,   98.00),
    ("PROD-030", "Óleo hidráulico ISO 46 20L",            17,  210.00),
]

# (razao_social, cnpj, estado, regime, percentual_credito_estimado)
# None = sem percentual específico → motor usará percentual_credito_medio do NCM
FORNECEDORES_DATA = [
    ("Alpha Materiais Ind. Ltda",  "11.111.111/0001-11", "SP", "lucro_real",     "0.1200"),
    ("Beta Suprimentos S.A.",      "22.222.222/0001-22", "MG", "lucro_presumido", "0.0900"),
    ("Gamma Distribuidora Ltda",   "33.333.333/0001-33", "RS", "simples",          None  ),
    ("Delta Industrial S.A.",      "44.444.444/0001-44", "RJ", "lucro_real",     "0.1500"),
    ("Epsilon Comercial Ltda",     "55.555.555/0001-55", "PR", "lucro_presumido", "0.0700"),
]

# Multiplicador de preço por fornecedor em relação ao preço-base do produto.
# Combinado com a variação aleatória e o percentual_credito diferente por regime,
# isso gera spreads realistas de desembolso_total entre fornecedores.
FORN_MULTIPLICADORES = [1.04, 1.00, 1.07, 0.96, 0.98]

# (descricao, dias_atras)
COTACOES_DATA = [
    ("Cotação Trimestral Q1",     150),
    ("Cotação Mensal Abril",      120),
    ("Cotação Trimestral Q2",      90),
    ("Cotação Mensal Junho",       45),
    ("Cotação Semestral Jul-Dez",  10),
]


# ──────────────────────────────────────────────────────────────────────────────
# Comando
# ──────────────────────────────────────────────────────────────────────────────

class Command(BaseCommand):
    help = "Popula o sistema com dados de demonstração para o dashboard executivo."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Remove dados do seed anterior antes de recriar.",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            self._reset_seed()

        if Empresa.objects.filter(cnpj=EMPRESA_SEED_CNPJ).exists():
            self.stdout.write(self.style.WARNING(
                "Seed já foi executado anteriormente. "
                "Use --reset para limpar e recriar os dados."
            ))
            return

        # Semente fixa para preços reprodutíveis entre execuções
        random.seed(42)

        with transaction.atomic():
            empresa = self._criar_empresa()
            self._criar_usuarios(empresa)
            ncms = self._criar_ncms()
            fornecedores = self._criar_fornecedores(empresa)
            produtos = self._criar_produtos(empresa, ncms)
            cotacoes = self._criar_cotacoes(empresa)
            total_itens = self._criar_e_processar_itens(cotacoes, produtos, fornecedores)

        self._exibir_resumo(empresa, len(cotacoes), total_itens)

    # ------------------------------------------------------------------
    # 1) Empresa
    # ------------------------------------------------------------------

    def _criar_empresa(self) -> Empresa:
        empresa = Empresa.objects.create(
            razao_social="Supply Intel Demonstração S.A.",
            cnpj=EMPRESA_SEED_CNPJ,
            regime_tributario="lucro_real",
            estado="SP",
            percentual_credito_medio=Decimal("0.1000"),
            iva_padrao=Decimal("0.2700"),
        )
        self.stdout.write(f"  Empresa criada: {empresa.razao_social}")
        return empresa

    # ------------------------------------------------------------------
    # 2) Usuários
    # ------------------------------------------------------------------

    def _criar_usuarios(self, empresa) -> None:
        # (username, email, first_name, is_staff)
        usuarios = [
            ("admin_demo",  "admin@demo.supplyintel.com",     "Admin Demo",  True),
            ("operador_01", "operador01@demo.supplyintel.com", "Operador Um", False),
        ]
        for username, email, first_name, is_staff in usuarios:
            user = User.objects.create_user(
                email=email,
                password="demo1234",
                username=username,
                first_name=first_name,
                is_staff=is_staff,
                is_superuser=is_staff,
                empresa=empresa,
            )
        self.stdout.write(f"  Usuários criados: {', '.join(u[0] for u in usuarios)}")

    # ------------------------------------------------------------------
    # 3) NCMs (tabela global)
    # ------------------------------------------------------------------

    def _criar_ncms(self) -> list[NCMBase]:
        ncms = []
        for ncm, descricao, iva, credito, reducao in NCM_DATA:
            obj, _ = NCMBase.objects.get_or_create(
                ncm=ncm,
                defaults={
                    "descricao": descricao,
                    "iva_medio": Decimal(iva),
                    "percentual_credito_medio": Decimal(credito),
                    "reducao_percentual": Decimal(reducao),
                },
            )
            ncms.append(obj)
        self.stdout.write(f"  NCMs carregados: {len(ncms)}")
        return ncms

    # ------------------------------------------------------------------
    # 4) Fornecedores
    # ------------------------------------------------------------------

    def _criar_fornecedores(self, empresa) -> list[Fornecedor]:
        fornecedores = []
        for razao, cnpj, estado, regime, credito in FORNECEDORES_DATA:
            obj = Fornecedor.objects.create(
                empresa=empresa,
                razao_social=razao,
                cnpj=cnpj,
                estado_origem=estado,
                regime_tributario=regime,
                percentual_credito_estimado=(
                    Decimal(credito) if credito is not None else None
                ),
                incidencia_seletivo=False,
            )
            fornecedores.append(obj)
        self.stdout.write(f"  Fornecedores criados: {len(fornecedores)}")
        return fornecedores

    # ------------------------------------------------------------------
    # 5) Produtos
    # ------------------------------------------------------------------

    def _criar_produtos(self, empresa, ncms: list[NCMBase]) -> list[tuple]:
        """Retorna lista de (Produto, base_price) para uso nos itens."""
        resultado = []
        for codigo, descricao, ncm_idx, base_price in PRODUTOS_DATA:
            ncm_obj = ncms[ncm_idx]
            produto = Produto.objects.create(
                empresa=empresa,
                codigo_erp=codigo,
                descricao=descricao,
                ncm=ncm_obj.ncm,
                unidade_medida="UN",
            )
            resultado.append((produto, base_price))
        self.stdout.write(f"  Produtos criados: {len(resultado)}")
        return resultado

    # ------------------------------------------------------------------
    # 6) Cotações
    # ------------------------------------------------------------------

    def _criar_cotacoes(self, empresa) -> list[Cotacao]:
        hoje = date.today()
        cotacoes = []
        for descricao, dias_atras in COTACOES_DATA:
            cotacao = Cotacao.objects.create(
                empresa=empresa,
                descricao=descricao,
                data_cotacao=hoje - timedelta(days=dias_atras),
            )
            cotacoes.append(cotacao)
        self.stdout.write(f"  Cotações criadas: {len(cotacoes)}")
        return cotacoes

    # ------------------------------------------------------------------
    # 7) Itens + processamento
    # ------------------------------------------------------------------

    def _criar_e_processar_itens(
        self,
        cotacoes: list[Cotacao],
        produtos_com_preco: list[tuple],
        fornecedores: list[Fornecedor],
    ) -> int:
        """
        Para cada cotação:
          - Seleciona 10 produtos com overlap entre cotações
          - Para cada produto, escolhe 3 fornecedores em rodízio
          - Gera preço com variação ±10% por fornecedor
          - Cria ItemCotacao
          - Chama CotacaoService.processar_cotacao()

        Retorna o total de itens criados.
        """
        total_itens = 0
        n_produtos = len(produtos_com_preco)

        for i, cotacao in enumerate(cotacoes):

            # Seleção de 10 produtos com sobreposição entre cotações
            # cotação 0 → índices 0–9, cotação 1 → 5–14, etc.
            inicio = (i * 5) % n_produtos
            indices = [(inicio + j) % n_produtos for j in range(10)]

            for pos, prod_idx in enumerate(indices):
                produto, base_price = produtos_com_preco[prod_idx]

                # 3 fornecedores em rodízio por posição do produto na cotação
                forn_indices = [
                    pos % 5,
                    (pos + 1) % 5,
                    (pos + 2) % 5,
                ]

                for forn_idx in forn_indices:
                    fornecedor = fornecedores[forn_idx]
                    mult = FORN_MULTIPLICADORES[forn_idx]

                    # Preço = base × multiplicador_do_fornecedor × variação aleatória ±10 %
                    variacao = random.uniform(-0.10, 0.10)
                    preco = Decimal(
                        str(round(base_price * mult * (1 + variacao), 4))
                    )
                    # Quantidade: inteiro aleatório entre 50 e 500
                    quantidade = Decimal(str(random.randint(50, 500)))

                    ItemCotacao.objects.create(
                        cotacao=cotacao,
                        produto=produto,
                        fornecedor=fornecedor,
                        preco_unitario=preco,
                        quantidade=quantidade,
                    )
                    total_itens += 1

            # Processa motor financeiro e scores para esta cotação
            CotacaoService.processar_cotacao(cotacao)

        self.stdout.write(
            f"  Itens criados e cotações processadas: "
            f"{total_itens} itens / {len(cotacoes)} cotações"
        )
        return total_itens

    # ------------------------------------------------------------------
    # Resumo final
    # ------------------------------------------------------------------

    def _exibir_resumo(self, empresa, n_cotacoes: int, total_itens: int) -> None:
        """Exibe sumário com totais e economia calculada."""
        economia = self._calcular_economia(empresa)
        linha = "-" * 52

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(linha))
        self.stdout.write(self.style.SUCCESS("  Supply Intel – Seed concluído"))
        self.stdout.write(self.style.SUCCESS(linha))
        self.stdout.write(f"  Empresa       : {empresa.razao_social}")
        self.stdout.write(f"  CNPJ          : {empresa.cnpj}")
        self.stdout.write(f"  NCMs          : {NCMBase.objects.count()}")
        self.stdout.write(f"  Fornecedores  : {Fornecedor.objects.filter(empresa=empresa).count()}")
        self.stdout.write(f"  Produtos      : {Produto.objects.filter(empresa=empresa).count()}")
        self.stdout.write(f"  Cotações      : {n_cotacoes} (processadas)")
        self.stdout.write(f"  Itens         : {total_itens}")
        self.stdout.write(
            self.style.SUCCESS(f"  Economia      : R$ {economia:,.2f}")
        )
        self.stdout.write(self.style.SUCCESS(linha))
        self.stdout.write("")
        self.stdout.write("  Credenciais de acesso:")
        self.stdout.write("    admin@demo.supplyintel.com     / demo1234  (superusuario)")
        self.stdout.write("    operador01@demo.supplyintel.com / demo1234")
        self.stdout.write("")
        self.stdout.write("  Acesse: /compras/dashboard/")
        self.stdout.write(self.style.SUCCESS(linha))
        self.stdout.write("")

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def _reset_seed(self) -> None:
        """Remove todos os dados criados pelo seed anterior."""
        try:
            empresa = Empresa.objects.get(cnpj=EMPRESA_SEED_CNPJ)
        except Empresa.DoesNotExist:
            self.stdout.write(self.style.WARNING("Nenhum dado de seed encontrado."))
            return

        # Itens → Cotações → Produtos e Fornecedores → Usuários → Empresa
        ItemCotacao.objects.filter(cotacao__empresa=empresa).delete()
        Cotacao.objects.filter(empresa=empresa).delete()
        Produto.objects.filter(empresa=empresa).delete()
        Fornecedor.objects.filter(empresa=empresa).delete()
        User.objects.filter(empresa=empresa).delete()
        empresa.delete()

        # NCMBase: remove apenas os NCMs deste seed (tabela global)
        ncm_codigos = [row[0] for row in NCM_DATA]
        NCMBase.objects.filter(ncm__in=ncm_codigos).delete()

        self.stdout.write(self.style.SUCCESS("Dados do seed removidos."))

    # ------------------------------------------------------------------
    # Cálculo de economia (inline, sem depender do DashboardSelector)
    # ------------------------------------------------------------------

    @staticmethod
    def _calcular_economia(empresa) -> Decimal:
        """
        Replica a lógica de economia potencial do DashboardSelector:
        Σ (max - min) de desembolso_total por grupo (cotacao × produto).
        """
        itens_vals = list(
            ItemCotacao.objects
            .filter(cotacao__empresa=empresa, desembolso_total__isnull=False)
            .values("cotacao_id", "produto_id", "desembolso_total")
        )

        grupos: dict = defaultdict(list)
        for item in itens_vals:
            grupos[(item["cotacao_id"], item["produto_id"])].append(
                item["desembolso_total"]
            )

        economia = Decimal("0")
        for valores in grupos.values():
            if len(valores) > 1:
                economia += max(valores) - min(valores)

        return economia
