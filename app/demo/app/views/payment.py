from datetime import date, datetime
from decimal import Decimal

from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify, send_file
from flask_login import login_required, current_user
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models.tenant import Tenant
from app.models.payment import Payment
from app.utils.validators import validate_payment
from app.utils.charts import generate_pdf_receipt

# 创建蓝图
bp = Blueprint('payment', __name__)

@bp.route('/payments')
@login_required
def list_payments():
    """显示所有付款记录列表，支持搜索和筛选"""
    search_query = request.args.get('search', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    tenant_id = request.args.get('tenant_id', '')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    # 基础查询
    query = Payment.query.join(Tenant, Payment.tenant_id == Tenant.id)
    
    # 搜索过滤
    if search_query:
        query = query.filter(
            db.or_(
                Tenant.name.ilike(f'%{search_query}%'),
                Payment.method.ilike(f'%{search_query}%'),
                Payment.note.ilike(f'%{search_query}%')
            )
        )
    
    # 日期过滤
    if start_date:
        try:
            start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
            query = query.filter(Payment.paid_at >= start_date_obj)
        except ValueError:
            flash('开始日期格式无效', 'warning')
    
    if end_date:
        try:
            end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()
            query = query.filter(Payment.paid_at <= end_date_obj)
        except ValueError:
            flash('结束日期格式无效', 'warning')
    
    # 租客过滤
    tenant = None
    if tenant_id and tenant_id.isdigit():
        tenant_id = int(tenant_id)
        query = query.filter(Payment.tenant_id == tenant_id)
        tenant = Tenant.query.get(tenant_id)
    
    # 总金额统计
    total_amount = query.with_entities(func.sum(Payment.amount)).scalar() or Decimal('0.00')
    
    # 执行分页查询
    # 根据支付日期倒序排列
    query = query.order_by(Payment.paid_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    payments = pagination.items
    
    # 获取所有租客，用于筛选下拉框 - 修复：使用实际字段排序
    tenants = Tenant.query.order_by(Tenant.first_name, Tenant.last_name).all()
    
    return render_template('payments.html', 
                          payments=payments, 
                          pagination=pagination,
                          total_amount=total_amount,
                          tenants=tenants,
                          tenant=tenant)


@bp.route('/payments/new', methods=['GET', 'POST'])
@login_required
def add_payment():
    """添加新付款记录"""
    tenant_id = request.args.get('tenant_id')
    tenant = None
    if tenant_id:
        tenant = Tenant.query.get_or_404(tenant_id)
    
    tenants = Tenant.query.order_by(Tenant.first_name, Tenant.last_name).all()
    
    if request.method == 'POST':
        # 获取表单数据
        data = {
            'tenant_id': request.form.get('tenant_id'),
            'amount': request.form.get('amount'),
            'paid_at': request.form.get('paid_at'),
            'method': request.form.get('method'),
            'note': request.form.get('note')
        }
        
        # 验证数据
        errors = validate_payment(data)
        
        if errors:
            for field, message in errors.items():
                flash(message, 'danger')
            return render_template('payment_form.html', 
                                  form_title='添加付款记录',
                                  tenants=tenants,
                                  today=date.today(),
                                  selected_tenant=tenant,
                                  cancel_url=url_for('payment.list_payments'))
        
        # 创建新付款记录
        try:
            payment = Payment(
                tenant_id=int(data['tenant_id']),
                amount=Decimal(data['amount']),
                paid_at=datetime.strptime(data['paid_at'], '%Y-%m-%d').date(),
                method=data['method'],
                note=data['note']
            )
            
            db.session.add(payment)
            db.session.commit()
            
            flash('付款记录已添加成功', 'success')
            return redirect(url_for('payment.list_payments'))
            
        except (ValueError, SQLAlchemyError) as e:
            db.session.rollback()
            flash(f'添加付款记录失败: {str(e)}', 'danger')
    
    return render_template('payment_form.html', 
                          form_title='添加付款记录',
                          tenants=tenants,
                          today=date.today(),
                          selected_tenant=tenant,
                          cancel_url=url_for('payment.list_payments'))


@bp.route('/payments/<int:payment_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_payment(payment_id):
    """编辑付款记录"""
    payment = Payment.query.get_or_404(payment_id)
    tenants = Tenant.query.order_by(Tenant.first_name, Tenant.last_name).all()
    
    if request.method == 'POST':
        # 获取表单数据
        data = {
            'tenant_id': request.form.get('tenant_id'),
            'amount': request.form.get('amount'),
            'paid_at': request.form.get('paid_at'),
            'method': request.form.get('method'),
            'note': request.form.get('note')
        }
        
        # 验证数据
        errors = validate_payment(data)
        
        if errors:
            for field, message in errors.items():
                flash(message, 'danger')
            return render_template('payment_form.html', 
                                  form_title='编辑付款记录',
                                  payment=payment,
                                  tenants=tenants,
                                  cancel_url=url_for('payment.list_payments'))
        
        # 更新付款记录
        try:
            payment.tenant_id = int(data['tenant_id'])
            payment.amount = Decimal(data['amount'])
            payment.paid_at = datetime.strptime(data['paid_at'], '%Y-%m-%d').date()
            payment.method = data['method']
            payment.note = data['note']
            
            db.session.commit()
            
            flash('付款记录已更新成功', 'success')
            return redirect(url_for('payment.list_payments'))
            
        except (ValueError, SQLAlchemyError) as e:
            db.session.rollback()
            flash(f'更新付款记录失败: {str(e)}', 'danger')
    
    return render_template('payment_form.html', 
                          form_title='编辑付款记录',
                          payment=payment,
                          tenants=tenants,
                          cancel_url=url_for('payment.list_payments'))


@bp.route('/payments/<int:payment_id>/delete')
@login_required
def delete_payment(payment_id):
    """删除付款记录"""
    payment = Payment.query.get_or_404(payment_id)
    
    try:
        db.session.delete(payment)
        db.session.commit()
        flash('付款记录已删除成功', 'success')
    except SQLAlchemyError as e:
        db.session.rollback()
        flash(f'删除付款记录失败: {str(e)}', 'danger')
    
    return redirect(url_for('payment.list_payments'))


@bp.route('/tenants/<int:tenant_id>/payment-history')
@login_required
def tenant_payment_history(tenant_id):
    """显示指定租客的付款历史"""
    tenant = Tenant.query.get_or_404(tenant_id)
    payments = Payment.query.filter_by(tenant_id=tenant_id).order_by(Payment.paid_at.desc()).all()
    
    # 计算统计数据
    stats = {
        'total_paid': sum(payment.amount for payment in payments),
        'payment_count': len(payments),
        'avg_payment': sum(payment.amount for payment in payments) / len(payments) if payments else Decimal('0.00'),
    }
    
    # 最近6个月的付款趋势
    today = date.today()
    months_data = []
    month_labels = []
    
    for i in range(5, -1, -1):
        month = today.month - i
        year = today.year
        
        while month <= 0:
            month += 12
            year -= 1
        
        month_start = date(year, month, 1)
        if month == 12:
            month_end = date(year+1, 1, 1)
        else:
            month_end = date(year, month+1, 1)
        
        month_total = sum(payment.amount for payment in payments
                      if month_start <= payment.paid_at < month_end)
        
        months_data.append(float(month_total))
        month_labels.append(f"{year}-{month:02d}")
    
    return render_template('tenant_payment_history.html',
                          tenant=tenant,
                          payments=payments,
                          stats=stats,
                          months_data=months_data,
                          month_labels=month_labels)


@bp.route('/payments/<int:payment_id>/receipt')
@login_required
def generate_receipt(payment_id):
    """生成付款收据PDF文件"""
    payment = Payment.query.get_or_404(payment_id)
    
    # 生成PDF
    pdf_buffer = generate_pdf_receipt(payment_id)
    
    # 创建响应
    response = send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"receipt-{payment.tenant.name}-{payment.paid_at.strftime('%Y-%m-%d')}.pdf"
    )
    
    return response


@bp.route('/api/payments')
@login_required
def api_payments():
    """支付数据的API端点"""
    payments = Payment.query.order_by(Payment.paid_at.desc()).all()
    return jsonify([payment.to_dict() for payment in payments]) 