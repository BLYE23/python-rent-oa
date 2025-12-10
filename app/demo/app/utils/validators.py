import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from app.models.tenant import Tenant

def validate_tenant(data):
    """验证租客表单数据"""
    errors = {}
    
    # 必填字段验证 - 修改为支持first_name和last_name
    if not data.get('first_name'):
        errors['first_name'] = '名不能为空'
    elif len(data['first_name'].strip()) < 1:
        errors['first_name'] = '名至少需要1个字符'
    elif len(data['first_name'].strip()) > 50:
        errors['first_name'] = '名不能超过50个字符'
    elif not re.match(r'^[\w\s.\'-]+$', data['first_name']):
        errors['first_name'] = '名包含无效字符'
    
    if not data.get('last_name'):
        errors['last_name'] = '姓不能为空'
    elif len(data['last_name'].strip()) < 1:
        errors['last_name'] = '姓至少需要1个字符'
    elif len(data['last_name'].strip()) > 50:
        errors['last_name'] = '姓不能超过50个字符'
    elif not re.match(r'^[\w\s.\'-]+$', data['last_name']):
        errors['last_name'] = '姓包含无效字符'
    
    if not data.get('room_number'):
        errors['room_number'] = '区域号不能为空'
    elif len(data['room_number'].strip()) > 20:
        errors['room_number'] = '区域号不能超过20个字符'
    elif not re.match(r'^[A-Za-z0-9\-_]+$', data['room_number']):
        errors['room_number'] = '区域号包含无效字符'
    
    # 日期验证 - 修改为可选字段
    try:
        if data.get('move_in_date'):
            try:
                move_in_date = datetime.strptime(data['move_in_date'], '%Y-%m-%d').date()
            except ValueError:
                errors['move_in_date'] = '入住日期格式无效，请使用YYYY-MM-DD格式'
            
        if data.get('contract_end_date'):
            try:
                contract_end_date = datetime.strptime(data['contract_end_date'], '%Y-%m-%d').date()
            except ValueError:
                errors['contract_end_date'] = '合同到期日格式无效，请使用YYYY-MM-DD格式'
            
        # 合同结束日期应晚于入住日期 - 只有两个日期都有时才验证
        if (data.get('move_in_date') and data.get('contract_end_date') and 
            'move_in_date' not in errors and 'contract_end_date' not in errors):
            if contract_end_date < move_in_date:
                errors['contract_end_date'] = '合同到期日必须晚于入住日期'
            # 防止异常长的合同
            delta = contract_end_date - move_in_date
            if delta.days > 3650:  # 十年
                errors['contract_end_date'] = '合同期限不能超过10年'
        
        # 验证分租日期 - 只有当分租选项开启并且有日期时才验证
        if (data.get('is_sublease') and data.get('sublease_end_date') and 
            data['sublease_end_date'].strip()):
            try:
                sublease_end_date = datetime.strptime(data['sublease_end_date'], '%Y-%m-%d').date()
                if data.get('contract_end_date') and 'contract_end_date' not in errors:
                    if sublease_end_date > contract_end_date:
                        errors['sublease_end_date'] = '分租截止日期不能晚于合同到期日'
                if data.get('move_in_date') and 'move_in_date' not in errors:
                    if sublease_end_date < move_in_date:
                        errors['sublease_end_date'] = '分租截止日期不能早于入住日期'
            except ValueError:
                errors['sublease_end_date'] = '分租截止日期格式无效，请使用YYYY-MM-DD格式'
                
    except Exception as e:
        # 捕获任何其它日期处理异常
        errors['date_error'] = f'日期处理错误: {str(e)}'
    
    # 电子邮件验证
    if data.get('email'):
        # 使用更严格的邮箱验证正则表达式
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, data['email']):
            errors['email'] = '请输入有效的电子邮箱地址'
        elif len(data['email']) > 100:
            errors['email'] = '电子邮箱长度不能超过100个字符'
    
    # 电话号码验证
    if data.get('phone'):
        # 清除电话号码中的非数字字符用于验证
        clean_phone = re.sub(r'\D', '', data['phone'])
        # 检查是否为有效的美国电话号码（10位或11位带国家代码）
        if not (len(clean_phone) == 10 or (len(clean_phone) == 11 and clean_phone[0] == '1')):
            errors['phone'] = '请输入有效的美国电话号码 (例如: 123-456-7890 或 +1 123-456-7890)'
    
    # 地址验证
    if data.get('street_address') and len(data['street_address']) > 100:
        errors['street_address'] = '街道地址不能超过100个字符'
    
    if data.get('city') and len(data['city']) > 50:
        errors['city'] = '城市名称不能超过50个字符'
    
    if data.get('state') and len(data['state']) > 20:
        errors['state'] = '州/省名称不能超过20个字符'
    
    # 邮编验证
    if data.get('zip_code'):
        # 美国邮编：5位数字或5位+4位数字
        zip_pattern = r'^\d{5}(-\d{4})?$'
        if not re.match(zip_pattern, data['zip_code']):
            errors['zip_code'] = '请输入有效的美国邮编 (例如: 12345 或 12345-6789)'
    
    # 金额验证 - 使用防御性编程和异常处理
    def validate_decimal_field(field_name, min_value=None, max_value=None, required=False, field_label=None):
        if not field_label:
            field_label = field_name.replace('_', ' ').capitalize()
            
        if required and not data.get(field_name):
            errors[field_name] = f'{field_label}不能为空'
            return
            
        if not data.get(field_name):
            return
            
        try:
            value = Decimal(str(data[field_name]).strip())
            
            # 最小值验证
            if min_value is not None and value < min_value:
                errors[field_name] = f'{field_label}不能小于{min_value}'
                
            # 最大值验证
            if max_value is not None and value > max_value:
                errors[field_name] = f'{field_label}不能大于{max_value}'
                
        except (ValueError, TypeError, InvalidOperation):
            errors[field_name] = f'{field_label}格式无效，请输入正确的数字'
    
    # 应用验证到各个金额字段（移除了一些不再使用的字段）
    validate_decimal_field('deposit_amount', min_value=0, field_label='押金金额')
    validate_decimal_field('rent_amount', min_value=0, field_label='租金金额')
    
    # 信用分数验证
    if data.get('credit_score'):
        try:
            credit_score = int(data['credit_score'])
            if credit_score < 300 or credit_score > 850:
                errors['credit_score'] = '信用分数应在300-850之间'
        except (ValueError, TypeError):
            errors['credit_score'] = '信用分数格式无效，请输入整数'
    
    # 租金到期日验证
    if data.get('rent_due_day'):
        try:
            rent_due_day = int(data['rent_due_day'])
            if rent_due_day < 1 or rent_due_day > 31:
                errors['rent_due_day'] = '租金到期日应在1-31之间'
        except (ValueError, TypeError):
            errors['rent_due_day'] = '租金到期日格式无效，请输入整数'
    
    return errors


