# 租客管理系统

这是一个用于管理租客、租约和支付的Web应用程序。该系统使用Flask框架开发，提供了租客信息管理、支付记录跟踪、统计报表生成等功能。

## 项目结构

重构后的项目结构如下：

```
demo/
├── app/                        # 应用核心目录
│   ├── __init__.py             # 应用初始化和工厂函数
│   ├── models/                 # 数据模型
│   │   ├── __init__.py
│   │   ├── tenant.py           # 租客模型
│   │   ├── payment.py          # 支付模型
│   │   └── user.py             # 用户模型
│   ├── utils/                  # 工具函数
│   │   ├── __init__.py
│   │   ├── charts.py           # 图表生成工具
│   │   ├── decorators.py       # 自定义装饰器
│   │   └── validators.py       # 数据验证工具
│   └── views/                  # 视图函数(蓝图)
│       ├── __init__.py
│       ├── admin.py            # 管理员相关视图
│       ├── auth.py             # 认证相关视图
│       ├── payment.py          # 支付相关视图
│       ├── reports.py          # 报表相关视图
│       └── tenant.py           # 租客相关视图
├── backups/                    # 备份文件目录
├── migrations/                 # 数据库迁移文件
├── static/                     # 静态资源（已迁移至 app/static 下由 Flask 提供）
├── templates/                  # 模板文件
├── app.py                      # 旧版主应用文件(保留用于兼容)
├── requirements.txt            # 依赖包列表
├── start.py                    # 应用启动脚本
└── docker-compose.yml          # Docker配置文件
```

## 改进内容

本次代码重构主要实现了以下改进：

1. **模块化结构**：
   - 将单一app.py文件拆分为多个模块，采用蓝图组织视图函数
   - 使用应用工厂模式创建Flask应用实例
   - 将数据模型、工具函数和视图层分离

2. **安全性增强**：
   - 改进SECRET_KEY生成和管理，使用环境变量或安全随机值
   - 增强管理员账户创建逻辑，防止明文密码硬编码

3. **依赖更新**：
   - 更新requirements.txt中的库版本，修复潜在安全问题

4. **代码组织优化**：
   - 实现视图逻辑到多个蓝图的拆分(auth, tenant, payment, admin, reports)
   - 改进模型定义，增加数据验证和类型转换
   - 添加自动备份功能

5. **功能模块划分**：
   - 认证模块：用户登录、注销、权限控制
   - 租客模块：租客信息管理、合同跟踪
   - 支付模块：租金收取记录、付款历史、收据生成
   - 报表模块：统计分析、图表生成、数据导出
   - 管理模块：用户管理、系统设置、数据备份

## 使用说明

### 启动与依赖

该便携版通过项目根目录的 `启动文件.vbs` 启动，内置 Python 环境与依赖由 `scripts/install_deps.bat` 统一安装；数据库路径为 `data/db/tenantdb.sqlite`，静态文件目录为 `app/demo/app/static`。

### Docker环境启动

使用Docker Compose启动应用：
```
docker-compose up -d
```

## 默认账户

- 用户名：admin
- 密码：admin (仅用于开发环境)

在生产环境中，请通过环境变量设置安全密码：
```
export DEFAULT_ADMIN_PASSWORD=your_secure_password
``` 