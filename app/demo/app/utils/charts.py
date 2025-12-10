import io
import base64
from datetime import date, timedelta
import calendar

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from sqlalchemy import func, extract, case, desc

from app import db
from app.models.payment import Payment
from app.models.tenant import Tenant
from app.models.income_records import IncomeRecord

# 设置matplotlib中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']  # 支持中文显示
plt.rcParams['axes.unicode_minus'] = False  # 正确显示负号

def generate_monthly_income_chart(year=None):
    """
    生成指定年度的月度收入图表
    
    参数:
        year: 需要分析的年份，默认为当前年
        
    返回:
        base64编码的图表图像
    """
    if year is None:
        year = date.today().year
    
    # 查询数据
    monthly_income = db.session.query(
        func.extract('month', Payment.paid_at).label('month'),
        func.sum(Payment.amount).label('total')
    ).filter(
        func.extract('year', Payment.paid_at) == year
    ).group_by(
        func.extract('month', Payment.paid_at)
    ).order_by(
        func.extract('month', Payment.paid_at)
    ).all()
    
    # 准备数据
    months = list(range(1, 13))
    month_names = ['一月', '二月', '三月', '四月', '五月', '六月', 
                  '七月', '八月', '九月', '十月', '十一月', '十二月']
    income_data = [0] * 12
    
    for item in monthly_income:
        month_idx = int(item.month) - 1
        income_data[month_idx] = float(item.total)
    
    # 创建图表
    plt.figure(figsize=(10, 6))
    plt.bar(months, income_data, color='#4e73df')
    plt.title(f'{year}年月度收入', fontsize=14)
    plt.xlabel('月份', fontsize=12)
    plt.ylabel('收入 (¥)', fontsize=12)
    plt.xticks(months, month_names)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    # 添加数据标签
    for i, v in enumerate(income_data):
        if v > 0:
            plt.text(i + 1, v + max(income_data) * 0.03 if max(income_data) > 0 else 100, 
                    f'¥{v:.2f}', ha='center', fontsize=9)
    
    # 将图表转换为base64编码的PNG
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight')
    buffer.seek(0)
    image_png = buffer.getvalue()
    buffer.close()
    
    # 编码图片
    graph = base64.b64encode(image_png).decode('utf-8')
    
    return graph


def generate_occupancy_chart(months=6):
    """
    生成近几个月的房屋出租率图表
    
    参数:
        months: 分析的月数，默认为6个月
        
    返回:
        base64编码的图表图像
    """
    today = date.today()
    
    # 计算开始日期，从当前月份往前推几个月
    start_date = today.replace(day=1)
    for _ in range(months - 1):
        # 获取上一个月的第一天
        last_day_prev_month = start_date.replace(day=1) - timedelta(days=1)
        start_date = last_day_prev_month.replace(day=1)
    
    # 收集每个月的数据
    date_labels = []
    occupancy_rates = []
    total_units = 10  # 假设总区域数为10

    # 处理每个月
    current_date = start_date
    for _ in range(months):
        # 获取当月最后一天
        last_day = calendar.monthrange(current_date.year, current_date.month)[1]
        month_end = current_date.replace(day=last_day)
        
        # 计算该月活跃租客数量（月底前已入住且月初后未到期的合同）
        active_tenants = Tenant.query.filter(
            Tenant.move_in_date <= month_end,
            Tenant.contract_end_date >= current_date
        ).count()
        
        # 计算出租率
        occupancy_rate = (active_tenants / total_units) * 100
        
        # 格式化日期标签
        date_label = current_date.strftime('%Y-%m')
        
        # 添加到结果列表
        date_labels.append(date_label)
        occupancy_rates.append(occupancy_rate)
        
        # 移动到下一个月
        if current_date.month == 12:
            current_date = current_date.replace(year=current_date.year + 1, month=1)
        else:
            current_date = current_date.replace(month=current_date.month + 1)
    
    # 创建图表
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # 设置颜色渐变
    colors = np.where(np.array(occupancy_rates) >= 80, '#4CAF50', 
                     np.where(np.array(occupancy_rates) >= 60, '#FFC107', '#F44336'))
    
    # 绘制柱状图
    bars = ax.bar(date_labels, occupancy_rates, color=colors, width=0.6)
    
    # 添加数据标签
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 1,
                f'{height:.1f}%', ha='center', fontsize=9)
    
    # 设置Y轴范围
    ax.set_ylim(0, 110)
    
    # 设置图表标题和标签
    plt.title('月度出租率', fontsize=14)
    plt.xlabel('月份', fontsize=12)
    plt.ylabel('出租率 (%)', fontsize=12)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    # 旋转X轴标签以避免重叠
    plt.xticks(rotation=45)
    
    # 添加阈值线
    plt.axhline(y=80, color='#4CAF50', linestyle='--', alpha=0.7, label='优秀 (≥80%)')
    plt.axhline(y=60, color='#FFC107', linestyle='--', alpha=0.7, label='良好 (≥60%)')
    
    # 添加图例
    plt.legend(loc='lower center', bbox_to_anchor=(0.5, -0.3), ncol=3)
    
    # 调整布局
    plt.tight_layout()
    
    # 将图表转换为base64编码的PNG
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight')
    buffer.seek(0)
    image_png = buffer.getvalue()
    buffer.close()
    
    # 编码图片
    graph = base64.b64encode(image_png).decode('utf-8')
    
    return graph


