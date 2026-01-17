# tzproject — тестовое задание (Django + DRF)

Проект включает две части:
- **Shortener**: сервис сокращения ссылок (аналог clck.ru) с массовым импортом из Excel и генерацией QR (SVG/PDF). 
- **Sales**: серверная часть регистрации и выбора товарных позиций, импортируемых с страницы Praesens Sochi, с правилами для доп. позиций (show/hide/disable/price/discount). [file:407]

## Стек
- Python (Poetry) 
- Django + Django REST Framework 
- Celery + Redis (фоновые задачи) 
- PostgreSQL (через `DATABASE_URL`) 
- openpyxl (Excel), qrcode + cairosvg (QR SVG/PDF), requests + bs4 + lxml (парсинг) 

## Структура и URL’ы
В проекте подключены приложения `shortener` и `sales`.  
Основные роуты задаются в `config/urls.py`: 
- `/admin/` — django-admin 
- `/api/v1/...` — API shortener 
- `/api/v1/sales/...` и `/api/sales/...` — API sales 
- `/...` — редирект коротких ссылок через отдельный urlconf `shortener/urls_redirect.py`

> Точные пути эндпоинтов зависят от `shortener/urls.py` и `sales/urls.py`, но префиксы выше соответствуют настройкам проекта. 

## Переменные окружения (.env)
Минимально важные настройки (пример): [file:407]
- `DATABASE_URL` — строка подключения к Postgres (обязательна) 
- `BASE_SHORT_URL` — базовый URL для формирования short_url 
- `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` — Redis для Celery 
- `ALLOWED_HOSTS`, `SECRET_KEY`, `DEBUG` 
- `PRAESENS_SOCHI_URL` — URL источника для импорта товаров Praesens 

## Запуск (без Docker)
1. Установить зависимости:
   ```bash
   poetry install
    ```

2. Экспортировать переменные окружения (или создать .env) и применить миграции:

    ``` bash 

    python manage.py migrate
    ```


3. Создать суперпользователя (опционально):

    ```bash
    python manage.py createsuperuser
    ```

4. Запустить сервер:

    ```bash
    python manage.py runserver
    ```

5. Для фоновых задач запустить Celery worker (нужен Redis):

    ```bash
    celery -A config.celery worker -l INFO -Q default
    ```

6. Импорт товаров Praesens
В проекте есть management-команда для импорта товара(ов) со страницы Praesens Sochi (stage 1).
Пример запуска:

    ```bash
    python manage.py import_praesens_sochi --url "https://praesens.ru/events/all-R/aig/sochi/"
    ```

7. Тесты
Конфигурация pytest задаёт DJANGO_SETTINGS_MODULE=config.settings. 
Запуск:

    ```bash

    pytest
    ```
   
Sales эндпоинты
sales подключён двумя префиксами: /api/v1/sales/ и /api/sales/, поэтому каждый эндпоинт доступен в двух вариантах URL.

Дальше в примерах использую http://localhost:8000 как base URL.


Products (через router)
Список товаров (GET):

```bash
curl "http://localhost:8000/api/v1/sales/products/"
# или
curl "http://localhost:8000/api/sales/products/"
```
Один товар по id (GET):

```bash
curl "http://localhost:8000/api/v1/sales/products/<PRODUCT_UUID>/"
```
Текущий продукт

Текущий primary продукт (GET):

```bash
curl "http://localhost:8000/api/v1/sales/product/current/"
# или
curl "http://localhost:8000/api/sales/product/current/"
```
Registrations (через router)
Список регистраций (GET):

```bash
curl "http://localhost:8000/api/v1/sales/registrations/"
```
Одна регистрация по id (GET):


```bash
curl "http://localhost:8000/api/v1/sales/registrations/<REG_UUID>/"
```
Создать регистрацию + продукт

POST /registration/create-with-product/:

```bash
curl -X POST "http://localhost:8000/api/v1/sales/registration/create-with-product/" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "fullname": "Test User",
    "phone": "+79990000000",
    "product_id": "00000000-0000-0000-0000-000000000000"
  }'
```