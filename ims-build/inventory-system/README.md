# Enterprise Stock & Inventory Management System
### Built with Django 5 · PostgreSQL 16 · Redis · Celery · Docker

---

## Architecture Overview

This system implements every enterprise pattern from the PDF roadmap:

| Pattern | Implementation |
|---|---|
| **Service Layer** | `apps/inventory/services.py` — all business logic, zero logic in views |
| **Immutable Ledger** | `StockMovement` model — append-only, prevents update/delete |
| **Pessimistic Locking** | `select_for_update(nowait=True)` + exponential backoff retry |
| **Atomic Transactions** | `transaction.atomic()` wraps every stock mutation |
| **Post-commit Hooks** | `transaction.on_commit()` fires Celery tasks only after DB commit |
| **PostgreSQL FTS** | `SearchVectorField` + `GinIndex` — full-text search, no Elasticsearch |
| **Hierarchical Categories** | `django-mptt` self-referential tree with O(1) subtree queries |
| **Hybrid Schema** | Core relational fields + `JSONField (jsonb)` for variant attributes |
| **Audit Logging** | `django-auditlog` middleware for all model change tracking |
| **Async Tasks** | Celery workers for email alerts, PDF generation, FTS rebuild |
| **Role Security** | `django-guardian` object-level permissions |
| **Import/Export** | `django-import-export` for CSV/XLSX bulk operations |
| **REST API** | Django REST Framework with full CRUD + custom stock action endpoints |
| **PDF Reports** | WeasyPrint renders Django HTML templates to PDF |

---

## Quick Start

### Prerequisites
Install **Docker Desktop for Windows**: https://www.docker.com/products/docker-desktop/
- Enable WSL 2 backend when prompted (Settings → General → Use WSL 2)
- Make sure Docker Desktop is **running** (whale icon in system tray) before starting

---

### Windows — Recommended (PowerShell)
```powershell
# 1. Extract the zip, then open PowerShell inside the folder
# 2. Double-click start.ps1   OR run from PowerShell terminal:
powershell -ExecutionPolicy Bypass -File start.ps1
```
The script builds images, starts all 6 services, waits for health checks, and opens `http://localhost/` automatically.

### Windows — Command Prompt
```bat
REM Double-click start.bat, or run from cmd:
start.bat
```

### Windows — Manual (if scripts are blocked)
```bat
docker-compose up --build -d
```

### Stop the system
```bat
REM Double-click stop.bat, or:
docker-compose down

REM Full reset (deletes all data):
docker-compose down -v
```

---

**Access the system:**

| URL | Description |
|---|---|
| `http://localhost/` | Main application |
| `http://localhost/admin/` | Django admin panel |
| `http://localhost/api/docs/` | Interactive API documentation (Swagger UI) |

**Default credentials:** `admin` / `admin123`

> **First run** takes 3–5 minutes — Docker downloads base images and installs Python packages.
> Subsequent starts take ~15 seconds.

---

## Services

```
┌─────────────┬──────────────────────────────────────────────────┐
│ Service     │ Role                                             │
├─────────────┼──────────────────────────────────────────────────┤
│ nginx       │ Reverse proxy, static file serving (port 80)    │
│ web         │ Django/Gunicorn application server (port 8000)  │
│ db          │ PostgreSQL 16 database (port 5432)              │
│ redis       │ Message broker + Celery result backend          │
│ celery      │ Background task workers (3 queues)              │
│ celery-beat │ Periodic task scheduler                         │
└─────────────┴──────────────────────────────────────────────────┘
```

---

## Key Features

### 1. Inventory Management
- Hierarchical product categories (Electronics → Computers → Laptops → Gaming)
- Product variants with flexible JSON attributes (color, size, RAM, storage, etc.)
- Unique SKU constraint enforced at the database level
- Many-to-many supplier relationships with purchase price and MOQ tracking

### 2. Stock Operations (all through Service Layer)
- **Stock In** — Receive goods with PO reference and unit cost
- **Stock Out** — Dispatch goods with SO reference; rejects if insufficient stock
- **Adjustment** — Set absolute quantity after physical stocktake
- **Transfer** — Move stock between warehouses atomically (two ledger rows)

