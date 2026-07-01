"""
Creates realistic demo data so the system is usable immediately after docker-compose up.
Run: python manage.py create_demo_data
"""
import random
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils.text import slugify

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed the database with realistic demo inventory data'

    def handle(self, *args, **options):
        from apps.inventory.models import (
            Category, Supplier, Warehouse, Product,
            ProductVariant, ProductSupplier
        )
        from apps.inventory.services import execute_stock_in

        # Skip if data already exists
        if Product.objects.exists():
            self.stdout.write('Demo data already exists, skipping.')
            return

        self.stdout.write('Creating demo data...')

        # ── Superuser ──────────────────────────────────────────────────────
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
            self.stdout.write('  Created admin user (admin / admin123)')

        staff = User.objects.create_user('warehouse_staff', 'staff@example.com', 'staff123',
                                         first_name='Sam', last_name='Rivera')

        # ── Warehouses ──────────────────────────────────────────────────────
        wh_main = Warehouse.objects.create(name='Main Warehouse', location='Phnom Penh, Cambodia')
        wh_north = Warehouse.objects.create(name='North Hub', location='Siem Reap, Cambodia')
        self.stdout.write('  Created 2 warehouses')

        # ── Suppliers ──────────────────────────────────────────────────────
        suppliers_data = [
            ('TechSource Asia', 'procurement@techsource.asia', 'James Wong', 14),
            ('GlobalParts Co.', 'orders@globalparts.com', 'Priya Nair', 7),
            ('FastShip Ltd.', 'supply@fastship.com', 'Marc Dubois', 5),
        ]
        suppliers = []
        for name, email, contact, lead in suppliers_data:
            s = Supplier.objects.create(
                name=name, email=email, contact_person=contact,
                lead_time_days=lead, phone=f'+855-{random.randint(10,99)}-{random.randint(100000,999999)}'
            )
            suppliers.append(s)
        self.stdout.write('  Created 3 suppliers')

        # ── Categories ──────────────────────────────────────────────────────
        electronics = Category.objects.create(name='Electronics', slug='electronics')
        computers = Category.objects.create(name='Computers', slug='computers', parent=electronics)
        laptops = Category.objects.create(name='Laptops', slug='laptops', parent=computers)
        peripherals = Category.objects.create(name='Peripherals', slug='peripherals', parent=electronics)

        apparel = Category.objects.create(name='Apparel', slug='apparel')
        shirts = Category.objects.create(name='Shirts', slug='shirts', parent=apparel)

        office = Category.objects.create(name='Office Supplies', slug='office-supplies')
        self.stdout.write('  Created category hierarchy')

        # ── Products & Variants ─────────────────────────────────────────────
        admin_user = User.objects.get(username='admin')

        products_config = [
            {
                'name': 'ProBook Laptop 15"',
                'desc': 'High-performance business laptop with 15-inch IPS display.',
                'category': laptops,
                'base_price': Decimal('899.00'),
                'variants': [
                    {'sku': 'LPTP-15-8G-256', 'attrs': {'RAM': '8GB', 'Storage': '256GB SSD'}, 'price': Decimal('899.00'), 'threshold': 5},
                    {'sku': 'LPTP-15-16G-512', 'attrs': {'RAM': '16GB', 'Storage': '512GB SSD'}, 'price': Decimal('1099.00'), 'threshold': 5},
                ],
                'supplier': suppliers[0],
                'purchase_price': Decimal('620.00'),
            },
            {
                'name': 'Mechanical Keyboard TKL',
                'desc': 'Tenkeyless mechanical keyboard with Cherry MX switches.',
                'category': peripherals,
                'base_price': Decimal('129.00'),
                'variants': [
                    {'sku': 'KB-TKL-RED', 'attrs': {'Switch': 'Cherry MX Red', 'Color': 'Black'}, 'price': Decimal('129.00'), 'threshold': 15},
                    {'sku': 'KB-TKL-BLUE', 'attrs': {'Switch': 'Cherry MX Blue', 'Color': 'White'}, 'price': Decimal('139.00'), 'threshold': 15},
                ],
                'supplier': suppliers[1],
                'purchase_price': Decimal('72.00'),
            },
            {
                'name': 'Ultra HD Monitor 27"',
                'desc': '4K UHD 27-inch IPS monitor, 144Hz, HDR400.',
                'category': peripherals,
                'base_price': Decimal('449.00'),
                'variants': [
                    {'sku': 'MON-27-4K-BLK', 'attrs': {'Resolution': '4K', 'Color': 'Black'}, 'price': Decimal('449.00'), 'threshold': 8},
                    {'sku': 'MON-27-4K-WHT', 'attrs': {'Resolution': '4K', 'Color': 'White'}, 'price': Decimal('459.00'), 'threshold': 8},
                ],
                'supplier': suppliers[0],
                'purchase_price': Decimal('290.00'),
            },
            {
                'name': 'Classic Oxford Shirt',
                'desc': 'Premium cotton Oxford button-down shirt. Machine washable.',
                'category': shirts,
                'base_price': Decimal('39.00'),
                'variants': [
                    {'sku': 'SHIRT-OXF-S-WHT', 'attrs': {'Size': 'S', 'Color': 'White'}, 'price': Decimal('39.00'), 'threshold': 20},
                    {'sku': 'SHIRT-OXF-M-WHT', 'attrs': {'Size': 'M', 'Color': 'White'}, 'price': Decimal('39.00'), 'threshold': 20},
                    {'sku': 'SHIRT-OXF-L-BLU', 'attrs': {'Size': 'L', 'Color': 'Blue'}, 'price': Decimal('39.00'), 'threshold': 20},
                    {'sku': 'SHIRT-OXF-XL-BLU', 'attrs': {'Size': 'XL', 'Color': 'Blue'}, 'price': Decimal('41.00'), 'threshold': 15},
                ],
                'supplier': suppliers[2],
                'purchase_price': Decimal('18.00'),
            },
            {
                'name': 'Wireless Ergonomic Mouse',
                'desc': 'Bluetooth ergonomic mouse, 6-button programmable.',
                'category': peripherals,
                'base_price': Decimal('59.00'),
                'variants': [
                    {'sku': 'MOUSE-ERG-BLK', 'attrs': {'Color': 'Black', 'DPI': '4000'}, 'price': Decimal('59.00'), 'threshold': 20},
                    {'sku': 'MOUSE-ERG-GRY', 'attrs': {'Color': 'Gray', 'DPI': '4000'}, 'price': Decimal('59.00'), 'threshold': 20},
                ],
                'supplier': suppliers[1],
                'purchase_price': Decimal('28.00'),
            },
            {
                'name': 'A4 Copy Paper (500 sheets)',
                'desc': 'Premium 80gsm A4 white copy paper, ream of 500 sheets.',
                'category': office,
                'base_price': Decimal('7.50'),
                'variants': [
                    {'sku': 'PAPER-A4-80GSM', 'attrs': {'Weight': '80gsm', 'Sheets': '500'}, 'price': Decimal('7.50'), 'threshold': 50},
                ],
                'supplier': suppliers[2],
                'purchase_price': Decimal('4.20'),
            },
            {
                'name': 'USB-C Hub 7-in-1',
                'desc': '7-in-1 USB-C hub: 4K HDMI, 3x USB-A, SD card, PD 100W.',
                'category': peripherals,
                'base_price': Decimal('49.00'),
                'variants': [
                    {'sku': 'HUB-USBC-7IN1-SLV', 'attrs': {'Color': 'Silver', 'Ports': '7'}, 'price': Decimal('49.00'), 'threshold': 25},
                ],
                'supplier': suppliers[0],
                'purchase_price': Decimal('24.00'),
            },
        ]

        all_variants = []
        for cfg in products_config:
            product = Product.objects.create(
                name=cfg['name'],
                description=cfg['desc'],
                category=cfg['category'],
                base_price=cfg['base_price'],
            )
            ProductSupplier.objects.create(
                product=product,
                supplier=cfg['supplier'],
                purchase_price=cfg['purchase_price'],
                moq=random.choice([5, 10, 20]),
                is_preferred=True,
            )
            for v_cfg in cfg['variants']:
                variant = ProductVariant.objects.create(
                    product=product,
                    sku=v_cfg['sku'],
                    attributes=v_cfg['attrs'],
                    price=v_cfg['price'],
                    low_stock_threshold=v_cfg['threshold'],
                )
                all_variants.append(variant)

        self.stdout.write(f'  Created {len(products_config)} products with {len(all_variants)} variants')

        # ── Stock movements ─────────────────────────────────────────────────
        for variant in all_variants:
            qty = random.randint(10, 150)
            execute_stock_in(
                variant_id=variant.id,
                warehouse_id=wh_main.id,
                quantity=qty,
                unit_cost=None,
                reference='INIT-STOCK-001',
                notes='Initial stock load',
                created_by=admin_user,
            )
            # Some items also in north hub
            if random.random() > 0.5:
                execute_stock_in(
                    variant_id=variant.id,
                    warehouse_id=wh_north.id,
                    quantity=random.randint(5, 40),
                    reference='INIT-STOCK-001',
                    notes='Initial stock load — North Hub',
                    created_by=admin_user,
                )

        # Simulate some outgoing movements to make the ledger interesting
        from apps.inventory.services import execute_stock_out
        for _ in range(20):
            variant = random.choice(all_variants)
            try:
                execute_stock_out(
                    variant_id=variant.id,
                    warehouse_id=wh_main.id,
                    quantity=random.randint(1, 5),
                    reference=f'SO-DEMO-{random.randint(1000,9999)}',
                    notes='Demo sale',
                    created_by=staff,
                )
            except ValueError:
                pass  # Skip if insufficient stock

        self.stdout.write(self.style.SUCCESS(
            '\n✓ Demo data created successfully!\n'
            '  → Admin: http://localhost/admin/  (admin / admin123)\n'
            '  → App:   http://localhost/\n'
            '  → API:   http://localhost/api/docs/\n'
        ))
