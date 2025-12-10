// moved from demo/static/custom.js
// 在所有页面加载完成后执行
document.addEventListener('DOMContentLoaded', function() {
  // 为所有带data-confirm属性的元素（如删除按钮）添加确认对话框
  document.querySelectorAll('[data-confirm]').forEach(function(element) {
    element.addEventListener('click', function(event) {
      if (!window.confirm(this.getAttribute('data-confirm'))) {
        event.preventDefault();
      }
    });
  });

  // 为侧边栏切换按钮添加事件处理程序（移动设备上）
  const sidebarToggle = document.querySelector('.sidebar-toggle');
  if (sidebarToggle) {
    sidebarToggle.addEventListener('click', function() {
      document.querySelector('#sidebarMenu').classList.toggle('show');
    });
  }

  // 自动关闭警告消息
  const alerts = document.querySelectorAll('.alert');
  alerts.forEach(function(alert) {
    setTimeout(function() {
      const closeButton = alert.querySelector('.btn-close');
      if (closeButton) {
        closeButton.click();
      }
    }, 5000); // 5秒后自动关闭
  });

  // 初始化日期选择器（如果存在）
  // 注意：根据用户需求，日期字段默认应为空，不自动填充当前日期
  const dateInputs = document.querySelectorAll('input[type="date"]');
  dateInputs.forEach(function(input) {
    // 只为特定的日期字段设置默认值（如收入录入页面）
    if (input.id === 'income_date' && input.value === '') {
      const today = new Date().toISOString().split('T')[0];
      input.value = today;
    }
    // 其他日期字段保持为空，让用户手动选择
  });

  // 为表单添加验证
  const forms = document.querySelectorAll('.needs-validation');
  forms.forEach(function(form) {
    form.addEventListener('submit', function(event) {
      if (!form.checkValidity()) {
        event.preventDefault();
        event.stopPropagation();
      }
      
      form.classList.add('was-validated');
    }, false);
  });

  // 添加表格排序功能
  const tables = document.querySelectorAll('.table-sortable');
  tables.forEach(initTableSort);
});

// 表格排序功能
function initTableSort(table) {
  const headers = table.querySelectorAll('th[data-sort]');
  
  headers.forEach(function(header) {
    header.addEventListener('click', function() {
      const column = this.cellIndex;
      const direction = this.classList.contains('sort-asc') ? 'desc' : 'asc';
      
      // 重置所有标题的排序状态
      headers.forEach(h => {
        h.classList.remove('sort-asc', 'sort-desc');
      });
      
      // 设置当前列的排序状态
      this.classList.add(`sort-${direction}`);
      
      // 获取所有行（跳过标题行）
      const rows = Array.from(table.querySelectorAll('tbody tr'));
      
      // 排序行
      rows.sort(function(a, b) {
        const aValue = a.cells[column].textContent.trim();
        const bValue = b.cells[column].textContent.trim();
        
        // 检查是否为数字
        const aNum = parseFloat(aValue);
        const bNum = parseFloat(bValue);
        
        if (!isNaN(aNum) && !isNaN(bNum)) {
          return direction === 'asc' ? aNum - bNum : bNum - aNum;
        }
        
        // 字符串比较
        return direction === 'asc' 
          ? aValue.localeCompare(bValue, 'zh-CN') 
          : bValue.localeCompare(aValue, 'zh-CN');
      });
      
      // 重新插入排序后的行
      const tbody = table.querySelector('tbody');
      rows.forEach(row => tbody.appendChild(row));
    });
  });
}

// 租客表单：自动更新租金金额
function updateRentAmount() {
  const roomSelect = document.getElementById('room_number');
  const rentInput = document.getElementById('rent_amount');
  
  if (roomSelect && rentInput) {
    const selectedOption = roomSelect.options[roomSelect.selectedIndex];
    if (selectedOption && selectedOption.dataset.rent) {
      const rent = parseFloat(selectedOption.dataset.rent);
      if (!isNaN(rent)) {
        rentInput.value = rent.toFixed(2);
      }
    }
  }
}

// 分租截止日期控制
function toggleSubleaseDate() {
  const subLeaseCheckbox = document.getElementById('is_sublease');
  const subLeaseEndDateInput = document.getElementById('sublease_end_date');
  
  if (subLeaseCheckbox && subLeaseEndDateInput) {
    if (subLeaseCheckbox.checked) {
      subLeaseEndDateInput.disabled = false;
    } else {
      subLeaseEndDateInput.disabled = true;
      subLeaseEndDateInput.value = '';
    }
  }
}
