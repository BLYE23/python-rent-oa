"""
每月固定支出管理视图
简化版：直接管理每月支出记录，不再管理复杂的账单系统
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from app import db
from app.models.recurring_bills import MonthlyExpense
from app.utils.decorators import admin_required
from datetime import datetime, date, timedelta
from sqlalchemy import extract, func

# 创建蓝图
bp = Blueprint('recurring_bills', __name__, url_prefix='/monthly-expenses')

@bp.route('/')
@admin_required
def list_expenses():
    """每月固定支出列表页"""
    page = request.args.get('page', 1, type=int)
    per_page = 15
    expense_type = request.args.get('type', '')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    
    # 设置默认开始日期为当月1号，结束日期为今天
    if not date_from:
        today = date.today()
        date_from = today.replace(day=1).strftime('%Y-%m-%d')
    
    if not date_to:
        today = date.today()
        date_to = today.strftime('%Y-%m-%d')
    
    # 构建查询
    query = MonthlyExpense.query
    
    if expense_type:
        query = query.filter_by(expense_type=expense_type)
        
    if date_from:
        try:
            from_date = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(MonthlyExpense.expense_date >= from_date)
        except ValueError:
            pass
            
    if date_to:
        try:
            to_date = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(MonthlyExpense.expense_date <= to_date)
        except ValueError:
            pass
    
    # 按支出日期降序排列
    query = query.order_by(MonthlyExpense.expense_date.desc())
    
    # 分页
    expenses_pagination = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # 统计数据
    today = date.today()
    
    # 本月总支出
    monthly_total = db.session.query(func.sum(MonthlyExpense.amount)).filter(
        extract('year', MonthlyExpense.expense_date) == today.year,
        extract('month', MonthlyExpense.expense_date) == today.month
    ).scalar() or 0
    
    # 上月总支出
    last_month = today.replace(day=1) - timedelta(days=1)
    last_monthly_total = db.session.query(func.sum(MonthlyExpense.amount)).filter(
        extract('year', MonthlyExpense.expense_date) == last_month.year,
        extract('month', MonthlyExpense.expense_date) == last_month.month
    ).scalar() or 0
    
    # 本月记录数
    monthly_records = db.session.query(func.count(MonthlyExpense.id)).filter(
        extract('year', MonthlyExpense.expense_date) == today.year,
        extract('month', MonthlyExpense.expense_date) == today.month
    ).scalar() or 0
    
    # 按类型统计本月支出
    monthly_by_type = db.session.query(
        MonthlyExpense.expense_type,
        func.sum(MonthlyExpense.amount).label('total')
    ).filter(
        extract('year', MonthlyExpense.expense_date) == today.year,
        extract('month', MonthlyExpense.expense_date) == today.month
    ).group_by(MonthlyExpense.expense_type).all()
    
    stats = {
        'monthly_total': float(monthly_total),
        'last_monthly_total': float(last_monthly_total),
        'monthly_records': monthly_records,
        'monthly_by_type': {item[0]: float(item[1]) for item in monthly_by_type}
    }
    
    return render_template('recurring_bills/expenses_list.html',
                         expenses=expenses_pagination.items,
                         pagination=expenses_pagination,
                         stats=stats,
                         current_type=expense_type,
                         date_from=date_from,
                         date_to=date_to)

@bp.route('/add', methods=['GET', 'POST'])
@admin_required
def add_expense():
    """添加固定支出记录"""
    if request.method == 'POST':
        try:
            expense = MonthlyExpense(
                expense_name=request.form['expense_name'],
                expense_type=request.form['expense_type'],
                amount=float(request.form['amount']),
                expense_date=datetime.strptime(request.form['expense_date'], '%Y-%m-%d').date(),
                payment_method=request.form.get('payment_method'),
                vendor=request.form.get('vendor'),
                description=request.form.get('description')
            )
            
            db.session.add(expense)
            db.session.commit()
            
            flash('固定支出记录添加成功！', 'success')
            return redirect(url_for('recurring_bills.list_expenses'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加支出记录失败：{str(e)}', 'danger')
    
    return render_template('recurring_bills/expense_form.html', 
                         expense=None, 
                         action='add',
                         today=date.today().strftime('%Y-%m-%d'))

@bp.route('/<int:expense_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_expense(expense_id):
    """编辑固定支出记录"""
    expense = MonthlyExpense.query.get_or_404(expense_id)
    
    if request.method == 'POST':
        try:
            expense.expense_name = request.form['expense_name']
            expense.expense_type = request.form['expense_type']
            expense.amount = float(request.form['amount'])
            expense.expense_date = datetime.strptime(request.form['expense_date'], '%Y-%m-%d').date()
            expense.payment_method = request.form.get('payment_method')
            expense.vendor = request.form.get('vendor')
            expense.description = request.form.get('description')
            expense.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            flash('支出记录更新成功！', 'success')
            return redirect(url_for('recurring_bills.list_expenses'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新支出记录失败：{str(e)}', 'danger')
    
    return render_template('recurring_bills/expense_form.html', 
                         expense=expense, 
                         action='edit')

@bp.route('/<int:expense_id>/view')
@admin_required
def view_expense(expense_id):
    """查看固定支出详情"""
    expense = MonthlyExpense.query.get_or_404(expense_id)
    
    return render_template('recurring_bills/expense_detail.html', 
                         expense=expense)

@bp.route('/<int:expense_id>/delete', methods=['POST'])
@admin_required
def delete_expense(expense_id):
    """删除固定支出记录"""
    expense = MonthlyExpense.query.get_or_404(expense_id)
    
    try:
        db.session.delete(expense)
        db.session.commit()
        flash('支出记录删除成功！', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除支出记录失败：{str(e)}', 'danger')
    
    return redirect(url_for('recurring_bills.list_expenses'))

@bp.route('/monthly-report')
@admin_required
def monthly_report():
    """月度支出报表"""
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的支出数据
    records = MonthlyExpense.query.filter(
        extract('year', MonthlyExpense.expense_date) == year,
        extract('month', MonthlyExpense.expense_date) == month
    ).order_by(MonthlyExpense.expense_date.desc()).all()
    
    # 按类型统计
    stats_by_type = {}
    for expense in records:
        expense_type = expense.expense_type
        if expense_type not in stats_by_type:
            stats_by_type[expense_type] = {'amount': 0, 'count': 0}
        stats_by_type[expense_type]['amount'] += float(expense.amount)
        stats_by_type[expense_type]['count'] += 1
    
    return render_template('recurring_bills/monthly_report.html',
                         records=records,
                         stats_by_type=stats_by_type,
                         year=year,
                         month=month)

@bp.route('/monthly-report/export-excel')
@admin_required
def export_monthly_excel():
    """导出月度报表到Excel"""
    try:
        from flask import make_response
        import io
        import xlsxwriter
        from urllib.parse import quote
    except ImportError:
        flash('Excel导出功能需要安装xlsxwriter库。请联系管理员安装相关依赖。', 'warning')
        return redirect(url_for('recurring_bills.monthly_report'))
    
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的支出数据
    records = MonthlyExpense.query.filter(
        extract('year', MonthlyExpense.expense_date) == year,
        extract('month', MonthlyExpense.expense_date) == month
    ).order_by(MonthlyExpense.expense_date.desc()).all()
    
    try:
        # 创建Excel文件
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        
        # 创建工作表 - 使用英文工作表名避免编码问题
        worksheet = workbook.add_worksheet(f'Expense_Report_{year}_{month:02d}')
        
        # 定义格式
        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#D7E4BC',
            'border': 1,
            'font_name': 'Arial Unicode MS'  # 支持中文的字体
        })
        
        cell_format = workbook.add_format({
            'align': 'left',  # 改为左对齐
            'valign': 'vcenter',
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        money_format = workbook.add_format({
            'num_format': '¥#,##0.00',
            'align': 'left',  # 改为左对齐
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        # 设置列宽
        worksheet.set_column('A:A', 12)  # 日期
        worksheet.set_column('B:B', 18)  # 支出名称
        worksheet.set_column('C:C', 12)  # 类型
        worksheet.set_column('D:D', 15)  # 金额
        worksheet.set_column('E:E', 15)  # 供应商
        worksheet.set_column('F:F', 12)  # 支付方式
        worksheet.set_column('G:G', 25)  # 描述
        
        # 写入标题
        headers = ['日期', '支出名称', '类型', '金额', '供应商', '支付方式', '描述']
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)
        
        # 写入数据
        for row, record in enumerate(records, 1):
            worksheet.write(row, 0, record.expense_date.strftime('%Y-%m-%d'), cell_format)
            worksheet.write(row, 1, record.expense_name or '', cell_format)
            worksheet.write(row, 2, record.get_expense_type_display(), cell_format)
            worksheet.write(row, 3, float(record.amount), money_format)
            worksheet.write(row, 4, record.vendor or '-', cell_format)
            worksheet.write(row, 5, record.payment_method or '-', cell_format)
            worksheet.write(row, 6, record.description or '-', cell_format)
        
        # 添加总计行
        if records:
            total_row = len(records) + 1
            worksheet.write(total_row, 0, '总计', header_format)
            worksheet.write(total_row, 1, '', header_format)
            worksheet.write(total_row, 2, '', header_format)
            total_amount = sum(float(record.amount) for record in records)
            worksheet.write(total_row, 3, total_amount, money_format)
            worksheet.write(total_row, 4, '', header_format)
            worksheet.write(total_row, 5, '', header_format)
            worksheet.write(total_row, 6, '', header_format)
        
        workbook.close()
        output.seek(0)
        
        # 生成响应 - 使用英文文件名避免编码问题
        filename = f'Expense_Report_{year}_{month:02d}.xlsx'
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        return response
        
    except Exception as e:
        flash(f'导出Excel文件时发生错误：{str(e)}', 'danger')
        return redirect(url_for('recurring_bills.monthly_report', year=year, month=month))

@bp.route('/api/expense-types')
@admin_required
def api_expense_types():
    """API: 获取支出类型统计"""
    types = db.session.query(
        MonthlyExpense.expense_type,
        func.count(MonthlyExpense.id).label('count'),
        func.sum(MonthlyExpense.amount).label('total')
    ).group_by(MonthlyExpense.expense_type).all()
    
    return jsonify([{
        'type': item[0],
        'count': item[1],
        'total': float(item[2])
    } for item in types])

# 兼容性路由 - 重定向旧的URL到新的功能
@bp.route('/list-bills')
@bp.route('/list_bills')
@admin_required  
def redirect_list_bills():
    """重定向旧的账单列表URL"""
    return redirect(url_for('recurring_bills.list_expenses'))

@bp.route('/add-payment')
@bp.route('/add_payment') 
@admin_required
def redirect_add_payment():
    """重定向旧的添加支付URL"""
    return redirect(url_for('recurring_bills.add_expense'))

@bp.route('/list-payments')
@bp.route('/list_payments')
@admin_required
def redirect_list_payments():
    """重定向旧的支付列表URL"""
    return redirect(url_for('recurring_bills.list_expenses')) 