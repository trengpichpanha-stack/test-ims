"""Async PDF generation helpers called from Celery tasks."""
import logging

logger = logging.getLogger(__name__)


def generate_inventory_pdf(report_params: dict, user_id: int):
    """
    Generates a stock summary PDF asynchronously.
    Called from the Celery 'reports' queue worker.
    """
    try:
        from weasyprint import HTML
        from django.template.loader import render_to_string
        from django.utils import timezone
        from apps.inventory import services

        variants = services.get_stock_summary(
            warehouse_id=report_params.get('warehouse_id')
        )
        total_value = services.get_inventory_value()

        html_string = render_to_string('reports/pdf/stock_summary_pdf.html', {
            'variants': variants,
            'total_value': total_value,
            'generated_at': timezone.now(),
        })

        pdf_bytes = HTML(string=html_string).write_pdf()
        logger.info(f"PDF generated for user {user_id} — {len(pdf_bytes)} bytes")
        return pdf_bytes

    except Exception as e:
        logger.error(f"PDF generation failed for user {user_id}: {e}")
        raise