def generate_tenant_payment_chart(tenant_id, months=12):
    """
    生成特定租客的付款历史图表
    
    参数:
        tenant_id: 租客ID
        months: 要显示的月数，默认12个月
        
    返回:
        base64编码的图表图像
    """
    # 获取租客信息
    tenant = Tenant.query.get(tenant_id)
    if not tenant:
        return None
    
    today = date.today()
    
    # 计算开始日期
    start_date = today.replace(day=1) - timedelta(days=1)
    for _ in range(months - 1):
        last_day_prev_month = start_date.replace(day=1) - timedelta(days=1)
        start_date = last_day_prev_month.replace(day=1)
    
    # 查询付款记录
    payments = Payment.query.filter(
        Payment.tenant_id == tenant_id,
        Payment.paid_at >= start_date
    ).order_by(Payment.paid_at).all()
    
    # 准备数据
    dates = []
    payment_amounts = []
    expected_rent = []
    current_date = start_date
    
    for _ in range(months):
        month_label = current_date.strftime('%Y-%m')
        dates.append(month_label)
        
        # 计算当月实际支付金额
        month_payments = sum(float(p.amount) for p in payments 
                           if p.paid_at.strftime('%Y-%m') == month_label)
        payment_amounts.append(month_payments)
        
        # 计算当月应付租金（如果租约覆盖该月）
        if (tenant.move_in_date and tenant.move_in_date <= current_date and 
            tenant.contract_end_date and tenant.contract_end_date >= current_date and
            tenant.rent_amount):
            expected_rent.append(float(tenant.rent_amount))
        else:
            expected_rent.append(0)
        
        # 移到下一个月
        if current_date.month == 12:
            current_date = current_date.replace(year=current_date.year + 1, month=1)
        else:
            current_date = current_date.replace(month=current_date.month + 1)
    
    # 创建图表
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # 设置X轴
    x = np.arange(len(dates))
    width = 0.35
    
    # 绘制条形图
    actual_bars = ax.bar(x - width/2, payment_amounts, width, label='实际支付', color='#4e73df')
    expected_bars = ax.bar(x + width/2, expected_rent, width, label='预期租金', color='#e74a3b', alpha=0.7)
    
    # 添加数据标签
    def add_labels(bars):
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.text(bar.get_x() + bar.get_width()/2., height + 50,
                       f'¥{height:.0f}', ha='center', va='bottom', fontsize=9)
    
    add_labels(actual_bars)
    add_labels(expected_bars)
    
    # 设置标题和标签
    plt.title(f'{tenant.name} 的付款历史', fontsize=14)
    plt.xlabel('月份', fontsize=12)
    plt.ylabel('金额 (¥)', fontsize=12)
    
    # 设置X轴标签
    ax.set_xticks(x)
    ax.set_xticklabels(dates)
    plt.xticks(rotation=45)
    
    # 添加图例
    plt.legend()
    
    # 添加网格线
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    # 调整布局
    plt.tight_layout()
    
    # 将图表转换为base64编码的PNG
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight')
    buffer.seek(0)
    image_png = buffer.getvalue()
    buffer.close()
    
    # 编码图片
    graph = base64.b64encode(image_png).decode('utf-8')
    
    return graph

def generate_excel_tenant_list():
    """生成租客列表Excel文件"""
    # 获取所有租客数据
    tenants = Tenant.query.all()
    
    # 创建DataFrame
    data = []
    for tenant in tenants:
        data.append({
            '姓名': tenant.name,
            '电话': tenant.phone,
            '邮箱': tenant.email,
            '区域号': tenant.room.room_number if tenant.room else '未分配',
            '入住日期': tenant.move_in_date.strftime('%Y-%m-%d') if tenant.move_in_date else '',
            '合同到期日': tenant.contract_end_date.strftime('%Y-%m-%d') if tenant.contract_end_date else '',
            '押金': float(tenant.deposit_amount) if tenant.deposit_amount else 0,
            '月租金': float(tenant.monthly_rent) if tenant.monthly_rent else 0,
            '租金到期日': tenant.rent_due_day if tenant.rent_due_day else '',
            '状态': '有效' if tenant.contract_end_date and tenant.contract_end_date >= date.today() else '已到期'
        })
    
    df = pd.DataFrame(data)
    
    # 创建Excel文件
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, sheet_name='租客列表', index=False)
        
        # 获取workbook和worksheet对象
        workbook = writer.book
        worksheet = writer.sheets['租客列表']
        
        # 设置列宽
        for i, col in enumerate(df.columns):
            max_length = max(df[col].astype(str).apply(len).max(), len(col)) + 2
            worksheet.set_column(i, i, max_length)
    
    output.seek(0)
    return output

