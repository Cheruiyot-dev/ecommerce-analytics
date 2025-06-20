from rest_framework import serializers
from .models import SalesMetrics, ProductMetrics, ReportGeneration

class SalesMetricsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesMetrics
        fields = '__all__'

class ProductMetricsSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    category_name = serializers.CharField(source='product.category.name', read_only=True)
    
    class Meta:
        model = ProductMetrics
        fields = '__all__'

class ReportGenerationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReportGeneration
        fields = '__all__'
        read_only_fields = ['created_by', 'status', 'file_path', 'completed_at']