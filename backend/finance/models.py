from django.db import models
from django.conf import settings
from django.utils import timezone


class PaymentMethod(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='支付方式名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='支付方式代码')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    icon = models.CharField(max_length=50, blank=True, null=True, verbose_name='图标')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    config = models.JSONField(blank=True, null=True, verbose_name='配置信息')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'payment_methods'
        verbose_name = '支付方式'
        verbose_name_plural = '支付方式'
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name


class Transaction(models.Model):
    TRANSACTION_TYPE_CHOICES = [
        ('income', '收入'),
        ('expense', '支出'),
        ('refund', '退款'),
    ]

    TRANSACTION_STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
        ('refunded', '已退款'),
    ]

    transaction_number = models.CharField(max_length=50, unique=True, verbose_name='交易单号')
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES, default='income', verbose_name='交易类型')
    status = models.CharField(max_length=20, choices=TRANSACTION_STATUS_CHOICES, default='pending', verbose_name='状态')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='交易金额')
    currency = models.CharField(max_length=10, default='CNY', verbose_name='货币')
    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.PROTECT, related_name='transactions', verbose_name='支付方式')
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='payer_transactions', verbose_name='付款人')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='receiver_transactions', verbose_name='收款人')
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='transactions', verbose_name='关联会员')
    coach = models.ForeignKey('coaches.Coach', on_delete=models.SET_NULL, blank=True, null=True, related_name='transactions', verbose_name='关联教练')
    course = models.ForeignKey('courses.Course', on_delete=models.SET_NULL, blank=True, null=True, related_name='transactions', verbose_name='关联课程')
    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.SET_NULL, blank=True, null=True, related_name='transactions', verbose_name='关联器材')
    description = models.TextField(blank=True, null=True, verbose_name='交易描述')
    transaction_date = models.DateTimeField(default=timezone.now, verbose_name='交易时间')
    completed_at = models.DateTimeField(blank=True, null=True, verbose_name='完成时间')
    external_transaction_id = models.CharField(max_length=100, blank=True, null=True, verbose_name='外部交易号')
    payment_gateway = models.CharField(max_length=50, blank=True, null=True, verbose_name='支付网关')
    gateway_response = models.JSONField(blank=True, null=True, verbose_name='网关响应')
    receipt_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='收据号')
    invoice_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='发票号')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='created_transactions', verbose_name='创建人')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'transactions'
        verbose_name = '交易记录'
        verbose_name_plural = '交易记录'
        ordering = ['-transaction_date', '-created_at']

    def __str__(self):
        return f'{self.transaction_number} - {self.amount}'


class Invoice(models.Model):
    INVOICE_STATUS_CHOICES = [
        ('draft', '草稿'),
        ('issued', '已开具'),
        ('sent', '已发送'),
        ('paid', '已付款'),
        ('overdue', '已逾期'),
        ('cancelled', '已取消'),
    ]

    invoice_number = models.CharField(max_length=50, unique=True, verbose_name='发票号')
    status = models.CharField(max_length=20, choices=INVOICE_STATUS_CHOICES, default='draft', verbose_name='状态')
    transaction = models.OneToOneField(Transaction, on_delete=models.SET_NULL, blank=True, null=True, related_name='invoice', verbose_name='关联交易')
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='invoices', verbose_name='会员')
    invoice_date = models.DateField(default=timezone.now, verbose_name='开票日期')
    due_date = models.DateField(blank=True, null=True, verbose_name='到期日期')
    paid_date = models.DateField(blank=True, null=True, verbose_name='付款日期')
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='小计')
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='税率(%)')
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='税额')
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='折扣金额')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总金额')
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='已付金额')
    balance_due = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='待付金额')
    billing_name = models.CharField(max_length=100, blank=True, null=True, verbose_name='账单名称')
    billing_address = models.TextField(blank=True, null=True, verbose_name='账单地址')
    billing_phone = models.CharField(max_length=20, blank=True, null=True, verbose_name='账单电话')
    billing_email = models.EmailField(blank=True, null=True, verbose_name='账单邮箱')
    tax_id = models.CharField(max_length=50, blank=True, null=True, verbose_name='税号')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    terms_and_conditions = models.TextField(blank=True, null=True, verbose_name='条款说明')
    pdf_file = models.FileField(upload_to='invoices/', blank=True, null=True, verbose_name='PDF文件')
    sent_at = models.DateTimeField(blank=True, null=True, verbose_name='发送时间')
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='sent_invoices', verbose_name='发送人')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='created_invoices', verbose_name='创建人')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'invoices'
        verbose_name = '发票'
        verbose_name_plural = '发票'
        ordering = ['-invoice_date', '-created_at']

    def __str__(self):
        return f'{self.invoice_number} - {self.total_amount}'


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items', verbose_name='发票')
    description = models.CharField(max_length=255, verbose_name='项目描述')
    quantity = models.IntegerField(default=1, verbose_name='数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额')
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='税率(%)')
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='税额')
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='折扣金额')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='总金额')
    item_type = models.CharField(max_length=50, blank=True, null=True, verbose_name='项目类型')
    related_id = models.IntegerField(blank=True, null=True, verbose_name='关联ID')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'invoice_items'
        verbose_name = '发票项目'
        verbose_name_plural = '发票项目'
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return f'{self.invoice.invoice_number} - {self.description}'