def generate_excel_payment_report(start_date=None, end_date=None):
    """生成付款记录Excel报表"""
    # 构建查询
    query = Payment.query.join(Tenant)
    
    if start_date:
        query = query.filter(Payment.paid_at >= start_date)
    if end_date:
        query = query.filter(Payment.paid_at <= end_date)
    
    # 获取数据
    payments = query.order_by(Payment.paid_at.desc()).all()
    
    # 创建DataFrame
    data = []
    for payment in payments:
        data.append({
            '租客': payment.tenant.name,
            '区域号': payment.tenant.room.room_number if payment.tenant.room else '未分配',
            '金额': float(payment.amount),
            '支付日期': payment.paid_at.strftime('%Y-%m-%d'),
            '支付方式': payment.method,
            '备注': payment.note
        })
    
    df = pd.DataFrame(data)
    
    # 创建Excel文件
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, sheet_name='付款记录', index=False)
        
        # 获取workbook和worksheet对象
        workbook = writer.book
        worksheet = writer.sheets['付款记录']
        
        # 设置列宽
        for i, col in enumerate(df.columns):
            max_length = max(df[col].astype(str).apply(len).max(), len(col)) + 2
            worksheet.set_column(i, i, max_length)
        
        # 添加汇总信息
        if len(df) > 0:
            total_row = len(df) + 2
            worksheet.write(total_row, 0, '总计')
            worksheet.write(total_row, 2, f'=SUM(C2:C{total_row-1})')
    
    output.seek(0)
    return output

