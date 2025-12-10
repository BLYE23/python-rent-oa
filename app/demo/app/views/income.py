"""
收入记录管理视图
管理租金收入、服务费收入、其他收入
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from app import db
from app.models.income_records import IncomeRecord
from app.models.tenant import Tenant
from app.models.rooms import Room
from app.utils.decorators import admin_required
from datetime import datetime, date
from sqlalchemy import extract, func

# 创建蓝图
bp = Blueprint('income', __name__, url_prefix='/income')

@bp.route('/')
@admin_required
def list_records():
    """收入记录列表页"""
    page = request.args.get('page', 1, type=int)
    per_page = 15
    income_type = request.args.get('income_type', '')
    tenant_id = request.args.get('tenant_id', '', type=str)
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    
    # 设置默认开始日期为每月1号
    today = date.today()
    if not date_from:
        date_from = today.replace(day=1).strftime('%Y-%m-%d')
    
    # 设置默认结束日期为今天
    default_date_to = today.strftime('%Y-%m-%d')
    
    # 构建查询
    query = IncomeRecord.query
    
    if income_type:
        query = query.filter_by(income_type=income_type)
    
    if tenant_id:
        query = query.filter_by(tenant_id=tenant_id)
        
    if date_from:
        try:
            from_date = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(IncomeRecord.income_date >= from_date)
        except ValueError:
            pass
            
    if date_to:
        try:
            to_date = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(IncomeRecord.income_date <= to_date)
        except ValueError:
            pass
    
    # 按日期降序排列
    query = query.order_by(IncomeRecord.income_date.desc())
    
    # 分页
    records_pagination = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # 统计数据
    today = date.today()
    current_month = today.replace(day=1)
    
    monthly_stats = {
        'rent_income': db.session.query(func.sum(IncomeRecord.amount))
                      .filter(IncomeRecord.income_type == '房租',
                             extract('year', IncomeRecord.income_date) == today.year,
                             extract('month', IncomeRecord.income_date) == today.month).scalar() or 0,
        'service_income': db.session.query(func.sum(IncomeRecord.amount))
                         .filter(IncomeRecord.income_type == '服务费',
                                extract('year', IncomeRecord.income_date) == today.year,
                                extract('month', IncomeRecord.income_date) == today.month).scalar() or 0,
        'other_income': db.session.query(func.sum(IncomeRecord.amount))
                       .filter(IncomeRecord.income_type == '其他',
                              extract('year', IncomeRecord.income_date) == today.year,
                              extract('month', IncomeRecord.income_date) == today.month).scalar() or 0
    }
    
    monthly_stats['total_income'] = monthly_stats['rent_income'] + monthly_stats['service_income'] + monthly_stats['other_income']
    
    # 获取活跃租客和区域
    tenants = Tenant.query.filter_by(is_active=True).all()
    
    return render_template('income/list.html',
                         records=records_pagination.items,
                         pagination=records_pagination,
                         monthly_stats=monthly_stats,
                         monthly_total=monthly_stats['total_income'],
                         rent_total=monthly_stats['rent_income'],
                         service_total=monthly_stats['service_income'],
                         other_total=monthly_stats['other_income'],
                         tenants=tenants,
                         current_type=income_type,
                         current_tenant_id=tenant_id,
                         current_income_type=income_type,
                         default_date_from=date_from,
                         default_date_to=default_date_to)

@bp.route('/add-rent', methods=['GET', 'POST'])
@admin_required
def add_rent():
    """录入房租收入"""
    if request.method == 'POST':
        try:
            record = IncomeRecord(
                income_type='房租',
                tenant_id=int(request.form['tenant_id']) if request.form.get('tenant_id') else None,
                room_id=int(request.form['room_id']) if request.form.get('room_id') else None,
                amount=float(request.form['amount']),
                income_date=datetime.strptime(request.form['income_date'], '%Y-%m-%d').date(),
                payment_method=request.form.get('payment_method'),
                description=request.form.get('description'),
                invoice_number=request.form.get('invoice_number')
            )
            
            db.session.add(record)
            db.session.commit()
            
            flash('房租收入记录添加成功！', 'success')
            return redirect(url_for('income.list_records', income_type='房租'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加收入记录失败：{str(e)}', 'danger')
    
    # 获取活跃租客和房间
    tenants = Tenant.query.filter_by(is_active=True).all()
    rooms = Room.query.filter_by(rental_status='已出租').all()
    
    return render_template('income/rent_form.html', 
                         tenants=tenants, 
                         rooms=rooms,
                         today=date.today().strftime('%Y-%m-%d'))

@bp.route('/add-other', methods=['GET', 'POST'])
@admin_required
def add_other():
    """录入其他收入"""
    if request.method == 'POST':
        try:
            income_type_param = request.form.get('income_type', request.args.get('type', '其他'))
            # 根据参数确定收入类型
            if income_type_param == 'service':
                income_type = '服务费'
            elif income_type_param == 'other':
                income_type = '其他'
            else:
                income_type = income_type_param
            
            # 验证关联租客为必填项
            tenant_id = request.form.get('tenant_id')
            if not tenant_id:
                flash('关联租客为必填项，请选择租客！', 'danger')
                # 获取活跃租客用于重新渲染表单
                tenants = Tenant.query.filter_by(is_active=True).all()
                return render_template('income/other_form.html', 
                                     tenants=tenants,
                                     today=date.today().strftime('%Y-%m-%d'))
            
            record = IncomeRecord(
                income_type=income_type,
                tenant_id=int(tenant_id),
                amount=float(request.form['amount']),
                income_date=datetime.strptime(request.form['income_date'], '%Y-%m-%d').date(),
                payment_method=request.form.get('payment_method'),
                description=request.form.get('description'),
                invoice_number=request.form.get('invoice_number')
            )
            
            db.session.add(record)
            db.session.commit()
            
            type_name = '服务费收入' if income_type == '服务费' else '其他收入'
            flash(f'{type_name}记录添加成功！', 'success')
            return redirect(url_for('income.list_records', income_type=income_type))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加收入记录失败：{str(e)}', 'danger')
    
    # 获取活跃租客
    tenants = Tenant.query.filter_by(is_active=True).all()
    
    return render_template('income/other_form.html', 
                         tenants=tenants,
                         today=date.today().strftime('%Y-%m-%d'))

@bp.route('/<int:record_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_record(record_id):
    """编辑收入记录"""
    record = IncomeRecord.query.get_or_404(record_id)
    
    if request.method == 'POST':
        try:
            record.tenant_id = int(request.form['tenant_id']) if request.form.get('tenant_id') else None
            record.room_id = int(request.form['room_id']) if request.form.get('room_id') else None
            record.amount = float(request.form['amount'])
            record.income_date = datetime.strptime(request.form['income_date'], '%Y-%m-%d').date()
            record.payment_method = request.form.get('payment_method')
            record.description = request.form.get('description')
            record.invoice_number = request.form.get('invoice_number')
            record.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            flash('收入记录更新成功！', 'success')
            return redirect(url_for('income.list_records'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新收入记录失败：{str(e)}', 'danger')
    
    # 获取活跃租客和房间
    tenants = Tenant.query.filter_by(is_active=True).all()
    rooms = Room.query.all()
    
    return render_template('income/edit_form.html', 
                         record=record,
                         tenants=tenants, 
                         rooms=rooms)

@bp.route('/<int:record_id>/delete', methods=['POST'])
@admin_required
def delete_record(record_id):
    """删除收入记录"""
    record = IncomeRecord.query.get_or_404(record_id)
    
    try:
        db.session.delete(record)
        db.session.commit()
        flash('收入记录删除成功！', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除收入记录失败：{str(e)}', 'danger')
    
    return redirect(url_for('income.list_records'))

@bp.route('/api/tenant-room/<int:tenant_id>')
@admin_required
def api_get_room_by_tenant(tenant_id):
    """API: 根据租客ID获取区域信息"""
    tenant = Tenant.query.get_or_404(tenant_id)
    return jsonify({
        'room_id': tenant.room_id,
        'room_number': tenant.room.room_number if tenant.room else None,
        'monthly_rent': float(tenant.monthly_rent) if tenant.monthly_rent else 0
    })

@bp.route('/overdue')
@admin_required
def overdue_list():
    """逾期未付租金列表 - 使用改进的逾期计算逻辑"""
    from dateutil.relativedelta import relativedelta
    import calendar
    
    overdue_tenants = []
    today = date.today()
    
    for tenant in Tenant.query.filter_by(is_active=True).all():
        # 检查租客是否已经入住且有缴费日期设置
        if not tenant.rent_due_day or not tenant.move_in_date or tenant.move_in_date > today:
            continue
        
        # 计算租客入住后的第一个应缴费月份
        first_rent_month = tenant.move_in_date.replace(day=1)
        if tenant.move_in_date.day > tenant.rent_due_day:
            first_rent_month = first_rent_month + relativedelta(months=1)
        
        # 检查从第一个应缴费月份到现在的每个月份
        current_check_month = first_rent_month
        earliest_overdue = None
        
        while current_check_month <= today.replace(day=1):
            # 计算该月的实际应缴费日期（考虑月份天数）
            month_days = calendar.monthrange(current_check_month.year, current_check_month.month)[1]
            actual_due_day = min(tenant.rent_due_day, month_days)
            actual_due_date = current_check_month.replace(day=actual_due_day)
            
            # 只检查已经过期的月份
            if today > actual_due_date:
                # 检查该月是否已支付租金
                monthly_payment = IncomeRecord.query.filter(
                    IncomeRecord.tenant_id == tenant.id,
                    IncomeRecord.income_type == '房租',
                    extract('year', IncomeRecord.income_date) == current_check_month.year,
                    extract('month', IncomeRecord.income_date) == current_check_month.month
                ).first()
                
                if not monthly_payment:
                    # 发现逾期月份
                    if earliest_overdue is None:
                        earliest_overdue = {
                            'due_date': actual_due_date,
                            'month': current_check_month
                        }
            
            # 检查下一个月
            current_check_month = current_check_month + relativedelta(months=1)
        
        # 如果发现逾期，添加到结果列表
        if earliest_overdue:
            overdue_days = (today - earliest_overdue['due_date']).days
            overdue_tenants.append({
                'tenant': tenant,
                'overdue_days': overdue_days,
                'amount_due': tenant.overdue_amount,  # 使用模型的overdue_amount属性
                'overdue_month': f"{earliest_overdue['month'].year}年{earliest_overdue['month'].month:02d}月"
            })
    
    return render_template('income/overdue.html', overdue_tenants=overdue_tenants)

@bp.route('/monthly-report')
@admin_required
def monthly_report():
    """月度收入报表"""
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的收入数据
    monthly_records = IncomeRecord.query.filter(
        extract('year', IncomeRecord.income_date) == year,
        extract('month', IncomeRecord.income_date) == month
    ).order_by(IncomeRecord.income_date.desc()).all()
    
    # 按类型统计
    stats_by_type = {}
    for record in monthly_records:
        income_type = record.income_type
        if income_type not in stats_by_type:
            stats_by_type[income_type] = {'amount': 0, 'count': 0}
        stats_by_type[income_type]['amount'] += float(record.amount)
        stats_by_type[income_type]['count'] += 1
    
    return render_template('income/monthly_report.html',
                         records=monthly_records,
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
        return redirect(url_for('income.monthly_report'))
    
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的收入数据
    monthly_records = IncomeRecord.query.filter(
        extract('year', IncomeRecord.income_date) == year,
        extract('month', IncomeRecord.income_date) == month
    ).order_by(IncomeRecord.income_date.desc()).all()
    
    try:
        # 创建Excel文件
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        
        # 创建工作表 - 使用英文工作表名避免编码问题
        worksheet = workbook.add_worksheet(f'Income_Report_{year}_{month:02d}')
        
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
            'num_format': '$#,##0.00',
            'align': 'left',  # 改为左对齐
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        # 设置列宽
        worksheet.set_column('A:A', 12)  # 日期
        worksheet.set_column('B:B', 15)  # 收入类型
        worksheet.set_column('C:C', 15)  # 租客
        worksheet.set_column('D:D', 12)  # 区域
        worksheet.set_column('E:E', 15)  # 金额
        worksheet.set_column('F:F', 12)  # 支付方式
        worksheet.set_column('G:G', 25)  # 描述
        worksheet.set_column('H:H', 15)  # 发票号
        
        # 写入标题
        headers = ['日期', '收入类型', '租客', '区域', '金额', '支付方式', '描述', '发票号']
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)
        
        # 写入数据
        for row, record in enumerate(monthly_records, 1):
            worksheet.write(row, 0, record.income_date.strftime('%Y-%m-%d'), cell_format)
            worksheet.write(row, 1, record.income_type or '', cell_format)
            worksheet.write(row, 2, record.tenant.name if record.tenant else '-', cell_format)
            
            # 区域号处理
            room_number = '-'
            if record.room:
                room_number = record.room.room_number
            elif record.tenant and record.tenant.room:
                room_number = record.tenant.room.room_number
            worksheet.write(row, 3, room_number, cell_format)
            
            worksheet.write(row, 4, float(record.amount), money_format)
            worksheet.write(row, 5, record.payment_method or '-', cell_format)
            worksheet.write(row, 6, record.description or '-', cell_format)
            worksheet.write(row, 7, record.invoice_number or '-', cell_format)
        
        # 添加总计行
        if monthly_records:
            total_row = len(monthly_records) + 1
            worksheet.write(total_row, 0, '总计', header_format)
            worksheet.write(total_row, 1, '', header_format)
            worksheet.write(total_row, 2, '', header_format)
            worksheet.write(total_row, 3, '', header_format)
            total_amount = sum(float(record.amount) for record in monthly_records)
            worksheet.write(total_row, 4, total_amount, money_format)
            worksheet.write(total_row, 5, '', header_format)
            worksheet.write(total_row, 6, '', header_format)
            worksheet.write(total_row, 7, '', header_format)
        
        workbook.close()
        output.seek(0)
        
        # 生成响应 - 使用英文文件名避免编码问题
        filename = f'Income_Report_{year}_{month:02d}.xlsx'
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        return response
        
    except Exception as e:
        flash(f'导出Excel文件时发生错误：{str(e)}', 'danger')
        return redirect(url_for('income.monthly_report', year=year, month=month)) 