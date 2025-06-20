from django.db import models
from django.contrib.auth.models import User
from apps.orders.models import Product


class SalesMetrics(models.Model):
    date = models.DateField()
    total_sales = models.DecimalField(max_digits=12, decimal_places=2)
    total_orders = models.IntegerField()
    total_customers = models.IntegerField()
    avg_order_value = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['date']

    def __str__(self):
        return f"Sales Metrics for {self.date}"

class ProductMetrics(models.Model):
    date = models.DateField()
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    units_sold = models.IntegerField()
    revenue = models.DecimalField(max_digits=10, decimal_places=2)
    profit = models.DecimalField(max_digits=10, decimal_places=2)
    
    class Meta:
        unique_together = ['date', 'product']

    def __str__(self):
        return f"Metrics for {self.product.name} on {self.date}"

class ReportGeneration(models.Model):
    REPORT_TYPES = [
        ('daily_sales', 'Daily Sales'),
        ('weekly_sales', 'Weekly Sales'),
        ('monthly_sales', 'Monthly Sales'),
        ('product_performance', 'Product Performance'),
        ('customer_analytics', 'Customer Analytics'),
    ]
    
    report_type = models.CharField(max_length=50, choices=REPORT_TYPES)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, default='pending')
    file_path = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.report_type} Report ({self.start_date} - {self.end_date})"