def generate_pdf_receipt(payment_id):
    """生成付款收据PDF"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    
    # 获取付款记录
    payment = Payment.query.get_or_404(payment_id)
    
    # 创建PDF文件
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    
    # 创建内容
    content = []
    
    # 标题
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30
    )
    content.append(Paragraph('收据', title_style))
    
    # 基本信息
    info_style = ParagraphStyle(
        'Info',
        parent=styles['Normal'],
        fontSize=12,
        spaceAfter=12
    )
    
    content.extend([
        Paragraph(f'租客：{payment.tenant.name}', info_style),
        Paragraph(f'区域号：{payment.tenant.room.room_number if payment.tenant.room else "未分配"}', info_style),
        Paragraph(f'金额：¥{float(payment.amount):.2f}', info_style),
        Paragraph(f'支付日期：{payment.paid_at.strftime("%Y-%m-%d")}', info_style),
        Paragraph(f'支付方式：{payment.method}', info_style),
        Paragraph(f'备注：{payment.note or "无"}', info_style),
        Spacer(1, 30)
    ])
    
    # 生成PDF
    doc.build(content)
    buffer.seek(0)
    return buffer

def generate_pdf_tenant_contract(tenant_id):
    """生成租客合同PDF - 支持中文字体"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.units import inch
    
    # 获取租客信息
    tenant = Tenant.query.get_or_404(tenant_id)
    
    # 创建PDF文件
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, 
                           pagesize=A4,
                           rightMargin=72,
                           leftMargin=72,
                           topMargin=72,
                           bottomMargin=18)
    
    # 尝试注册中文字体，如果失败则使用默认字体
    try:
        # Windows系统中文字体路径
        font_paths = [
            'C:/Windows/Fonts/simsun.ttc',  # 宋体
            'C:/Windows/Fonts/msyh.ttc',    # 微软雅黑
            'C:/Windows/Fonts/simhei.ttf',  # 黑体
        ]
        font_registered = False
        for font_path in font_paths:
            try:
                import os
                if os.path.exists(font_path):
                    pdfmetrics.registerFont(TTFont('Chinese', font_path))
                    font_registered = True
                    break
            except:
                continue
        
        font_name = 'Chinese' if font_registered else 'Helvetica'
    except:
        font_name = 'Helvetica'
    
    # 创建内容
    content = []
    
    # 标题样式
    title_style = ParagraphStyle(
        'CustomTitle',
        fontName=font_name,
        fontSize=20,
        alignment=1,  # 居中
        spaceAfter=30,
        textColor=colors.black
    )
    
    # 正文样式
    content_style = ParagraphStyle(
        'CustomContent',
        fontName=font_name,
        fontSize=12,
        spaceAfter=12,
        leftIndent=0,
        textColor=colors.black
    )
    
    # 小标题样式
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        fontName=font_name,
        fontSize=14,
        spaceAfter=15,
        spaceBefore=15,
        textColor=colors.black
    )
    
    # 合同标题
    content.append(Paragraph('房屋租赁合同', title_style))
    content.append(Spacer(1, 20))
    
    # 合同双方
    content.append(Paragraph('合同双方', subtitle_style))
    content.append(Paragraph('甲方（出租方）：房屋管理有限公司', content_style))
    content.append(Paragraph('地址：[出租方地址]', content_style))
    content.append(Paragraph('联系电话：[出租方电话]', content_style))
    content.append(Spacer(1, 10))
    content.append(Paragraph(f'乙方（承租方）：{tenant.name}', content_style))
    content.append(Paragraph(f'联系电话：{tenant.phone}', content_style))
    if tenant.email:
        content.append(Paragraph(f'电子邮箱：{tenant.email}', content_style))
    content.append(Spacer(1, 20))
    
    # 房屋基本情况
    content.append(Paragraph('一、房屋基本情况', subtitle_style))
    room_info = tenant.room.room_number if tenant.room else "未分配区域"
    content.append(Paragraph(f'1. 房屋位置：{room_info}', content_style))
    content.append(Paragraph('2. 房屋用途：住宅', content_style))
    content.append(Paragraph('3. 房屋面积：[房屋面积] 平方米', content_style))
    content.append(Paragraph('4. 房屋配置：基本生活设施齐全', content_style))
    
    # 租赁期限
    content.append(Paragraph('二、租赁期限', subtitle_style))
    move_in = f"{tenant.move_in_date.year}年{tenant.move_in_date.month:02d}月{tenant.move_in_date.day:02d}日" if tenant.move_in_date else '未确定'
    contract_end = f"{tenant.contract_end_date.year}年{tenant.contract_end_date.month:02d}月{tenant.contract_end_date.day:02d}日" if tenant.contract_end_date else '未确定'
    content.append(Paragraph(f'租赁期限：自{move_in}起至{contract_end}止', content_style))
    
    # 租金及费用
    content.append(Paragraph('三、租金及费用', subtitle_style))
    monthly_rent = float(tenant.monthly_rent) if tenant.monthly_rent else 0
    deposit = float(tenant.deposit_amount) if tenant.deposit_amount else 0
    due_day = tenant.rent_due_day if tenant.rent_due_day else 1
    
    content.append(Paragraph(f'1. 月租金：人民币{monthly_rent:.2f}元整', content_style))
    content.append(Paragraph(f'2. 押金：人民币{deposit:.2f}元整', content_style))
    content.append(Paragraph(f'3. 租金支付方式：每月{due_day}日前支付当月租金', content_style))
    content.append(Paragraph('4. 其他费用：水电费、燃气费等由乙方承担', content_style))
    
    # 双方权利义务
    content.append(Paragraph('四、双方权利义务', subtitle_style))
    content.append(Paragraph('甲方义务：', content_style))
    content.append(Paragraph('1. 按时交付符合约定条件的房屋', content_style))
    content.append(Paragraph('2. 保证房屋的安全性和基本设施的正常使用', content_style))
    content.append(Paragraph('3. 不得随意进入租赁房屋', content_style))
    content.append(Spacer(1, 10))
    
    content.append(Paragraph('乙方义务：', content_style))
    content.append(Paragraph('1. 按时足额支付租金及相关费用', content_style))
    content.append(Paragraph('2. 合理使用房屋，保持房屋清洁', content_style))
    content.append(Paragraph('3. 未经甲方同意不得转租、转借房屋', content_style))
    content.append(Paragraph('4. 不得从事违法活动', content_style))
    
    # 违约责任
    content.append(Paragraph('五、违约责任', subtitle_style))
    content.append(Paragraph('1. 乙方逾期支付租金超过10日，甲方有权解除合同', content_style))
    content.append(Paragraph('2. 任何一方违约，违约方应承担相应的法律责任', content_style))
    content.append(Paragraph('3. 因违约解除合同的，违约方应赔偿对方损失', content_style))
    
    # 争议解决
    content.append(Paragraph('六、争议解决', subtitle_style))
    content.append(Paragraph('本合同履行过程中发生争议，双方应协商解决；协商不成的，可向有管辖权的人民法院起诉。', content_style))
    
    # 其他约定
    content.append(Paragraph('七、其他约定', subtitle_style))
    content.append(Paragraph('1. 本合同一式两份，甲乙双方各执一份', content_style))
    content.append(Paragraph('2. 本合同自双方签字之日起生效', content_style))
    content.append(Paragraph('3. 未尽事宜，双方另行协商', content_style))
    
    # 签字部分
    content.append(Spacer(1, 40))
    signature_data = [
        ['甲方（出租方）:', '', '乙方（承租方）:', ''],
        ['', '', '', ''],
        ['签字：_________________', '', '签字：_________________', ''],
        ['', '', '', ''],
        [f'签订日期：{date.today().year}年{date.today().month:02d}月{date.today().day:02d}日', '', f'签订日期：{date.today().year}年{date.today().month:02d}月{date.today().day:02d}日', '']
    ]
    
    signature_table = Table(signature_data, colWidths=[2*inch, 0.5*inch, 2*inch, 0.5*inch])
    signature_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    content.append(signature_table)
    
    # 添加分页
    from reportlab.platypus import PageBreak
    content.append(PageBreak())
    
    # ==================== 英文版合同 ====================
    
    # 英文标题样式
    title_style_en = ParagraphStyle(
        'EnglishTitle',
        fontName='Helvetica-Bold',
        fontSize=20,
        alignment=1,  # 居中
        spaceAfter=30,
        textColor=colors.black
    )
    
    # 英文正文样式
    content_style_en = ParagraphStyle(
        'EnglishContent',
        fontName='Helvetica',
        fontSize=12,
        spaceAfter=12,
        leftIndent=0,
        textColor=colors.black
    )
    
    # 英文小标题样式
    subtitle_style_en = ParagraphStyle(
        'EnglishSubtitle',
        fontName='Helvetica-Bold',
        fontSize=14,
        spaceAfter=15,
        spaceBefore=15,
        textColor=colors.black
    )
    
    # 英文合同标题
    content.append(Paragraph('RESIDENTIAL LEASE AGREEMENT', title_style_en))
    content.append(Spacer(1, 20))
    
    # 合同双方 (英文)
    content.append(Paragraph('PARTIES TO THE AGREEMENT', subtitle_style_en))
    content.append(Paragraph('LANDLORD (Party A): Property Management Company Limited', content_style_en))
    content.append(Paragraph('Address: [Landlord Address]', content_style_en))
    content.append(Paragraph('Phone: [Landlord Phone]', content_style_en))
    content.append(Spacer(1, 10))
    content.append(Paragraph(f'TENANT (Party B): {tenant.name}', content_style_en))
    content.append(Paragraph(f'Phone: {tenant.phone}', content_style_en))
    if tenant.email:
        content.append(Paragraph(f'Email: {tenant.email}', content_style_en))
    content.append(Spacer(1, 20))
    
    # 房屋基本情况 (英文)
    content.append(Paragraph('1. PROPERTY DESCRIPTION', subtitle_style_en))
    room_info_en = tenant.room.room_number if tenant.room else "Unassigned Room"
    content.append(Paragraph(f'1.1 Property Location: {room_info_en}', content_style_en))
    content.append(Paragraph('1.2 Property Use: Residential', content_style_en))
    content.append(Paragraph('1.3 Property Area: [Property Area] square meters', content_style_en))
    content.append(Paragraph('1.4 Property Facilities: Fully furnished with basic living facilities', content_style_en))
    
    # 租赁期限 (英文)
    content.append(Paragraph('2. LEASE TERM', subtitle_style_en))
    
    # 月份名称映射，避免使用locale
    month_names = ['January', 'February', 'March', 'April', 'May', 'June',
                   'July', 'August', 'September', 'October', 'November', 'December']
    
    if tenant.move_in_date:
        move_in_en = f"{month_names[tenant.move_in_date.month-1]} {tenant.move_in_date.day}, {tenant.move_in_date.year}"
    else:
        move_in_en = 'To be determined'
        
    if tenant.contract_end_date:
        contract_end_en = f"{month_names[tenant.contract_end_date.month-1]} {tenant.contract_end_date.day}, {tenant.contract_end_date.year}"
    else:
        contract_end_en = 'To be determined'
        
    content.append(Paragraph(f'Lease Term: From {move_in_en} to {contract_end_en}', content_style_en))
    
    # 租金及费用 (英文)
    content.append(Paragraph('3. RENT AND FEES', subtitle_style_en))
    content.append(Paragraph(f'3.1 Monthly Rent: RMB {monthly_rent:.2f}', content_style_en))
    content.append(Paragraph(f'3.2 Security Deposit: RMB {deposit:.2f}', content_style_en))
    content.append(Paragraph(f'3.3 Payment Method: Monthly rent due on the {due_day}th of each month', content_style_en))
    content.append(Paragraph('3.4 Other Fees: Utilities (water, electricity, gas) to be paid by Tenant', content_style_en))
    
    # 双方权利义务 (英文)
    content.append(Paragraph('4. RIGHTS AND OBLIGATIONS', subtitle_style_en))
    content.append(Paragraph('Landlord Obligations:', content_style_en))
    content.append(Paragraph('4.1 Deliver the property in agreed condition on time', content_style_en))
    content.append(Paragraph('4.2 Ensure safety and normal operation of basic facilities', content_style_en))
    content.append(Paragraph('4.3 Not to enter the leased property without permission', content_style_en))
    content.append(Spacer(1, 10))
    
    content.append(Paragraph('Tenant Obligations:', content_style_en))
    content.append(Paragraph('4.4 Pay rent and related fees on time and in full', content_style_en))
    content.append(Paragraph('4.5 Use the property reasonably and keep it clean', content_style_en))
    content.append(Paragraph('4.6 Not to sublet or lend the property without Landlord consent', content_style_en))
    content.append(Paragraph('4.7 Not to engage in illegal activities', content_style_en))
    
    # 违约责任 (英文)
    content.append(Paragraph('5. BREACH OF CONTRACT', subtitle_style_en))
    content.append(Paragraph('5.1 If Tenant delays rent payment for more than 10 days, Landlord may terminate the contract', content_style_en))
    content.append(Paragraph('5.2 Any party in breach shall bear corresponding legal responsibilities', content_style_en))
    content.append(Paragraph('5.3 The breaching party shall compensate the other party for losses', content_style_en))
    
    # 争议解决 (英文)
    content.append(Paragraph('6. DISPUTE RESOLUTION', subtitle_style_en))
    content.append(Paragraph('Disputes arising during contract performance shall be resolved through consultation; if consultation fails, parties may file a lawsuit with a court of competent jurisdiction.', content_style_en))
    
    # 其他约定 (英文)
    content.append(Paragraph('7. OTHER PROVISIONS', subtitle_style_en))
    content.append(Paragraph('7.1 This contract is made in duplicate, with each party holding one copy', content_style_en))
    content.append(Paragraph('7.2 This contract takes effect from the date of signing by both parties', content_style_en))
    content.append(Paragraph('7.3 Matters not covered herein shall be negotiated separately', content_style_en))
    
    # 签字部分 (英文)
    content.append(Spacer(1, 40))
    
    # 当前日期格式化
    today_en = f"{month_names[date.today().month-1]} {date.today().day}, {date.today().year}"
    
    signature_data_en = [
        ['LANDLORD (Party A):', '', 'TENANT (Party B):', ''],
        ['', '', '', ''],
        ['Signature: _________________', '', 'Signature: _________________', ''],
        ['', '', '', ''],
        [f'Date: {today_en}', '', f'Date: {today_en}', '']
    ]
    
    signature_table_en = Table(signature_data_en, colWidths=[2*inch, 0.5*inch, 2*inch, 0.5*inch])
    signature_table_en.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    content.append(signature_table_en)
    
    # 生成PDF
    doc.build(content)
    buffer.seek(0)
    return buffer


