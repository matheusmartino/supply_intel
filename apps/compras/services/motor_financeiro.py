# Lógica movida para tax_engine. Re-exportação para compatibilidade com
# imports existentes em CotacaoService, testes e código legado.
from apps.tax_engine.services.calculadora_impostos import MotorFinanceiroMVP

__all__ = ["MotorFinanceiroMVP"]
