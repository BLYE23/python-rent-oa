"""
第三方账单管理视图
管理第三方服务账单
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file
from app import db
from app.models.third_party_bills import ThirdPartyBill
from app.utils.decorators import admin_required
from datetime import datetime, date
from sqlalchemy import extract, func
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
import io

# 创建蓝图
bp = Blueprint('third_party', __name__, url_prefix='/third-party')

@bp.route('/')
@admin_required
def list_bills():
    """第三方账单列表页"""
    page = request.args.get('page', 1, type=int)
    per_page = 15
    bill_type = request.args.get('type', '')
    
    # 获取筛选条件
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    # 如果没有提供开始日期，设置为本月1号
    today = date.today()
    if not start_date:
        start_date = date(today.year, today.month, 1).strftime('%Y-%m-%d')
    
    # 设置默认结束日期为今天
    default_end_date = today.strftime('%Y-%m-%d')
    
    # 构建查询
    query = ThirdPartyBill.query
    
    if bill_type:
        query = query.filter_by(bill_type=bill_type)
    
    # 日期筛选
    if start_date:
        try:
            start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
            query = query.filter(ThirdPartyBill.bill_date >= start_date_obj)
        except ValueError:
            flash('开始日期格式无效', 'warning')
    
    if end_date:
        try:
            end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()
            query = query.filter(ThirdPartyBill.bill_date <= end_date_obj)
        except ValueError:
            flash('结束日期格式无效', 'warning')
    
    # 按账单日期降序排列
    query = query.order_by(ThirdPartyBill.bill_date.desc())
    
    # 分页
    bills_pagination = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # 统计数据 - 只保留本月支出
    today = date.today()
    monthly_total = db.session.query(func.sum(ThirdPartyBill.amount))\
        .filter(extract('year', ThirdPartyBill.bill_date) == today.year,
                extract('month', ThirdPartyBill.bill_date) == today.month).scalar() or 0
    
    return render_template('third_party/list.html',
                         bills=bills_pagination.items,
                         pagination=bills_pagination,
                         monthly_total=monthly_total,
                         current_type=bill_type,
                         start_date=start_date,
                         end_date=end_date,
                         default_end_date=default_end_date)

@bp.route('/add', methods=['GET', 'POST'])
@admin_required
def add_bill():
    """添加第三方账单"""
    if request.method == 'POST':
        try:
            bill = ThirdPartyBill(
                bill_type=request.form['provider_type'],
                vendor_name=request.form['provider_name'],
                amount=float(request.form['amount']),
                bill_date=datetime.strptime(request.form['bill_date'], '%Y-%m-%d').date(),
                due_date=None,  # 不再使用到期日期
                payment_status='paid',  # 直接设为已支付，因为bill_date就是支付日期
                invoice_number=request.form.get('bill_number'),
                service_description=request.form.get('description'),
                payment_date=datetime.strptime(request.form['bill_date'], '%Y-%m-%d').date()  # 支付日期与账单日期相同
            )
            
            db.session.add(bill)
            db.session.commit()
            
            flash('第三方账单添加成功！', 'success')
            return redirect(url_for('third_party.list_bills'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加第三方账单失败：{str(e)}', 'danger')
    
    return render_template('third_party/form.html', 
                         bill=None, 
                         action='add',
                         today=date.today().strftime('%Y-%m-%d'))

@bp.route('/<int:bill_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_bill(bill_id):
    """编辑第三方账单"""
    bill = ThirdPartyBill.query.get_or_404(bill_id)
    
    if request.method == 'POST':
        try:
            bill.bill_type = request.form['provider_type']
            bill.vendor_name = request.form['provider_name']
            bill.amount = float(request.form['amount'])
            bill.bill_date = datetime.strptime(request.form['bill_date'], '%Y-%m-%d').date()
            bill.due_date = None  # 不再使用到期日期
            bill.payment_status = 'paid'  # 直接设为已支付
            bill.invoice_number = request.form.get('bill_number')
            bill.service_description = request.form.get('description')
            bill.payment_date = datetime.strptime(request.form['bill_date'], '%Y-%m-%d').date()  # 支付日期与账单日期相同
            bill.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            flash('第三方账单更新成功！', 'success')
            return redirect(url_for('third_party.list_bills'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新第三方账单失败：{str(e)}', 'danger')
    
    return render_template('third_party/form.html', 
                         bill=bill, 
                         action='edit')

@bp.route('/<int:bill_id>/view')
@admin_required
def view_bill(bill_id):
    """查看第三方账单详情"""
    bill = ThirdPartyBill.query.get_or_404(bill_id)
    return render_template('third_party/detail.html', bill=bill)

@bp.route('/<int:bill_id>/delete', methods=['POST'])
@admin_required
def delete_bill(bill_id):
    """删除第三方账单"""
    bill = ThirdPartyBill.query.get_or_404(bill_id)
    
    try:
        db.session.delete(bill)
        db.session.commit()
        flash('第三方账单删除成功！', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除第三方账单失败：{str(e)}', 'danger')
    
    return redirect(url_for('third_party.list_bills'))



@bp.route('/monthly-report')
@admin_required
def monthly_report():
    """月度报表"""
    # 获取筛选条件
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 查询当月的第三方账单
    bills = ThirdPartyBill.query.filter(
        extract('year', ThirdPartyBill.bill_date) == year,
        extract('month', ThirdPartyBill.bill_date) == month
    ).order_by(ThirdPartyBill.bill_date.desc()).all()
    
    # 计算统计数据
    total_amount = sum(float(bill.amount) for bill in bills)
    
    return render_template('third_party/monthly_report.html',
                         bills=bills,
                         total_amount=total_amount,
                         year=year,
                         month=month)

@bp.route('/export-monthly-excel')
@admin_required
def export_monthly_excel():
    """导出月度Excel报表"""
    try:
        # 获取筛选条件
        year = request.args.get('year', date.today().year, type=int)
        month = request.args.get('month', date.today().month, type=int)
        
        # 查询数据
        bills = ThirdPartyBill.query.filter(
            extract('year', ThirdPartyBill.bill_date) == year,
            extract('month', ThirdPartyBill.bill_date) == month
        ).order_by(ThirdPartyBill.bill_date.desc()).all()
        
        # 创建工作簿
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"{year}年{month}月第三方账单"
        
        # 设置标题
        headers = ['支付日期', '服务类型', '服务商', '服务描述', '金额', '发票号码', '创建时间']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')
            cell.fill = PatternFill(start_color='CCCCCC', end_color='CCCCCC', fill_type='solid')
        
        # 定义类型映射
        bill_type_mapping = {
            'legal': '律师服务',
            'contractor': '承包商服务',
            'designer': '建筑设计',
            'government': '政府费用'
        }
        
        # 填充数据
        for row, bill in enumerate(bills, 2):
            ws.cell(row=row, column=1, value=bill.bill_date.strftime('%Y-%m-%d') if bill.bill_date else '')
            # 使用中文类型显示
            bill_type_chinese = bill_type_mapping.get(bill.bill_type, bill.bill_type or '')
            ws.cell(row=row, column=2, value=bill_type_chinese)
            ws.cell(row=row, column=3, value=bill.vendor_name or '')
            ws.cell(row=row, column=4, value=bill.service_description or '')
            ws.cell(row=row, column=5, value=float(bill.amount))
            ws.cell(row=row, column=6, value=bill.invoice_number or '')
            ws.cell(row=row, column=7, value=bill.created_at.strftime('%Y-%m-%d %H:%M') if bill.created_at else '')
        
        # 调整列宽
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
        
        # 保存到内存
        output = io.BytesIO()
        wb.save(output)
        wb.close()  # 确保工作簿正确关闭
        output.seek(0)
        
        # 创建响应
        filename = f"{year}_{month}_third_party_report.xlsx"
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )
    
    except Exception as e:
        flash(f'导出Excel失败：{str(e)}', 'danger')
        return redirect(url_for('third_party.monthly_report'))

@bp.route('/vendors')
@admin_required
def vendors_list():
    """服务商列表"""
    vendors = db.session.query(ThirdPartyBill.vendor_name)\
        .distinct()\
        .filter(ThirdPartyBill.vendor_name.isnot(None))\
        .order_by(ThirdPartyBill.vendor_name).all()
    
    return render_template('third_party/vendors.html', vendors=vendors) 