def generate_income_trend_chart(months=6):
    """
    生成月度收入趋势图表
    
    参数:
        months: 显示的月数，6或12
        
    返回:
        base64编码的图表图像
    """
    today = date.today()
    current_month = today.month
    current_year = today.year
    
    # 生成最近几个月的数据
    months_data = []
    income_data = []
    
    for i in range(months - 1, -1, -1):
        month = current_month - i
        year = current_year
        
        while month <= 0:
            month += 12
            year -= 1
        
        # 查询该月收入
        month_income = db.session.query(func.sum(IncomeRecord.amount))\
            .filter(extract('year', IncomeRecord.income_date) == year,
                    extract('month', IncomeRecord.income_date) == month)\
            .scalar() or 0
        
        month_name = f"{month:02d}月"
        months_data.append(month_name)
        income_data.append(float(month_income))
    
    # 创建更美观的图表
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # 设置图表背景色
    fig.patch.set_facecolor('#f8f9fa')
    ax.set_facecolor('#ffffff')
    
    # 创建x轴位置
    x_pos = np.arange(len(months_data))
    
    # 绘制折线图 - 使用渐变色和美观样式
    line = ax.plot(x_pos, income_data, color='#2E86AB', linewidth=4, 
                   marker='o', markersize=12, markerfacecolor='#A23B72', 
                   markeredgecolor='#ffffff', markeredgewidth=3,
                   label='Monthly Income', alpha=0.9)
    
    # 添加阴影填充
    ax.fill_between(x_pos, income_data, alpha=0.25, color='#87CEEB')
    
    # 设置标题和标签（使用英文避免字体问题）
    ax.set_title('Monthly Income Trend', fontsize=20, fontweight='bold', 
                 color='#2C3E50', pad=20)
    ax.set_xlabel('Month', fontsize=14, fontweight='bold', color='#34495E')
    ax.set_ylabel('Income ($)', fontsize=14, fontweight='bold', color='#34495E')
    
    # 设置X轴标签
    ax.set_xticks(x_pos)
    ax.set_xticklabels(months_data, fontsize=12, color='#2C3E50')
    
    # 设置Y轴标签颜色
    ax.tick_params(axis='y', labelcolor='#2C3E50', labelsize=12)
    
    # 添加网格 - 更美观的样式
    ax.grid(True, linestyle='--', alpha=0.6, color='#BDC3C7', linewidth=1)
    ax.set_axisbelow(True)
    
    # 添加数据标签 - 美化样式
    for i, v in enumerate(income_data):
        if v > 0:
            ax.annotate(f'${v:.0f}', (i, v), 
                       textcoords="offset points", 
                       xytext=(0,15), ha='center', fontsize=11, 
                       fontweight='bold', color='#2C3E50',
                       bbox=dict(boxstyle="round,pad=0.3", facecolor='#ECF0F1', 
                                edgecolor='#BDC3C7', alpha=0.8))
    
    # 设置边框样式
    for spine in ax.spines.values():
        spine.set_color('#BDC3C7')
        spine.set_linewidth(1.5)
    
    # 调整布局
    plt.tight_layout()
    
    # 将图表转换为base64编码的PNG - 提高分辨率
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight', dpi=300, 
                facecolor='#f8f9fa', edgecolor='none')
    buffer.seek(0)
    image_png = buffer.getvalue()
    buffer.close()
    plt.close()
    
    # 编码图片
    graph = base64.b64encode(image_png).decode('utf-8')
    
    return graph


