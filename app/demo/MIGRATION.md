# 从旧版结构迁移到新版结构

本文档提供了从旧版单文件结构迁移到新的模块化应用结构的指南。

## 迁移概述

旧版应用使用单一的`app.py`文件包含所有功能，新版应用采用工厂模式和蓝图结构，将代码分解为多个模块。

## 已完成的迁移工作

1. 创建了新的应用包结构 (`app/`)
2. 将数据模型分离到单独的文件 (`app/models/`)
3. 将视图函数重构为蓝图 (`app/views/`)
4. 将工具函数分离到专门的模块 (`app/utils/`)
5. 实现了应用工厂模式 (`app/__init__.py`)
6. 更新了启动脚本 (`start.py`)
7. 保留了兼容性文件 (`app.py`)，重定向到新结构

## 如何使用新结构

### 导入方式变更

旧版:
```python
from app import db, User, Tenant, Payment
```

新版:
```python
from app import db
from app.models.user import User
from app.models.tenant import Tenant
from app.models.payment import Payment
```

### 图表和工具函数

旧版:
```python
from app import generate_monthly_income_chart
```

新版:
```python
from app.utils.charts import generate_monthly_income_chart
```

### 应用初始化

旧版:
```python
app = create_app()
```

新版:
```python
from app import create_app
app = create_app()
```

## 数据库模型

所有数据库模型都移至 `app/models/` 目录:

- `user.py` - 用户认证模型
- `tenant.py` - 租客信息模型
- `payment.py` - 付款记录模型

## 视图函数

所有视图函数都移至 `app/views/` 目录并组织为蓝图:

- `auth.py` - 认证相关视图
- `tenant.py` - 租客管理视图
- `payment.py` - 支付管理视图
- `admin.py` - 系统管理视图
- `reports.py` - 报表生成视图

## 工具函数

所有工具函数都移至 `app/utils/` 目录:

- `charts.py` - 图表生成工具
- `validators.py` - 数据验证工具
- `decorators.py` - 自定义装饰器

## 兼容性

为了保持向后兼容，我们保留了 `app.py` 文件，但将其改为导入和重定向到新结构中的相应组件。这允许现有代码在不修改的情况下继续运行。

## 启动应用

应用启动方式保持不变:

```
python start.py
``` 