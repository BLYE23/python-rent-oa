from datetime import datetime, date, timedelta
from decimal import Decimal
import calendar

from flask import Blueprint, render_template, request, jsonify, send_file, flash, redirect, url_for
from flask_login import login_required
from sqlalchemy import func, extract

from app import db
from app.models.tenant import Tenant
from app.models.payment import Payment
from app.utils.charts import (
    generate_monthly_income_chart,
    generate_occupancy_chart,
    generate_tenant_payment_chart,
    generate_excel_tenant_list,
    generate_excel_payment_report,
    generate_pdf_tenant_contract,
    generate_income_trend_chart,
    generate_fixed_expense_trend_chart,
    generate_fixed_expense_pie_chart
)

# 创建蓝图
bp = Blueprint('reports', __name__)

@bp.route('/analytics')
@login_required  
def analytics():
    """显示财务分析和统计数据"""
    today = date.today()
    current_year = today.year
    current_month = today.month
    selected_year = request.args.get('year', current_year, type=int)
    trend_months = request.args.get('months', 6, type=int)  # 默认6个月，可选12个月
    
    # 获取收入模型
    from app.models.income_records import IncomeRecord
    
    # 1. 修复本月总收入统计 - 使用收入记录表
    current_month_income = db.session.query(func.sum(IncomeRecord.amount))\
        .filter(extract('year', IncomeRecord.income_date) == current_year,
                extract('month', IncomeRecord.income_date) == current_month)\
        .scalar() or Decimal('0.00')
    
    # 本月支出统计
    from app.models.expense_records import ExpenseRecord
    from app.models.recurring_bills import MonthlyExpense
    from app.models.third_party_bills import ThirdPartyBill
    
    # 计算本月支出（包括所有类型的支出）
    # 1. 其他支出（ExpenseRecord表）
    other_expenses = db.session.query(func.sum(ExpenseRecord.amount))\
        .filter(extract('year', ExpenseRecord.expense_date) == current_year,
                extract('month', ExpenseRecord.expense_date) == current_month)\
        .scalar() or Decimal('0.00')
    
    # 2. 每月固定支出（MonthlyExpense表）
    monthly_expenses = db.session.query(func.sum(MonthlyExpense.amount))\
        .filter(extract('year', MonthlyExpense.expense_date) == current_year,
                extract('month', MonthlyExpense.expense_date) == current_month)\
        .scalar() or Decimal('0.00')
    
    # 3. 第三方账单（ThirdPartyBill表）
    third_party_expenses = db.session.query(func.sum(ThirdPartyBill.amount))\
        .filter(extract('year', ThirdPartyBill.bill_date) == current_year,
                extract('month', ThirdPartyBill.bill_date) == current_month)\
        .scalar() or Decimal('0.00')
    
    # 合计本月总支出
    current_month_expense = other_expenses + monthly_expenses + third_party_expenses
    
    # 2. 租客统计 - 只保留总数和出租率
    total_tenants = Tenant.query.count()
    active_tenants = Tenant.query.filter(Tenant.is_active == True).count()
    
    # 区域统计
    from app.models.rooms import Room
    total_rooms = Room.query.count()
    occupied_rooms = Room.query.filter_by(rental_status='已出租').count()
    occupancy_rate = round((occupied_rooms / total_rooms * 100) if total_rooms > 0 else 0, 1)
    
    # 3. 生成月度收入趋势图表数据（6个月或12个月）
    months_data = []
    for i in range(trend_months - 1, -1, -1):
        month = current_month - i
        year = current_year
        
        while month <= 0:
            month += 12
            year -= 1
        
        month_income = db.session.query(func.sum(IncomeRecord.amount))\
            .filter(extract('year', IncomeRecord.income_date) == year,
                    extract('month', IncomeRecord.income_date) == month)\
            .scalar() or Decimal('0.00')
        
        month_name = calendar.month_name[month]
        months_data.append({
            'name': f"{month:02d}月",
            'amount': float(month_income)
        })
    
    # 生成收入趋势图表
    income_trend_chart = generate_income_trend_chart(trend_months)
    
    # 4. 生成固定支出分析数据
    # 固定支出月度趋势数据
    fixed_expense_months_data = []
    for i in range(trend_months - 1, -1, -1):
        month = current_month - i
        year = current_year
        
        while month <= 0:
            month += 12
            year -= 1
        
        month_expense = db.session.query(func.sum(MonthlyExpense.amount))\
            .filter(extract('year', MonthlyExpense.expense_date) == year,
                    extract('month', MonthlyExpense.expense_date) == month)\
            .scalar() or Decimal('0.00')
        
        fixed_expense_months_data.append({
            'name': f"{month:02d}月",
            'amount': float(month_expense)
        })
    
    # 生成固定支出趋势图表
    fixed_expense_trend_chart = generate_fixed_expense_trend_chart(trend_months)
    
    # 生成固定支出构成饼图
    fixed_expense_pie_chart = generate_fixed_expense_pie_chart(trend_months)
    
    # 5. 固定支出类型统计（最近6个月）
    expense_type_stats = db.session.query(
        MonthlyExpense.expense_type,
        func.sum(MonthlyExpense.amount).label('total_amount'),
        func.count(MonthlyExpense.id).label('count')
    ).filter(
        MonthlyExpense.expense_date >= today.replace(day=1) - timedelta(days=180)
    ).group_by(
        MonthlyExpense.expense_type
    ).order_by(
        func.sum(MonthlyExpense.amount).desc()
    ).all()
    
    # 转换支出类型统计为字典格式
    expense_type_data = []
    type_display_map = {
        'utilities': '水电费',
        'internet': '网络费', 
        'property': '物业费',
        'maintenance': '维护费',
        'insurance': '保险费',
        'other': '其他费用'
    }
    
    for expense_type, total_amount, count in expense_type_stats:
        display_name = type_display_map.get(expense_type, expense_type)
        expense_type_data.append({
            'type': display_name,
            'amount': float(total_amount),
            'count': count,
            'percentage': round(float(total_amount) / float(monthly_expenses) * 100, 1) if float(monthly_expenses) > 0 else 0
        })
    
    # 6. 生成按月份和类型分组的固定支出数据
    fixed_expense_detail_data = []
    expense_types = ['utilities', 'internet', 'property', 'maintenance', 'insurance', 'other']
    type_totals = {expense_type: 0 for expense_type in expense_types}
    
    for i in range(trend_months - 1, -1, -1):
        month = current_month - i
        year = current_year
        
        while month <= 0:
            month += 12
            year -= 1
        
        month_data = {
            'name': f"{month:02d}月",
            'utilities': 0,
            'internet': 0,
            'property': 0,
            'maintenance': 0,
            'insurance': 0,
            'other': 0,
            'total': 0
        }
        
        # 查询该月各类型的支出
        for expense_type in expense_types:
            type_amount = db.session.query(func.sum(MonthlyExpense.amount))\
                .filter(MonthlyExpense.expense_type == expense_type,
                        extract('year', MonthlyExpense.expense_date) == year,
                        extract('month', MonthlyExpense.expense_date) == month)\
                .scalar() or Decimal('0.00')
            
            month_data[expense_type] = float(type_amount)
            month_data['total'] += float(type_amount)
            type_totals[expense_type] += float(type_amount)
        
        fixed_expense_detail_data.append(month_data)
    
    # 添加总计行
    total_row = {
        'name': '总计',
        'utilities': type_totals['utilities'],
        'internet': type_totals['internet'],
        'property': type_totals['property'],
        'maintenance': type_totals['maintenance'],
        'insurance': type_totals['insurance'],
        'other': type_totals['other'],
        'total': sum(type_totals.values())
    }
    
    fixed_expense_detail_data.append(total_row)
    
    # 为了兼容现有模板，准备数据
    years = list(range(current_year - 4, current_year + 1))
    
    stats = {
        'tenants_count': total_tenants,
        'active_tenants': active_tenants,
        'occupancy_rate': occupancy_rate,
        'month_income': float(current_month_income),
        'month_expense': float(current_month_expense),
        'current_month_income': float(current_month_income),
        'total_rooms': total_rooms,
        'occupied_rooms': occupied_rooms,
        'monthly_expenses': float(monthly_expenses),  # 本月固定支出
        'other_expenses': float(other_expenses),      # 本月其他支出
        'third_party_expenses': float(third_party_expenses)  # 本月第三方支出
    }
    
    return render_template('analytics.html',
                         stats=stats,
                         months_data=months_data,
                         income_trend_chart=income_trend_chart,
                         fixed_expense_months_data=fixed_expense_months_data,
                         fixed_expense_trend_chart=fixed_expense_trend_chart,
                         fixed_expense_pie_chart=fixed_expense_pie_chart,
                         expense_type_data=expense_type_data,
                         fixed_expense_detail_data=fixed_expense_detail_data,
                         selected_year=selected_year,
                         current_year=current_year,
                         years=years,
                         trend_months=trend_months,
                         today=today)