### 3. Concurrency Safety
```python
# From services.py — pessimistic locking pattern
with transaction.atomic():
    variant = ProductVariant.objects.select_for_update(nowait=True).get(id=variant_id)
    # ... validate and mutate
    ProductVariant.objects.filter(id=variant_id).update(
        current_stock=F('current_stock') + quantity  # atomic F() expression
    )
    transaction.on_commit(lambda: send_low_stock_alert.apply_async(...))
```

### 4. Full-Text Search (PostgreSQL FTS)
- Pre-computed `SearchVectorField` updated via Django signal on save
- `GinIndex` for sub-millisecond lookups on millions of records
- Weighted ranking: product name (A) > description (C)
- Fallback to `icontains` for short queries
- No Elasticsearch dependency

### 5. Reports
| Report | URL |
|---|---|
| Stock Summary | `/reports/stock-summary/` |
| Movement Log | `/reports/movements/` |
| Low Stock & Reorder | `/reports/low-stock/` |
| Inventory Valuation | `/reports/inventory-value/` |
| PDF Export | `/reports/pdf/stock-summary/` |
| CSV Export | `/reports/export/movements.csv` |

### 6. REST API
All endpoints under `/api/` with Swagger docs at `/api/docs/`

```
GET    /api/products/?q=laptop        # FTS product search
GET    /api/products/low_stock/       # All below-threshold SKUs
GET    /api/products/reorder_list/    # Reorder suggestions with suppliers
POST   /api/movements/stock_in/       # Receive goods
POST   /api/movements/stock_out/      # Dispatch goods
POST   /api/movements/adjustment/     # Stocktake correction
POST   /api/movements/transfer/       # Inter-warehouse transfer
```

---

## Project Structure

```
inventory-system/
├── config/                  # Django project config
│   ├── settings.py
│   ├── urls.py
│   └── celery.py
├── apps/
│   ├── inventory/
│   │   ├── models.py        # Category, Supplier, Warehouse, Product,
│   │   │                    # ProductVariant, StockMovement
│   │   ├── services.py      # Service layer — ALL business logic here
│   │   ├── tasks.py         # Celery async tasks
│   │   ├── signals.py       # FTS vector rebuild on product save
│   │   ├── views.py         # Web views (thin — delegate to services)
│   │   ├── api_views.py     # DRF ViewSets
│   │   ├── serializers.py
│   │   ├── admin.py         # Import/Export enabled admin
│   │   └── management/commands/
│   │       ├── wait_for_db.py
│   │       └── create_demo_data.py
│   └── reports/
│       ├── views.py         # Report views + PDF/CSV export
│       └── generators.py    # Async PDF generation
├── templates/               # Django HTML templates
├── nginx/nginx.conf
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env
```

---

## Configuration

Edit `.env` to configure:
- `SECRET_KEY` — Change before production
- `DEBUG` — Set to `False` in production
- `DATABASE_URL` — PostgreSQL connection string
- `EMAIL_HOST_*` — For live low-stock alert emails (defaults to console backend)
- `REDIS_URL` — Redis connection

---

## Useful Commands (Windows)

Open **PowerShell** or **Command Prompt** in the project folder, then:

```bat
:: View live application logs
docker-compose logs -f web

:: View all service logs
docker-compose logs -f

:: Open a Django shell inside the container
docker-compose exec web python manage.py shell

:: Run migrations manually
docker-compose exec web python manage.py migrate

:: Rebuild PostgreSQL Full-Text Search vectors
docker-compose exec web python manage.py shell -c "from apps.inventory.services import rebuild_search_vectors; rebuild_search_vectors()"

:: Create a new superuser
docker-compose exec web python manage.py createsuperuser

:: Import products from CSV or Excel
::  → Open http://localhost/admin/inventory/product/ → click "Import"

:: Stop all services (keeps data)
docker-compose down

:: Stop and wipe all data (full reset)
docker-compose down -v

:: Restart just the web service
docker-compose restart web

:: Check service status
docker-compose ps
```

---

## Technology Stack

| Layer | Technology |
|---|---|
| Framework | Django 5.1 |
| Database | PostgreSQL 16 (jsonb, FTS, GIN indexes) |
| Cache/Queue | Redis 7 |
| Task Queue | Celery 5 + django-celery-beat |
| API | Django REST Framework + drf-spectacular |
| Categories | django-mptt |
| Audit | django-auditlog |
| Permissions | django-guardian |
| Import/Export | django-import-export |
| PDF | WeasyPrint |
| Server | Gunicorn 4-worker |
| Proxy | Nginx Alpine |
| Containers | Docker Compose |
