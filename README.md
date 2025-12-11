# 🏠 Tenant Management System (Rent OA)

A Python-based rental property management solution designed to streamline daily operations for landlords.

## 📖 Introduction

The Tenant Management System is a comprehensive solution for property rental management, supporting room management, tenant management, income/expense tracking, maintenance work orders, and more. The system uses a B/S architecture, runs locally, and requires no additional database configuration.

## ✨ Core Features

### 🏠 Room Management
- **Room Info**: Manage room number, type, area, rent, etc.
- **Status Tracking**: Real-time view of room status (Rented, Vacant, Maintenance).
- **Statistics**: Room occupancy rate and status distribution statistics.

### 👥 Tenant Management
- **Profile Management**: Tenant basic identity and contact information.
- **Lease Management**: Move-in date, contract duration, expiration reminders.
- **Status Monitoring**: Active, moved out, and other status management.

### 💰 Financial Management
- **Income Records**: Recording and querying rent, service fees, and other income.
- **Expense Management**: Daily operating expenses, fixed monthly expenses, and third-party bills.
- **Financial Analysis**:
    - Income/Expense statistical reports
    - Monthly financial trend analysis
    - Income/Expense category breakdown

### 🔧 Maintenance Management
- **Work Orders**: Create, assign, and track maintenance work orders.
- **Cost Recording**: Maintenance costs are directly linked to financial expenses.
- **Priority**: Support for setting priority levels for maintenance items.

## 🚀 Quick Start

### Runtime Environment
- **OS**: Windows 10/11
- **No Python Install Needed**: This project comes with a built-in Python runtime environment.

### How to Launch
1. Enter the project root directory.
2. Double-click to run `启动文件.vbs`.
3. The system will automatically start the Web service and open the browser to `http://localhost:5000`.

## 🔑 Default Credentials

- **Username**: `admin`
- **Password**: `admin`

> ⚠️ **Security Note**: Please change the administrator password immediately after the first login!

## 🛠️ Technology Stack

- **Backend**: Python (Flask)
- **Frontend**: HTML/CSS/JavaScript
- **Database**: SQLite (Local file storage)
- **Runtime**: Portable Python (Embedded)

## 📁 Directory Structure

```text
rent_oa/
├── app/                    # Core application code
│   ├── launcher.py        # Launcher script
│   └── demo/              # Main application source
├── data/                  # Data storage directory
│   └── db/               # SQLite database files
├── python/               # Built-in Python runtime
├── scripts/              # Helper scripts
├── 启动文件.vbs          # Windows startup script
└── README.md            # Project documentation
```

## 💾 Data Backup

It is recommended to regularly backup the `data/` directory, especially the `data/db/tenantdb.sqlite` file, to prevent data loss.

---
**Version**: v1.0.0
**Date**: December 2024