def generate_payment_method_chart(year=None):
    """
    生成付款方式分布饼状图
    
    参数:
        year: 统计年份，默认为当前年
        
    返回:
        base64编码的图表图像
    """
    if year is None:
        year = date.today().year
    
    # 查询付款方式分布数据
    payment_methods = db.session.query(
        IncomeRecord.payment_method,
        func.count(IncomeRecord.id).label('count'),
        func.sum(IncomeRecord.amount).label('total')
    ).filter(
        extract('year', IncomeRecord.income_date) == year
    ).group_by(IncomeRecord.payment_method).all()
    
    if not payment_methods:
        # 如果没有数据，创建空图表
        plt.figure(figsize=(8, 6))
        plt.text(0.5, 0.5, '暂无付款数据', ha='center', va='center', 
                fontsize=16, transform=plt.gca().transAxes)
        plt.axis('off')
        
        buffer = io.BytesIO()
        plt.savefig(buffer, format='png', bbox_inches='tight')
        buffer.seek(0)
        image_png = buffer.getvalue()
        buffer.close()
        plt.close()
        
        return base64.b64encode(image_png).decode('utf-8')
    
    # 准备数据
    methods = []
    amounts = []
    colors = ['#4e73df', '#1cc88a', '#36b9cc', '#f6c23e', '#e74a3b', '#858796']
    
    for method in payment_methods:
        method_name = method.payment_method or '未指定'
        methods.append(method_name)
        amounts.append(float(method.total))
    
    # 创建饼状图
    plt.figure(figsize=(10, 8))
    
    # 绘制饼状图
    wedges, texts, autotexts = plt.pie(amounts, labels=methods, colors=colors[:len(methods)], 
                                       autopct='%1.1f%%', startangle=90)
    
    # 设置标题
    plt.title(f'{year}年付款方式分布', fontsize=16, fontweight='bold', pad=20)
    
    # 调整文字样式
    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontsize(10)
        autotext.set_fontweight('bold')
    
    for text in texts:
        text.set_fontsize(10)
    
    # 添加图例，显示具体金额
    legend_labels = [f'{method}: ¥{amount:.0f}' for method, amount in zip(methods, amounts)]
    plt.legend(wedges, legend_labels, title="付款方式及金额", 
              loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
    
    # 确保饼状图是圆形
    plt.axis('equal')
    
    # 调整布局
    plt.tight_layout()
    
    # 将图表转换为base64编码的PNG
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight', dpi=100)
    buffer.seek(0)
    image_png = buffer.getvalue()
    buffer.close()
    plt.close()
    
    # 编码图片
    graph = base64.b64encode(image_png).decode('utf-8')
    
    return graph 

def generate_fixed_expense_trend_chart(months=6):
    """
    生成固定支出月度趋势图表
    
    参数:
        months: 显示的月数，6或12
        
    返回:
        base64编码的图表图像
    """
    today = date.today()
    current_month = today.month
    current_year = today.year
    
    # 导入固定支出模型
    from app.models.recurring_bills import MonthlyExpense
    
    # 生成最近几个月的数据
    months_data = []
    expense_data = []
    
    for i in range(months - 1, -1, -1):
        month = current_month - i
        year = current_year
        
        while month <= 0:
            month += 12
            year -= 1
        
        # 查询该月固定支出
        month_expense = db.session.query(func.sum(MonthlyExpense.amount))\
            .filter(extract('year', MonthlyExpense.expense_date) == year,
                    extract('month', MonthlyExpense.expense_date) == month)\
            .scalar() or 0
        
        month_name = f"{month:02d}月"
        months_data.append(month_name)
        expense_data.append(float(month_expense))
    
    # 创建图表
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # 设置图表背景色
    fig.patch.set_facecolor('#f8f9fa')
    ax.set_facecolor('#ffffff')
    
    # 创建x轴位置
    x_pos = np.arange(len(months_data))
    
    # 绘制折线图 - 使用红色系表示支出
    line = ax.plot(x_pos, expense_data, color='#E74C3C', linewidth=4, 
                   marker='s', markersize=12, markerfacecolor='#C0392B', 
                   markeredgecolor='#ffffff', markeredgewidth=3,
                   label='Monthly Fixed Expenses', alpha=0.9)
    
    # 添加阴影填充
    ax.fill_between(x_pos, expense_data, alpha=0.25, color='#FADBD8')
    
    # 设置标题和标签
    ax.set_title('固定支出月度趋势', fontsize=20, fontweight='bold', 
                 color='#2C3E50', pad=20)
    ax.set_xlabel('月份', fontsize=14, fontweight='bold', color='#34495E')
    ax.set_ylabel('支出金额 ($)', fontsize=14, fontweight='bold', color='#34495E')
    
    # 设置X轴标签
    ax.set_xticks(x_pos)
    ax.set_xticklabels(months_data, fontsize=12, color='#2C3E50')
    
    # 设置Y轴标签颜色
    ax.tick_params(axis='y', labelcolor='#2C3E50', labelsize=12)
    
    # 添加网格
    ax.grid(True, linestyle='--', alpha=0.6, color='#BDC3C7', linewidth=1)
    ax.set_axisbelow(True)
    
    # 添加数据标签
    for i, v in enumerate(expense_data):
        if v > 0:
            ax.annotate(f'${v:.0f}', (i, v), 
                       textcoords="offset points", 
                       xytext=(0,15), ha='center', fontsize=11, 
                       fontweight='bold', color='#2C3E50',
                       bbox=dict(boxstyle="round,pad=0.3", facecolor='#FADBD8', 
                                edgecolor='#E74C3C', alpha=0.8))
    
    # 设置边框样式
    for spine in ax.spines.values():
        spine.set_color('#BDC3C7')
        spine.set_linewidth(1.5)
    
    # 调整布局
    plt.tight_layout()
    
    # 将图表转换为base64编码的PNG
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight', dpi=300, 
                facecolor='#f8f9fa', edgecolor='none')
    buffer.seek(0)
    image_png = buffer.getvalue()
    buffer.close()
    plt.close()
    
    # 编码图片
    graph = base64.b64encode(image_png).decode('utf-8')
    
    return graph


