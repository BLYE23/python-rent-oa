"""
支出管理视图
管理公共费用、材料采购、日常运营支出
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from app import db
from app.models.expense_records import ExpenseRecord
from app.models.recurring_bills import MonthlyExpense
from app.models.third_party_bills import ThirdPartyBill
from app.utils.decorators import admin_required
from datetime import datetime, date
from sqlalchemy import extract, func
import os
from werkzeug.utils import secure_filename

# 创建蓝图
bp = Blueprint('expenses', __name__, url_prefix='/expenses')

# 允许的文件扩展名
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@bp.route('/')
@admin_required
def overview():
    """支出管理主页 - 显示所有支出类型的概览"""
    today = date.today()
    
    # 获取本月各类支出统计
    # 其他支出统计
    other_monthly = db.session.query(func.sum(ExpenseRecord.amount)).filter(
        extract('year', ExpenseRecord.expense_date) == today.year,
        extract('month', ExpenseRecord.expense_date) == today.month
    ).scalar() or 0
    
    # 固定支出统计
    fixed_monthly = db.session.query(func.sum(MonthlyExpense.amount)).filter(
        extract('year', MonthlyExpense.expense_date) == today.year,
        extract('month', MonthlyExpense.expense_date) == today.month
    ).scalar() or 0
    
    # 第三方账单统计
    third_party_monthly = db.session.query(func.sum(ThirdPartyBill.amount)).filter(
        extract('year', ThirdPartyBill.bill_date) == today.year,
        extract('month', ThirdPartyBill.bill_date) == today.month
    ).scalar() or 0
    
    # 计算总支出
    total_monthly = float(other_monthly) + float(fixed_monthly) + float(third_party_monthly)
    
    # 获取最近的支出记录（各类混合）
    recent_others = ExpenseRecord.query.order_by(ExpenseRecord.created_at.desc()).limit(5).all()
    recent_fixed = MonthlyExpense.query.order_by(MonthlyExpense.created_at.desc()).limit(5).all()
    recent_third_party = ThirdPartyBill.query.order_by(ThirdPartyBill.created_at.desc()).limit(5).all()
    
    # 获取各类支出的记录数
    other_count = ExpenseRecord.query.filter(
        extract('year', ExpenseRecord.expense_date) == today.year,
        extract('month', ExpenseRecord.expense_date) == today.month
    ).count()
    
    fixed_count = MonthlyExpense.query.filter(
        extract('year', MonthlyExpense.expense_date) == today.year,
        extract('month', MonthlyExpense.expense_date) == today.month
    ).count()
    
    third_party_count = ThirdPartyBill.query.filter(
        extract('year', ThirdPartyBill.bill_date) == today.year,
        extract('month', ThirdPartyBill.bill_date) == today.month
    ).count()
    
    stats = {
        'total_monthly': total_monthly,
        'other_monthly': float(other_monthly),
        'fixed_monthly': float(fixed_monthly),
        'third_party_monthly': float(third_party_monthly),
        'other_count': other_count,
        'fixed_count': fixed_count,
        'third_party_count': third_party_count,
        'total_count': other_count + fixed_count + third_party_count
    }
    
    return render_template('expenses/overview.html',
                         stats=stats,
                         recent_others=recent_others,
                         recent_fixed=recent_fixed,
                         recent_third_party=recent_third_party)

@bp.route('/others')
@admin_required
def list_records():
    """支出记录列表页"""
    page = request.args.get('page', 1, type=int)
    per_page = 15
    
    # 获取筛选参数
    expense_type = request.args.get('expense_type', '')
    payment_method = request.args.get('payment_method', '')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    
    # 设置默认开始日期为每月1号
    today = date.today()
    if not date_from:
        date_from = today.replace(day=1).strftime('%Y-%m-%d')
    
    # 设置默认结束日期为今天
    default_date_to = today.strftime('%Y-%m-%d')
    
    # 构建查询
    query = ExpenseRecord.query
    
    # 应用筛选条件
    if expense_type:
        query = query.filter(ExpenseRecord.expense_type == expense_type)
    if payment_method:
        query = query.filter(ExpenseRecord.payment_method == payment_method)
    if date_from:
        query = query.filter(ExpenseRecord.expense_date >= datetime.strptime(date_from, '%Y-%m-%d').date())
    if date_to:
        query = query.filter(ExpenseRecord.expense_date <= datetime.strptime(date_to, '%Y-%m-%d').date())
    
    # 按日期降序排列
    query = query.order_by(ExpenseRecord.expense_date.desc())
    
    # 分页
    records_pagination = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # 统计数据 - 只计算本月总支出
    today = date.today()
    
    monthly_total = db.session.query(func.sum(ExpenseRecord.amount))\
                   .filter(extract('year', ExpenseRecord.expense_date) == today.year,
                          extract('month', ExpenseRecord.expense_date) == today.month).scalar() or 0
    
    return render_template('expenses/list.html',
                         records=records_pagination.items,
                         pagination=records_pagination,
                         monthly_total=monthly_total,
                         current_expense_type=expense_type,
                         current_payment_method=payment_method,
                         current_date_from=date_from,
                         current_date_to=date_to,
                         default_date_from=date_from,
                         default_date_to=default_date_to)

@bp.route('/add', methods=['GET', 'POST'])
@admin_required
def add_record():
    """添加支出记录"""
    # 根据URL参数预设支出类型
    preset_type = request.args.get('type', '')
    expense_type_mapping = {
        'emergency': '紧急维修',
        'equipment': '设备采购',
        'renovation': '装修改造',
        'accident': '意外支出'
    }
    preset_expense_type = expense_type_mapping.get(preset_type, '')
    
    if request.method == 'POST':
        try:
            # 处理文件上传
            receipt_path = None
            if 'receipt_file' in request.files:
                file = request.files['receipt_file']
                if file and file.filename and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    # 添加时间戳以避免文件名冲突
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    filename = f"{timestamp}_{filename}"
                    
                    # 创建上传目录（使用应用根路径下的静态目录）
                    upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'receipts')
                    os.makedirs(upload_folder, exist_ok=True)
                    
                    file_path = os.path.join(upload_folder, filename)
                    file.save(file_path)
                    receipt_path = f"uploads/receipts/{filename}"
            
            record = ExpenseRecord(
                expense_type=request.form['expense_type'],
                amount=float(request.form['amount']),
                expense_date=datetime.strptime(request.form['expense_date'], '%Y-%m-%d').date(),
                payment_method=request.form.get('payment_method'),
                vendor_name=request.form.get('vendor_name'),
                invoice_number=request.form.get('invoice_number'),
                description=request.form.get('description'),
                receipt_path=receipt_path
            )
            
            db.session.add(record)
            db.session.commit()
            
            flash('支出记录添加成功！', 'success')
            return redirect(url_for('expenses.list_records'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加支出记录失败：{str(e)}', 'danger')
    
    return render_template('expenses/form.html', 
                         record=None, 
                         action='add',
                         preset_expense_type=preset_expense_type,
                         today=date.today().strftime('%Y-%m-%d'))

@bp.route('/<int:record_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_record(record_id):
    """编辑支出记录"""
    record = ExpenseRecord.query.get_or_404(record_id)
    
    if request.method == 'POST':
        try:
            # 处理文件上传
            if 'receipt_file' in request.files:
                file = request.files['receipt_file']
                if file and file.filename and allowed_file(file.filename):
                    # 删除旧文件
                    if record.receipt_path:
                        old_file_path = os.path.join(current_app.root_path, 'static', record.receipt_path)
                        if os.path.exists(old_file_path):
                            os.remove(old_file_path)
                    
                    # 保存新文件
                    filename = secure_filename(file.filename)
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    filename = f"{timestamp}_{filename}"
                    
                    upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'receipts')
                    os.makedirs(upload_folder, exist_ok=True)
                    
                    file_path = os.path.join(upload_folder, filename)
                    file.save(file_path)
                    record.receipt_path = f"uploads/receipts/{filename}"
            
            record.expense_type = request.form['expense_type']
            record.amount = float(request.form['amount'])
            record.expense_date = datetime.strptime(request.form['expense_date'], '%Y-%m-%d').date()
            record.payment_method = request.form.get('payment_method')
            record.vendor_name = request.form.get('vendor_name')
            record.invoice_number = request.form.get('invoice_number')
            record.description = request.form.get('description')
            record.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            flash('支出记录更新成功！', 'success')
            return redirect(url_for('expenses.list_records'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新支出记录失败：{str(e)}', 'danger')
    
    return render_template('expenses/form.html', 
                         record=record, 
                         action='edit')

@bp.route('/<int:record_id>/view')
@admin_required
def view_record(record_id):
    """查看支出记录详情"""
    record = ExpenseRecord.query.get_or_404(record_id)
    return render_template('expenses/detail.html', record=record)

@bp.route('/<int:record_id>/delete', methods=['POST'])
@admin_required
def delete_record(record_id):
    """删除支出记录"""
    record = ExpenseRecord.query.get_or_404(record_id)
    
    try:
        # 删除关联的文件
        if record.receipt_path:
            file_path = os.path.join(current_app.root_path, 'static', record.receipt_path)
            if os.path.exists(file_path):
                os.remove(file_path)
        
        db.session.delete(record)
        db.session.commit()
        flash('支出记录删除成功！', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除支出记录失败：{str(e)}', 'danger')
    
    return redirect(url_for('expenses.list_records'))

@bp.route('/monthly-report')
@admin_required
def monthly_report():
    """月度支出报表"""
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的支出数据
    monthly_records = ExpenseRecord.query.filter(
        extract('year', ExpenseRecord.expense_date) == year,
        extract('month', ExpenseRecord.expense_date) == month
    ).order_by(ExpenseRecord.expense_date.desc()).all()
    
    return render_template('expenses/monthly_report.html',
                         records=monthly_records,
                         year=year,
                         month=month)

@bp.route('/monthly-report/export-excel')
@admin_required
def export_monthly_excel():
    """导出月度支出报表到Excel"""
    try:
        from flask import make_response
        import io
        import xlsxwriter
    except ImportError:
        flash('Excel导出功能需要安装xlsxwriter库。请联系管理员安装相关依赖。', 'warning')
        return redirect(url_for('expenses.monthly_report'))
    
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的支出数据
    monthly_records = ExpenseRecord.query.filter(
        extract('year', ExpenseRecord.expense_date) == year,
        extract('month', ExpenseRecord.expense_date) == month
    ).order_by(ExpenseRecord.expense_date.desc()).all()
    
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
            'bg_color': '#FFE6E6',
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        cell_format = workbook.add_format({
            'align': 'left',
            'valign': 'vcenter',
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        money_format = workbook.add_format({
            'num_format': '$#,##0.00',
            'align': 'left',
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        # 设置列宽
        worksheet.set_column('A:A', 12)  # 日期
        worksheet.set_column('B:B', 15)  # 支出类型
        worksheet.set_column('C:C', 25)  # 描述
        worksheet.set_column('D:D', 15)  # 金额
        worksheet.set_column('E:E', 12)  # 支付方式
        worksheet.set_column('F:F', 20)  # 收款方
        worksheet.set_column('G:G', 15)  # 发票号
        
        # 写入标题
        headers = ['日期', '支出类型', '描述', '金额', '支付方式', '收款方', '发票号']
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)
        
        # 写入数据
        for row, record in enumerate(monthly_records, 1):
            worksheet.write(row, 0, record.expense_date.strftime('%Y-%m-%d'), cell_format)
            worksheet.write(row, 1, record.expense_type or '', cell_format)
            worksheet.write(row, 2, record.description or '-', cell_format)
            worksheet.write(row, 3, float(record.amount), money_format)
            worksheet.write(row, 4, record.payment_method or '-', cell_format)
            worksheet.write(row, 5, record.vendor_name or '-', cell_format)
            worksheet.write(row, 6, record.invoice_number or '-', cell_format)
        
        # 添加总计行
        if monthly_records:
            total_row = len(monthly_records) + 1
            worksheet.write(total_row, 0, '总计', header_format)
            worksheet.write(total_row, 1, '', header_format)
            worksheet.write(total_row, 2, '', header_format)
            total_amount = sum(float(record.amount) for record in monthly_records)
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
        return redirect(url_for('expenses.monthly_report', year=year, month=month))

@bp.route('/<int:record_id>/download-receipt')
@admin_required
def download_receipt(record_id):
    """下载收据文件"""
    record = ExpenseRecord.query.get_or_404(record_id)
    
    if not record.receipt_path:
        flash('该记录没有收据文件', 'warning')
        return redirect(url_for('expenses.view_record', record_id=record_id))
    
    file_path = os.path.join(current_app.root_path, 'static', record.receipt_path)
    if not os.path.exists(file_path):
        flash('收据文件不存在', 'danger')
        return redirect(url_for('expenses.view_record', record_id=record_id))
    
    from flask import send_file
    return send_file(file_path, as_attachment=True) 