@bp.route('/export/tenants/excel')
@login_required
def export_tenants_excel():
    """导出租客列表为Excel文件"""
    buffer = generate_excel_tenant_list()
    
    # 创建响应
    return send_file(
        buffer,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f"tenants_list_{date.today().strftime('%Y-%m-%d')}.xlsx"
    )


@bp.route('/export/payments/excel')
@login_required
def export_payments_excel():
    """导出支付记录为Excel文件"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    # 转换日期格式
    if start_date:
        try:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        except ValueError:
            flash('开始日期格式无效', 'warning')
            start_date = None
    
    if end_date:
        try:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            flash('结束日期格式无效', 'warning')
            end_date = None
    
    buffer = generate_excel_payment_report(start_date, end_date)
    
    # 创建文件名
    filename = f"payments_report"
    if start_date:
        filename += f"_from_{start_date.strftime('%Y-%m-%d')}"
    if end_date:
        filename += f"_to_{end_date.strftime('%Y-%m-%d')}"
    filename += ".xlsx"
    
    # 创建响应
    return send_file(
        buffer,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=filename
    )


@bp.route('/api/data/monthly-income')
@login_required
def api_monthly_income():
    """月收入数据API端点"""
    year = request.args.get('year', date.today().year, type=int)
    
    # 查询每月的收入
    monthly_data = []
    
    for month in range(1, 13):
        month_income = db.session.query(func.sum(Payment.amount))\
            .filter(extract('year', Payment.paid_at) == year,
                    extract('month', Payment.paid_at) == month)\
            .scalar() or Decimal('0.00')
        
        monthly_data.append({
            'month': month,
            'month_name': datetime(2000, month, 1).strftime('%b'),
            'income': float(month_income)
        })
    
    # 计算年度总收入
    year_total = sum(item['income'] for item in monthly_data)
    
    # 计算平均月收入
    month_avg = year_total / 12 if year_total > 0 else 0
    
    return jsonify({
        'year': year,
        'monthly_data': monthly_data,
        'year_total': year_total,
        'month_avg': month_avg
    })


@bp.route('/api/data/occupancy')
@login_required
def api_occupancy_data():
    """区域入住率数据API端点"""
    months = request.args.get('months', 6, type=int)
    today = date.today()
    
    occupancy_data = []
    labels = []
    
    for i in range(months-1, -1, -1):
        month = today.month - i
        year = today.year
        
        while month <= 0:
            month += 12
            year -= 1
        
        month_end = date(year, month, 1)
        if month == 12:
            next_month = date(year+1, 1, 1)
        else:
            next_month = date(year, month+1, 1)
        
        # 计算当月底的有效租约数量
        active_leases = Tenant.query\
            .filter(Tenant.move_in_date < next_month)\
            .filter(db.or_(
                Tenant.contract_end_date >= month_end,
                Tenant.contract_end_date.is_(None)
            ))\
            .count()
        
        # 假设总区域数量为20（这个值应该从配置或数据库中获取）
        total_rooms = 20
        occupancy_rate = (active_leases / total_rooms) * 100 if total_rooms > 0 else 0
        
        month_label = f"{year}-{month:02d}"
        labels.append(month_label)
        occupancy_data.append(occupancy_rate)
    
    return jsonify({
        'labels': labels,
        'occupancy_data': occupancy_data
    }) 