def validate_payment(data):
    """验证付款表单数据"""
    errors = {}
    
    # 必填字段验证
    if not data.get('tenant_id'):
        errors['tenant_id'] = '请选择租客'
    else:
        try:
            # 确保tenant_id是有效的整数
            tenant_id = int(data['tenant_id'])
            # 验证租客ID是否存在
            tenant = Tenant.query.get(tenant_id)
            if not tenant:
                errors['tenant_id'] = '选择的租客不存在'
        except (ValueError, TypeError):
            errors['tenant_id'] = '租客ID格式无效'
    
    # 付款金额验证
    if not data.get('amount'):
        errors['amount'] = '付款金额不能为空'
    else:
        try:
            amount = Decimal(str(data['amount']).strip())
            if amount <= 0:
                errors['amount'] = '付款金额必须大于零'
            elif amount > 1000000:  # 防止极端值
                errors['amount'] = '付款金额超出合理范围'
        except (ValueError, TypeError, InvalidOperation):
            errors['amount'] = '付款金额格式无效，请输入正确的数字'
    
    # 日期验证
    if not data.get('paid_at'):
        errors['paid_at'] = '付款日期不能为空'
    else:
        try:
            paid_at = datetime.strptime(data['paid_at'], '%Y-%m-%d').date()
            
            # 验证日期不能超过未来30天（允许预付）
            future_limit = date.today() + timedelta(days=30)
            if paid_at > future_limit:
                errors['paid_at'] = f'付款日期不能超过未来30天({future_limit.strftime("%Y-%m-%d")})'
                
            # 验证日期不能早于50年前（防止明显错误）
            past_limit = date.today() - timedelta(days=365*50)
            if paid_at < past_limit:
                errors['paid_at'] = '付款日期不合理'
        except ValueError:
            errors['paid_at'] = '付款日期格式无效，请使用YYYY-MM-DD格式 (例如2023-01-31)'
    
    # 付款方式验证
    valid_payment_methods = ['现金', 'Cash', '支票', 'Check', '信用卡', 'Credit Card', '借记卡', 'Debit Card', 
                           '银行转账', 'Bank Transfer', 'Venmo', 'PayPal', 'Zelle', 'Apple Pay', 'Google Pay', 
                           'ACH转账', 'ACH Transfer', '微信支付', 'WeChat Pay', '支付宝', 'Alipay', '其他', 'Other']
    
    if data.get('method') and data['method'] not in valid_payment_methods:
        if len(data['method']) > 50:
            errors['method'] = '付款方式不能超过50个字符'
    
    # 备注验证
    if data.get('note') and len(data['note']) > 500:
        errors['note'] = '备注不能超过500个字符'
    
    return errors 