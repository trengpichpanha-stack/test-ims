from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.postgres.search import SearchVector


@receiver(post_save, sender='inventory.Product')
def update_product_search_vector(sender, instance, **kwargs):
    """
    Updates the pre-computed FTS search_vector after every Product save.
    Uses update() to avoid recursion (doesn't trigger signal again).
    """
    sender.objects.filter(pk=instance.pk).update(
        search_vector=(
            SearchVector('name', weight='A') +
            SearchVector('description', weight='C')
        )
    )