class POSSession(models.Model):
    SESSION_STATUS_CHOICES = [
        ('open', '营业中'),
        ('closed', '已结账'),
        ('reconciled', '已对账'),
    ]

    session_number = models.CharField(max_length=50, unique=True, verbose_name='会话编号')
    status = models.CharField(max_length=20, choices=SESSION_STATUS_CHOICES, default='open', verbose_name='状态')
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='opened_pos_sessions', verbose_name='开台人')
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='closed_pos_sessions', verbose_name='结账人')
    opened_at = models.DateTimeField(auto_now_add=True, verbose_name='开台时间')
    closed_at = models.DateTimeField(blank=True, null=True, verbose_name='结账时间')
    opening_cash = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='期初现金')
    expected_cash = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='预期现金')
    actual_cash = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='实际现金')
    cash_difference = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='现金差额')
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总销售额')
    total_refunds = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总退款额')
    total_transactions = models.IntegerField(default=0, verbose_name='交易笔数')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'pos_sessions'
        verbose_name = 'POS会话'
        verbose_name_plural = 'POS会话'
        ordering = ['-opened_at']

    def __str__(self):
        return f'{self.session_number} - {self.get_status_display()}'


class DailyReport(models.Model):
    report_date = models.DateField(unique=True, verbose_name='报表日期')
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总销售额')
    total_income = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总收入')
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总支出')
    net_profit = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='净利润')
    total_transactions = models.IntegerField(default=0, verbose_name='交易笔数')
    new_members = models.IntegerField(default=0, verbose_name='新增会员')
    renewing_members = models.IntegerField(default=0, verbose_name='续费会员')
    total_courses = models.IntegerField(default=0, verbose_name='上课节数')
    total_visits = models.IntegerField(default=0, verbose_name='总到访人次')
    cash_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='现金销售额')
    card_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='刷卡销售额')
    wechat_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='微信销售额')
    alipay_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='支付宝销售额')
    other_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='其他销售额')
    total_refunds = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总退款额')
    refund_count = models.IntegerField(default=0, verbose_name='退款笔数')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    is_reconciled = models.BooleanField(default=False, verbose_name='是否已对账')
    reconciled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='reconciled_reports', verbose_name='对账人')
    reconciled_at = models.DateTimeField(blank=True, null=True, verbose_name='对账时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'daily_reports'
        verbose_name = '日报表'
        verbose_name_plural = '日报表'
        ordering = ['-report_date']

    def __str__(self):
        return f'{self.report_date} 日报表'


class Expense(models.Model):
    EXPENSE_CATEGORY_CHOICES = [
        ('salary', '工资'),
        ('rent', '房租'),
        ('utilities', '水电费'),
        ('equipment', '器材采购'),
        ('maintenance', '维护维修'),
        ('marketing', '营销推广'),
        ('supplies', '办公用品'),
        ('insurance', '保险'),
        ('tax', '税费'),
        ('other', '其他'),
    ]

    STATUS_CHOICES = [
        ('pending', '待审批'),
        ('approved', '已批准'),
        ('paid', '已支付'),
        ('rejected', '已拒绝'),
    ]

    expense_number = models.CharField(max_length=50, unique=True, verbose_name='支出单号')
    category = models.CharField(max_length=50, choices=EXPENSE_CATEGORY_CHOICES, default='other', verbose_name='支出类别')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='支出金额')
    currency = models.CharField(max_length=10, default='CNY', verbose_name='货币')
    description = models.TextField(verbose_name='支出描述')
    expense_date = models.DateField(default=timezone.now, verbose_name='支出日期')
    paid_date = models.DateField(blank=True, null=True, verbose_name='付款日期')
    vendor = models.CharField(max_length=100, blank=True, null=True, verbose_name='供应商')
    vendor_contact = models.CharField(max_length=100, blank=True, null=True, verbose_name='供应商联系方式')
    invoice_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='发票号')
    receipt_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='收据号')
    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.SET_NULL, blank=True, null=True, related_name='expenses', verbose_name='支付方式')
    transaction = models.OneToOneField(Transaction, on_delete=models.SET_NULL, blank=True, null=True, related_name='expense', verbose_name='关联交易')
    attachment = models.FileField(upload_to='expenses/', blank=True, null=True, verbose_name='附件')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='requested_expenses', verbose_name='申请人')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='approved_expenses', verbose_name='审批人')
    approved_at = models.DateTimeField(blank=True, null=True, verbose_name='审批时间')
    rejection_reason = models.TextField(blank=True, null=True, verbose_name='拒绝原因')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'expenses'
        verbose_name = '支出记录'
        verbose_name_plural = '支出记录'
        ordering = ['-expense_date', '-created_at']

    def __str__(self):
        return f'{self.expense_number} - {self.get_category_display()}'
