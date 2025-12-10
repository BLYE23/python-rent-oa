#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Excel文件解析工具
用于解析Customers.xls和sales.xls文件
"""

import pandas as pd
import re
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)

class ExcelParser:
    """Excel文件解析器"""
    
    def __init__(self):
        self.supported_formats = ['.xls', '.xlsx']
    
    def parse_customers_file(self, file_path: str) -> List[Dict]:
        """
        解析Customers.xls文件
        返回租客数据列表
        """
        try:
            # 读取Excel文件，根据文件扩展名选择引擎
            if file_path.lower().endswith('.xls'):
                df = pd.read_excel(file_path, engine='xlrd')
            else:
                df = pd.read_excel(file_path, engine='openpyxl')
            
            customers = []
            for index, row in df.iterrows():
                try:
                    customer_data = self._parse_customer_row(row)
                    if customer_data:
                        customers.append(customer_data)
                except Exception as e:
                    logger.error(f"解析第{index+1}行数据时出错: {e}")
                    continue
            
            logger.info(f"成功解析{len(customers)}条租客数据")
            return customers
            
        except Exception as e:
            logger.error(f"解析Customers文件时出错: {e}")
            raise
    
    def parse_sales_file(self, file_path: str) -> List[Dict]:
        """
        解析sales.xls文件
        返回交易数据列表
        """
        try:
            # 读取Excel文件，根据文件扩展名选择引擎
            if file_path.lower().endswith('.xls'):
                df = pd.read_excel(file_path, engine='xlrd')
            else:
                df = pd.read_excel(file_path, engine='openpyxl')
            
            # 检查并重命名列以匹配期望的格式
            column_mapping = {
                'Date': 'Date',
                'Customer': 'Customer', 
                'Memo': 'Description',  # Memo列映射为Description
                'Amount': 'Amount',
                'Type': 'Type',
                'Status': 'Status',
                'No.': 'Notes'  # No.列映射为Notes
            }
            
            # 重命名列
            df = df.rename(columns=column_mapping)
            
            # 确保所有必需的列都存在
            required_columns = ['Date', 'Customer', 'Description', 'Amount', 'Type', 'Status', 'Notes']
            for col in required_columns:
                if col not in df.columns:
                    df[col] = None
            
            transactions = []
            for index, row in df.iterrows():
                try:
                    transaction_data = self._parse_transaction_row(row)
                    if transaction_data:
                        transactions.append(transaction_data)
                except Exception as e:
                    logger.error(f"解析第{index+1}行数据时出错: {e}")
                    continue
            
            logger.info(f"成功解析{len(transactions)}条交易数据")
            return transactions
            
        except Exception as e:
            logger.error(f"解析Sales文件时出错: {e}")
            raise
    
    def _parse_customer_row(self, row: pd.Series) -> Optional[Dict]:
        """解析单行租客数据"""
        try:
            # 解析姓名
            name = str(row.get('Name', '')).strip()
            if not name or name == 'nan':
                return None
            
            first_name, last_name = self._split_name(name)
            
            # 解析其他字段
            customer_data = {
                'first_name': first_name,
                'last_name': last_name,
                'company_name': self._clean_string(row.get('Company name')),
                'phone': self._clean_string(row.get('Phone')),
                'email': self._clean_string(row.get('Email')),
                'address': self._clean_string(row.get('Street Address')),
                'city': self._clean_string(row.get('City')),
                'state': self._clean_string(row.get('State')),
                'country': self._clean_string(row.get('Country')),
                'zip_code': self._clean_string(row.get('Zip')),
                'deposit_amount': self._parse_decimal(row.get('Open balance')),
                'is_active': True,  # 默认为活跃状态
                'room_id': 1,  # 默认房间ID，需要后续处理
                'move_in_date': None,  # 需要后续设置
                'contract_end_date': None,  # 需要后续设置
                'monthly_rent': None,  # 需要后续设置
                'rent_due_day': 1  # 默认每月1号
            }
            
            return customer_data
            
        except Exception as e:
            logger.error(f"解析租客数据时出错: {e}")
            return None
    
    def _parse_transaction_row(self, row: pd.Series) -> Optional[Dict]:
        """解析单行交易数据"""
        try:
            # 解析日期
            date_str = str(row.get('Date', '')).strip()
            if not date_str or date_str == 'nan':
                return None
            
            transaction_date = self._parse_date(date_str)
            if not transaction_date:
                return None
            
            # 解析金额
            amount = self._parse_decimal(row.get('Amount'))
            if amount is None:
                return None
            
            # 解析其他字段
            transaction_data = {
                'date': transaction_date,
                'customer_name': self._clean_string(row.get('Customer')),
                'description': self._clean_string(row.get('Description')),
                'amount': abs(amount),  # 取绝对值
                'is_income': amount > 0,  # 正数为收入，负数为支出
                'transaction_type': self._clean_string(row.get('Type')),
                'status': self._clean_string(row.get('Status')),
                'notes': self._clean_string(row.get('Notes')),
                'payment_method': '未知',  # 默认支付方式
                'invoice_number': None  # 需要后续处理
            }
            
            return transaction_data
            
        except Exception as e:
            logger.error(f"解析交易数据时出错: {e}")
            return None
    
    def _split_name(self, name: str) -> Tuple[str, str]:
        """拆分姓名为first_name和last_name"""
        if not name:
            return '', ''
        
        # 移除多余空格
        name = re.sub(r'\s+', ' ', name.strip())
        
        # 按空格分割
        parts = name.split(' ')
        
        if len(parts) == 1:
            return parts[0], ''
        elif len(parts) == 2:
            return parts[0], parts[1]
        else:
            # 多个部分，第一个作为名，其余作为姓
            return parts[0], ' '.join(parts[1:])
    
    def _clean_string(self, value) -> Optional[str]:
        """清理字符串值"""
        if pd.isna(value) or value is None:
            return None
        
        cleaned = str(value).strip()
        if cleaned == 'nan' or cleaned == '':
            return None
        
        return cleaned
    
    def _parse_decimal(self, value) -> Optional[float]:
        """解析小数值"""
        if pd.isna(value) or value is None:
            return None
        
        try:
            return float(value)
        except (ValueError, TypeError):
            return None
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """解析日期字符串"""
        if not date_str:
            return None
        
        # 尝试多种日期格式
        date_formats = [
            '%m/%d/%Y',
            '%Y-%m-%d',
            '%d/%m/%Y',
            '%m-%d-%Y',
            '%Y/%m/%d'
        ]
        
        for fmt in date_formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue
        
        # 如果所有格式都失败，尝试pandas的日期解析
        try:
            return pd.to_datetime(date_str).date()
        except:
            logger.warning(f"无法解析日期: {date_str}")
            return None
    
    def validate_file(self, file_path: str, file_type: str) -> Tuple[bool, str]:
        """验证文件格式和内容"""
        try:
            if not file_path.lower().endswith(tuple(self.supported_formats)):
                return False, f"不支持的文件格式，请使用 {', '.join(self.supported_formats)} 格式"
            
            # 根据文件扩展名选择引擎
            engine = 'xlrd' if file_path.lower().endswith('.xls') else 'openpyxl'
            
            if file_type == 'customers':
                df = pd.read_excel(file_path, engine=engine)
                if 'Name' not in df.columns:
                    return False, "Customers文件必须包含'Name'列"
                
            elif file_type == 'sales':
                df = pd.read_excel(file_path, engine=engine)
                if df.empty:
                    return False, "Sales文件为空或格式不正确"
                
                # 检查必需的列是否存在
                required_columns = ['Date', 'Amount']
                missing_columns = [col for col in required_columns if col not in df.columns]
                if missing_columns:
                    return False, f"Sales文件缺少必需的列: {', '.join(missing_columns)}"
            
            return True, "文件格式正确"
            
        except Exception as e:
            return False, f"文件验证失败: {str(e)}"