# 导入所有工具模块，以便在导入utils包时可以访问所有工具函数
from app.utils.validators import validate_tenant, validate_payment
from app.utils.charts import (
    generate_monthly_income_chart,
    generate_occupancy_chart,
    generate_tenant_payment_chart,
    generate_excel_tenant_list,
    generate_excel_payment_report,
    generate_pdf_receipt,
    generate_pdf_tenant_contract
)
from app.utils.decorators import admin_required 