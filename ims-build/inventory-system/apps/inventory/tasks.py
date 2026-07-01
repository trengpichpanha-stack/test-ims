import logging
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger(__name__)


@shared_task(bind=True, queue='notifications', max_retries=3, default_retry_delay=60)
def send_low_stock_alert(self, variant_id: int):
    """
    Dispatched AFTER transaction commits (via on_commit hook).
    Notifies relevant suppliers that stock is below threshold.
    """
    from .models import ProductVariant, ProductSupplier

    try:
        variant = ProductVariant.objects.select_related('product').get(id=variant_id)
        suppliers = ProductSupplier.objects.filter(
            product=variant.product
        ).select_related('supplier')

        supplier_emails = [ps.supplier.email for ps in suppliers if ps.supplier.email]

        if supplier_emails:
            subject = f"[Low Stock Alert] {variant.product.name} — SKU: {variant.sku}"
            message = (
                f"Dear Supplier,\n\n"
                f"This is an automated low-stock notification.\n\n"
                f"Product: {variant.product.name}\n"
                f"SKU: {variant.sku}\n"
                f"Current Stock: {variant.current_stock} units\n"
                f"Threshold: {variant.low_stock_threshold} units\n\n"
                f"Please prepare a replenishment order at your earliest convenience.\n\n"
                f"— Inventory Management System"
            )
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=supplier_emails,
                fail_silently=False,
            )
            logger.info(
                f"Low-stock alert sent for variant {variant.sku} to {len(supplier_emails)} supplier(s)."
            )
        else:
            logger.warning(f"No supplier emails found for variant {variant_id}.")

    except Exception as exc:
        logger.error(f"Failed to send low-stock alert for variant {variant_id}: {exc}")
        raise self.retry(exc=exc)


@shared_task(queue='default')
def rebuild_fts_vectors():
    """Periodic task: rebuild PostgreSQL FTS search vectors for all products."""
    from .services import rebuild_search_vectors
    rebuild_search_vectors()
    logger.info("FTS vector rebuild complete.")


@shared_task(queue='reports')
def generate_inventory_report_async(report_params: dict, user_id: int):
    """Offload heavy PDF generation to background worker."""
    from apps.reports.generators import generate_inventory_pdf
    logger.info(f"Generating inventory report for user {user_id} with params {report_params}")
    generate_inventory_pdf(report_params, user_id)
