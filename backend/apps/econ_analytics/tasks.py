from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone
from .models import ReportGeneration, SalesMetrics, ProductMetrics
from .utils import generate_report_file
from .upload_to_file_storage import upload_to_file_storage
import pandas as pd
from datetime import datetime, timedelta
from django.db import models

@shared_task
def generate_daily_metrics():
    """Generate daily sales and product metrics"""
    yesterday = timezone.now().date() - timedelta(days=1)
    
    # Calculate daily sales metrics
    from apps.orders.models import Order, OrderItem, Product
    
    daily_orders = Order.objects.filter(
        created_at__date=yesterday,
        status='delivered'
    )
    
    total_sales = sum(order.total_amount for order in daily_orders)
    total_orders = daily_orders.count()
    total_customers = daily_orders.values('user').distinct().count()
    avg_order_value = total_sales / total_orders if total_orders > 0 else 0
    
    # Create or update sales metrics
    SalesMetrics.objects.update_or_create(
        date=yesterday,
        defaults={
            'total_sales': total_sales,
            'total_orders': total_orders,
            'total_customers': total_customers,
            'avg_order_value': avg_order_value,
        }
    )
    
    # Generate product metrics
    product_data = OrderItem.objects.filter(
        order__created_at__date=yesterday,
        order__status='delivered'
    ).values('product').annotate(
        units_sold=models.Sum('quantity'),
        revenue=models.Sum('total')
    )
    
    for item in product_data:
        product = Product.objects.get(id=item['product'])
        profit = item['revenue'] - (product.cost * item['units_sold'])
        
        ProductMetrics.objects.update_or_create(
            date=yesterday,
            product=product,
            defaults={
                'units_sold': item['units_sold'],
                'revenue': item['revenue'],
                'profit': profit,
            }
        )
    
    return f"Generated metrics for {yesterday}"

@shared_task
def generate_report_task(report_id):
    """Generate and upload report file"""
    try:
        report = ReportGeneration.objects.get(id=report_id)
        report.status = 'processing'
        report.save()
        
        # Generate report data based on type
        if report.report_type == 'daily_sales':
            data = SalesMetrics.objects.filter(
                date__range=[report.start_date, report.end_date]
            ).values()
        elif report.report_type == 'product_performance':
            data = ProductMetrics.objects.filter(
                date__range=[report.start_date, report.end_date]
            ).select_related('product').values(
                'date', 'product__name', 'units_sold', 'revenue', 'profit'
            )
        
        # Create DataFrame and generate file
        df = pd.DataFrame(data)
        
        # Save to temporary location
        temp_file = f"/tmp/{report.report_type}_{report.id}.xlsx"
        df.to_excel(temp_file, index=False)

        # Save to file storage path instead of MinIO
        file_path = f"reports/{report.report_type}_{report.id}.xlsx"
        file_url = upload_to_file_storage(temp_file, file_path)
        
        # Update report status
        report.status = 'completed'
        report.file_path = file_url
        report.completed_at = timezone.now()
        report.save()
        
        # Send email notification
        send_report_email.delay(report.created_by.email, report.report_type, file_url)
        
        return f"Report {report_id} generated successfully"
        
    except Exception as e:
        report.status = 'failed'
        report.save()
        raise e

@shared_task
def send_report_email(email, report_type, file_url):
    """Send email notification when report is ready"""
    subject = f"Your {report_type} report is ready"
    message = f"Your report has been generated and is available at: {file_url}"
    
    send_mail(
        subject,
        message,
        'noreply@analytics.com',
        [email],
        fail_silently=False,
    )