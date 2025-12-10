"""
兼容性文件 - 重定向到app包
此文件保留用于兼容旧代码，所有功能已移至app包
"""

import os
import warnings

# 尝试导入核心组件，捕获可能的错误
try:
    from app import create_app, db
    from app.models.user import User
    from app.models.tenant import Tenant

    # 创建应用实例
    app = create_app()

    # 导出关键组件和模型，以保持向后兼容性
    try:
        from app.utils.charts import (
            generate_monthly_income_chart,
            generate_occupancy_chart,
            generate_tenant_payment_chart,
            generate_excel_tenant_list,
            generate_excel_payment_report,
            generate_pdf_receipt,
            generate_pdf_tenant_contract
        )
    except ImportError as e:
        warnings.warn(f"无法导入某些图表功能: {e}")
except ImportError as e:
    warnings.warn(f"无法导入核心应用组件: {e}")
    print("请确保已安装所有必要依赖: pip install -r requirements.txt")
    
    # 如果无法导入，提供一个最小的应用，以免导致其他代码崩溃
    from flask import Flask
    app = Flask(__name__)
    
    @app.route('/')
    def index():
        return "<h1>系统未完全初始化</h1><p>请安装所有必要依赖后重启应用</p>"

# 本地调试入口
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)