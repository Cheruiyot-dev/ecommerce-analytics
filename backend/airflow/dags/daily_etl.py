from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.postgres.operators.postgres import PostgresOperator
from airflow.sensors.http_sensor import HttpSensor
from airflow.models import Variable

default_args = {
    'owner': 'data-team',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'daily_analytics_etl',
    default_args=default_args,
    description='Daily ETL pipeline for analytics data',
    schedule_interval='0 2 * * *',  # Run at 2 AM daily
    catchup=False,
    tags=['analytics', 'etl'],
)

def extract_sales_data(**context):
    """Extract sales data from operational database"""
    import psycopg2
    import pandas as pd
    
    # Connect to source database
    conn = psycopg2.connect(
        host=Variable.get("DB_HOST"),
        database=Variable.get("DB_NAME"),
        user=Variable.get("DB_USER"),
        password=Variable.get("DB_PASSWORD")
    )
    
    # Extract yesterday's sales data
    yesterday = context['ds']
    
    query = """
    SELECT 
        o.id as order_id,
        o.user_id,
        o.total_amount,
        o.created_at,
        oi.product_id,
        oi.quantity,
        oi.price,
        p.name as product_name,
        p.category_id,
        c.name as category_name
    FROM orders_order o
    JOIN orders_orderitem oi ON o.id = oi.order_id
    JOIN orders_product p ON oi.product_id = p.id
    JOIN orders_category c ON p.category_id = c.id
    WHERE DATE(o.created_at) = %s
    AND o.status = 'delivered'
    """
    
    df = pd.read_sql(query, conn, params=[yesterday])
    
    # Save to staging area
    df.to_csv(f'/tmp/sales_data_{yesterday}.csv', index=False)
    
    conn.close()
    return f"Extracted {len(df)} records for {yesterday}"

def transform_sales_data(**context):
    """Transform and aggregate sales data"""
    import pandas as pd
    
    yesterday = context['ds']
    df = pd.read_csv(f'/tmp/sales_data_{yesterday}.csv')
    
    # Calculate daily aggregates
    daily_metrics = {
        'date': yesterday,
        'total_sales': df['total_amount'].sum(),
        'total_orders': df['order_id'].nunique(),
        'total_customers': df['user_id'].nunique(),
        'avg_order_value': df.groupby('order_id')['total_amount'].first().mean(),
    }
    
    # Calculate product metrics
    product_metrics = df.groupby(['product_id', 'product_name']).agg({
        'quantity': 'sum',
        'price': 'sum',
    }).reset_index()
    
    # Save transformed data
    pd.DataFrame([daily_metrics]).to_csv(f'/tmp/daily_metrics_{yesterday}.csv', index=False)
    product_metrics.to_csv(f'/tmp/product_metrics_{yesterday}.csv', index=False)
    
    return "Data transformation completed"

def load_analytics_data(**context):
    """Load data into analytics tables"""
    import pandas as pd
    import psycopg2
    from sqlalchemy import create_engine
    
    yesterday = context['ds']
    
    # Database connection
    engine = create_engine(f"postgresql://{Variable.get('DB_USER')}:{Variable.get('DB_PASSWORD')}@{Variable.get('DB_HOST')}/{Variable.get('DB_NAME')}")
    
    # Load daily metrics
    daily_df = pd.read_csv(f'/tmp/daily_metrics_{yesterday}.csv')
    daily_df.to_sql('analytics_salesmetrics', engine, if_exists='append', index=False)
    
    # Load product metrics
    product_df = pd.read_csv(f'/tmp/product_metrics_{yesterday}.csv')
    product_df.to_sql('analytics_productmetrics', engine, if_exists='append', index=False)
    
    return "Data loading completed"

# Define tasks
extract_task = PythonOperator(
    task_id='extract_sales_data',
    python_callable=extract_sales_data,
    dag=dag,
)

transform_task = PythonOperator(
    task_id='transform_sales_data',
    python_callable=transform_sales_data,
    dag=dag,
)

load_task = PythonOperator(
    task_id='load_analytics_data',
    python_callable=load_analytics_data,
    dag=dag,
)

# Health check
health_check = HttpSensor(
    task_id='api_health_check',
    http_conn_id='analytics_api',
    endpoint='health/',
    poke_interval=30,
    timeout=120,
    dag=dag,
)

# Set task dependencies
health_check >> extract_task >> transform_task >> load_task