from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Sum, Avg, Count
from .models import SalesMetrics, ProductMetrics, ReportGeneration
from .serializers import SalesMetricsSerializer, ProductMetricsSerializer, ReportGenerationSerializer
from .tasks import generate_report_task

class SalesMetricsViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SalesMetrics.objects.all()
    serializer_class = SalesMetricsSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['date']
    
    @action(detail=False, methods=['get'])
    def dashboard_summary(self, request):
        # Get date range from query params
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        queryset = self.get_queryset()
        if start_date and end_date:
            queryset = queryset.filter(date__range=[start_date, end_date])
        
        summary = queryset.aggregate(
            total_sales=Sum('total_sales'),
            total_orders=Sum('total_orders'),
            avg_order_value=Avg('avg_order_value'),
            total_customers=Sum('total_customers')
        )
        
        return Response(summary)

class ProductMetricsViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ProductMetrics.objects.select_related('product', 'product__category')
    serializer_class = ProductMetricsSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['date', 'product', 'product__category']
    
    @action(detail=False, methods=['get'])
    def top_products(self, request):
        # Get top performing products
        limit = int(request.query_params.get('limit', 10))
        
        top_products = self.get_queryset().values(
            'product__name', 'product__category__name'
        ).annotate(
            total_revenue=Sum('revenue'),
            total_units=Sum('units_sold')
        ).order_by('-total_revenue')[:limit]
        
        return Response(top_products)

class ReportViewSet(viewsets.ModelViewSet):
    queryset = ReportGeneration.objects.all()
    serializer_class = ReportGenerationSerializer
    
    def perform_create(self, serializer):
        report = serializer.save(created_by=self.request.user)
        # Trigger async report generation
        generate_report_task.delay(report.id)