def generate_fixed_expense_pie_chart(months=6):
    """
    生成固定支出类型构成饼图
    
    参数:
        months: 分析的月数，默认为6个月
        
    返回:
        base64编码的图表图像
    """
    today = date.today()
    current_month = today.month
    current_year = today.year
    
    # 导入固定支出模型
    from app.models.recurring_bills import MonthlyExpense
    
    # 计算开始日期
    start_date = today.replace(day=1)
    for _ in range(months - 1):
        last_day_prev_month = start_date.replace(day=1) - timedelta(days=1)
        start_date = last_day_prev_month.replace(day=1)
    
    # 查询指定时间范围内的固定支出，按类型分组
    expense_by_type = db.session.query(
        MonthlyExpense.expense_type,
        func.sum(MonthlyExpense.amount).label('total_amount'),
        func.count(MonthlyExpense.id).label('count')
    ).filter(
        MonthlyExpense.expense_date >= start_date
    ).group_by(
        MonthlyExpense.expense_type
    ).order_by(
        func.sum(MonthlyExpense.amount).desc()
    ).all()
    
    if not expense_by_type:
        # 如果没有数据，返回空图表
        fig, ax = plt.subplots(figsize=(10, 8))
        ax.text(0.5, 0.5, '暂无固定支出数据', 
                ha='center', va='center', fontsize=16, color='#7F8C8D')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis('off')
        
        buffer = io.BytesIO()
        plt.savefig(buffer, format='png', bbox_inches='tight', dpi=300)
        buffer.seek(0)
        image_png = buffer.getvalue()
        buffer.close()
        plt.close()
        
        return base64.b64encode(image_png).decode('utf-8')
    
    # 准备数据
    labels = []
    sizes = []
    colors = ['#E74C3C', '#3498DB', '#2ECC71', '#F39C12', '#9B59B6', '#1ABC9C']
    
    for expense_type, total_amount, count in expense_by_type:
        # 获取支出类型的显示名称
        type_display_map = {
            'utilities': '水电费',
            'internet': '网络费', 
            'property': '物业费',
            'maintenance': '维护费',
            'insurance': '保险费',
            'other': '其他费用'
        }
        display_name = type_display_map.get(expense_type, expense_type)
        labels.append(f"{display_name}\n(${float(total_amount):.0f})")
        sizes.append(float(total_amount))
    
    # 创建饼图
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # 设置图表背景
    fig.patch.set_facecolor('#f8f9fa')
    ax.set_facecolor('#ffffff')
    
    # 绘制饼图
    wedges, texts, autotexts = ax.pie(sizes, labels=labels, colors=colors[:len(sizes)],
                                       autopct='%1.1f%%', startangle=90,
                                       textprops={'fontsize': 12, 'fontweight': 'bold'},
                                       pctdistance=0.85)
    
    # 美化百分比标签
    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontweight('bold')
        autotext.set_fontsize(11)
    
    # 设置标题
    ax.set_title('固定支出类型构成', fontsize=18, fontweight='bold', 
                 color='#2C3E50', pad=20)
    
    # 添加图例
    ax.legend(wedges, labels, title="支出类型", loc="center left", 
              bbox_to_anchor=(1, 0, 0.5, 1), fontsize=11)
    
    # 确保饼图是圆形的
    ax.axis('equal')
    
    # 调整布局
    plt.tight_layout()
    
    # 将图表转换为base64编码的PNG
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight', dpi=300,
                facecolor='#f8f9fa', edgecolor='none')
    buffer.seek(0)
    image_png = buffer.getvalue()
    buffer.close()
    plt.close()
    
    # 编码图片
    graph = base64.b64encode(image_png).decode('utf-8')
    
    return graph 