#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据迁移服务
处理Excel文件数据迁移到系统数据库
"""

import logging
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from sqlalchemy.exc import IntegrityError

from app import db
from app.models.tenant import Tenant
from app.models.income_records import IncomeRecord
from app.models.expense_records import ExpenseRecord
from app.models.migration import DataMigration
from app.models.rooms import Room
from app.utils.excel_parser import ExcelParser

logger = logging.getLogger(__name__)

class MigrationService:
    """数据迁移服务类"""
    
    def __init__(self):
        self.parser = ExcelParser()
        self.errors = []
        self.warnings = []
    
    def migrate_customers_file(self, file_path: str, filename: str) -> Dict:
        """
        迁移Customers.xls文件
        返回迁移结果统计
        """
        # 创建迁移记录
        migration_record = DataMigration(
            filename=filename,
            file_type='customers',
            status='pending'
        )
        db.session.add(migration_record)
        db.session.commit()
        
        try:
            # 解析Excel文件
            customers_data = self.parser.parse_customers_file(file_path)
            migration_record.total_records = len(customers_data)
            
            success_count = 0
            failed_count = 0
            error_log = []
            
            # 获取默认房间（如果不存在则创建）
            default_room = self._get_or_create_default_room()
            
            for i, customer_data in enumerate(customers_data):
                try:
                    # 检查重复数据
                    if self._is_duplicate_customer(customer_data):
                        error_log.append(f"第{i+1}行: 重复的租客数据 (姓名: {customer_data['first_name']} {customer_data['last_name']})")
                        failed_count += 1
                        continue
                    
                    # 创建租客记录
                    tenant = self._create_tenant_record(customer_data, default_room.id)
                    db.session.add(tenant)
                    db.session.commit()
                    
                    success_count += 1
                    
                except Exception as e:
                    error_msg = f"第{i+1}行: {str(e)}"
                    error_log.append(error_msg)
                    logger.error(error_msg)
                    failed_count += 1
                    db.session.rollback()
                    continue
            
            # 更新迁移记录
            migration_record.success_records = success_count
            migration_record.failed_records = failed_count
            migration_record.error_log = '\n'.join(error_log)
            migration_record.status = 'success' if failed_count == 0 else 'partial' if success_count > 0 else 'failed'
            migration_record.updated_at = datetime.utcnow()
            db.session.commit()
            
            return {
                'success': True,
                'total_records': len(customers_data),
                'success_records': success_count,
                'failed_records': failed_count,
                'error_log': error_log,
                'migration_id': migration_record.id
            }
            
        except Exception as e:
            # 更新迁移记录为失败状态
            migration_record.status = 'failed'
            migration_record.error_log = str(e)
            migration_record.updated_at = datetime.utcnow()
            db.session.commit()
            
            logger.error(f"迁移Customers文件时出错: {e}")
            return {
                'success': False,
                'error': str(e),
                'migration_id': migration_record.id
            }
    
    def migrate_sales_file(self, file_path: str, filename: str) -> Dict:
        """
        迁移sales.xls文件
        返回迁移结果统计
        """
        # 创建迁移记录
        migration_record = DataMigration(
            filename=filename,
            file_type='sales',
            status='pending'
        )
        db.session.add(migration_record)
        db.session.commit()
        
        try:
            # 解析Excel文件
            transactions_data = self.parser.parse_sales_file(file_path)
            migration_record.total_records = len(transactions_data)
            
            success_count = 0
            failed_count = 0
            error_log = []
            
            for i, transaction_data in enumerate(transactions_data):
                try:
                    # 检查重复数据
                    if self._is_duplicate_transaction(transaction_data):
                        error_log.append(f"第{i+1}行: 重复的交易数据 (日期: {transaction_data['date']}, 金额: {transaction_data['amount']})")
                        failed_count += 1
                        continue
                    
                    # 创建交易记录
                    if transaction_data['is_income']:
                        record = self._create_income_record(transaction_data)
                    else:
                        record = self._create_expense_record(transaction_data)
                    
                    db.session.add(record)
                    db.session.commit()
                    
                    success_count += 1
                    
                except Exception as e:
                    error_msg = f"第{i+1}行: {str(e)}"
                    error_log.append(error_msg)
                    logger.error(error_msg)
                    failed_count += 1
                    db.session.rollback()
                    continue
            
            # 更新迁移记录
            migration_record.success_records = success_count
            migration_record.failed_records = failed_count
            migration_record.error_log = '\n'.join(error_log)
            migration_record.status = 'success' if failed_count == 0 else 'partial' if success_count > 0 else 'failed'
            migration_record.updated_at = datetime.utcnow()
            db.session.commit()
            
            return {
                'success': True,
                'total_records': len(transactions_data),
                'success_records': success_count,
                'failed_records': failed_count,
                'error_log': error_log,
                'migration_id': migration_record.id
            }
            
        except Exception as e:
            # 更新迁移记录为失败状态
            migration_record.status = 'failed'
            migration_record.error_log = str(e)
            migration_record.updated_at = datetime.utcnow()
            db.session.commit()
            
            logger.error(f"迁移Sales文件时出错: {e}")
            return {
                'success': False,
                'error': str(e),
                'migration_id': migration_record.id
            }
    
    def _get_or_create_default_room(self) -> Room:
        """获取或创建默认房间"""
        default_room = Room.query.filter_by(room_number='DEFAULT').first()
        if not default_room:
            default_room = Room(
                room_number='DEFAULT',
                room_type='默认房间',
                area='未知',
                floor='1',
                standard_rent=0,
                rental_status='待出租',
                description='数据迁移时创建的默认房间'
            )
            db.session.add(default_room)
            db.session.commit()
        
        return default_room
    
    def _is_duplicate_customer(self, customer_data: Dict) -> bool:
        """检查是否为重复的租客数据"""
        # 基于姓名和电话检查重复
        existing_tenant = Tenant.query.filter(
            Tenant.first_name == customer_data['first_name'],
            Tenant.last_name == customer_data['last_name']
        ).first()
        
        if existing_tenant and customer_data['phone']:
            # 如果电话也相同，则认为是重复
            if existing_tenant.phone == customer_data['phone']:
                return True
        
        return False
    
    def _is_duplicate_transaction(self, transaction_data: Dict) -> bool:
        """检查是否为重复的交易数据"""
        # 基于日期、客户名称和金额检查重复
        if transaction_data['is_income']:
            existing = IncomeRecord.query.filter(
                IncomeRecord.income_date == transaction_data['date'],
                IncomeRecord.customer_name == transaction_data['customer_name'],
                IncomeRecord.amount == transaction_data['amount']
            ).first()
        else:
            existing = ExpenseRecord.query.filter(
                ExpenseRecord.expense_date == transaction_data['date'],
                ExpenseRecord.customer_name == transaction_data['customer_name'],
                ExpenseRecord.amount == transaction_data['amount']
            ).first()
        
        return existing is not None
    
    def _create_tenant_record(self, customer_data: Dict, room_id: int) -> Tenant:
        """创建租客记录"""
        tenant = Tenant(
            room_id=room_id,
            first_name=customer_data['first_name'],
            last_name=customer_data['last_name'],
            phone=customer_data['phone'],
            email=customer_data['email'],
            address=customer_data['address'],
            city=customer_data['city'],
            state=customer_data['state'],
            country=customer_data['country'],
            zip_code=customer_data['zip_code'],
            company_name=customer_data['company_name'],
            deposit_amount=customer_data['deposit_amount'],
            is_active=customer_data['is_active'],
            move_in_date=customer_data['move_in_date'],
            contract_end_date=customer_data['contract_end_date'],
            monthly_rent=customer_data['monthly_rent'],
            rent_due_day=customer_data['rent_due_day']
        )
        
        return tenant
    
    def _create_income_record(self, transaction_data: Dict) -> IncomeRecord:
        """创建收入记录"""
        # 尝试关联租客
        tenant = self._find_tenant_by_name(transaction_data['customer_name'])
        
        record = IncomeRecord(
            income_type='other',  # 默认为其他收入
            tenant_id=tenant.id if tenant else None,
            room_id=tenant.room_id if tenant else None,
            amount=transaction_data['amount'],
            income_date=transaction_data['date'],
            payment_method=transaction_data['payment_method'],
            description=transaction_data['description'],
            invoice_number=transaction_data['invoice_number'],
            customer_name=transaction_data['customer_name'],
            transaction_type=transaction_data['transaction_type'],
            status=transaction_data['status'],
            notes=transaction_data['notes']
        )
        
        return record
    
    def _create_expense_record(self, transaction_data: Dict) -> ExpenseRecord:
        """创建支出记录"""
        record = ExpenseRecord(
            expense_type='operation',  # 默认为日常运营
            amount=transaction_data['amount'],
            expense_date=transaction_data['date'],
            payment_method=transaction_data['payment_method'],
            vendor_name=transaction_data['customer_name'],
            invoice_number=transaction_data['invoice_number'],
            description=transaction_data['description'],
            customer_name=transaction_data['customer_name'],
            transaction_type=transaction_data['transaction_type'],
            status=transaction_data['status'],
            notes=transaction_data['notes']
        )
        
        return record
    
    def _find_tenant_by_name(self, customer_name: str) -> Optional[Tenant]:
        """根据客户名称查找租客"""
        if not customer_name:
            return None
        
        # 尝试精确匹配
        tenant = Tenant.query.filter(
            Tenant.first_name + ' ' + Tenant.last_name == customer_name
        ).first()
        
        if not tenant:
            # 尝试部分匹配
            name_parts = customer_name.split()
            if len(name_parts) >= 2:
                tenant = Tenant.query.filter(
                    Tenant.first_name == name_parts[0],
                    Tenant.last_name == name_parts[1]
                ).first()
        
        return tenant
    
    def get_migration_history(self) -> List[Dict]:
        """获取迁移历史记录"""
        migrations = DataMigration.query.order_by(DataMigration.created_at.desc()).all()
        return [migration.to_dict() for migration in migrations]
    
    def get_migration_details(self, migration_id: int) -> Optional[Dict]:
        """获取迁移详情"""
        migration = DataMigration.query.get(migration_id)
        if migration:
            return migration.to_dict()
        return None