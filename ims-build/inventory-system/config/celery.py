import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('inventory')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Named queues
app.conf.task_routes = {
    'apps.inventory.tasks.*': {'queue': 'default'},
    'apps.reports.tasks.*': {'queue': 'reports'},
    'apps.inventory.tasks.send_low_stock_alert': {'queue': 'notifications'},
}
