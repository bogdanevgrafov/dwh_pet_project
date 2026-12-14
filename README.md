# Rental Platform ELT Pipeline (`Training`)

Учебный Data Engineering проект: сквозной ELT-пайплайн для платформы аренды квартир на базе **Apache Airflow 3.2.2**, **PostgreSQL**, **dbt** и **Apache Superset** в Docker Compose (дополнительно в стеке развёрнуты ClickHouse, Kafka, Debezium, MinIO, Spark и Jupyter).

## Архитектура потока данных

```text
scripts/generate_rental_data.py
   │  Генерация JSON-батчей (batch_01 -> пауза 90 сек -> batch_02) + ready.flag
   ▼
data/incoming/
   │
   ▼  Airflow DAG: elt_pet_project (schedule: 1 min)
   ├─ catch_file.wait_batch (FileSensor ждёт ready.flag)
   ├─ catch_file.remove_flag
   ├─ work_with_data.load_data (plugins/load_data.py -> PostgreSQL raw.*)
   ├─ work_with_data.archive_batch (перенос батча в data/archive/)
   └─ work_with_data.run_dbt (docker exec dbt dbt build)
         │
         ▼
PostgreSQL (mydb): raw ─▶ dwh_staging ─▶ dwh_snapshots ─▶ dwh_core ─▶ dwh_marts ─▶ Superset
```

---

## Стек и сервисы (`docker-compose.yml`)

| Сервис | Назначение | Адрес / порт | Доступ по умолчанию |
| --- | --- | --- | --- |
| `airflow-webserver` / `scheduler` / `dag-processor` | Оркестрация ELT-пайплайна (Airflow 3.2.2) | `http://localhost:8080` | `admin` / `admin` |
| `postgres-src` | База данных источников и DWH (PostgreSQL 14) | `localhost:5433` (в сети Docker `postgres-src:5432`) | БД `mydb`, `postgres` / `postgres` |
| `dbt` | Трансформации, снапшоты и тесты данных (проект `de1`) | контейнер `dbt` | профиль `dbt/profiles.yml` |
| `superset` | BI-визуализация поверх DWH / ClickHouse | `http://localhost:8088` | см. `ИНСТРУКЦИИ/активация superset.txt` |
| `clickhouse` | Аналитическая БД (для вспомогательных сценариев) | `8123` (HTTP), `9000` (Native) | `default` / без пароля |
| `minio` | S3-совместимое хранилище | `9002` (API), `9001` (Console) | `minio` / `minio123` |
| `kafka` / `kafka-ui` / `debezium` | Стриминг и CDC (вспомогательные скрипты) | Kafka `29092`, UI `8082`, Connect `8083` | — |
| `spark` / `jupyter` | Spark-обработка и ноутбуки | Spark UI `8081`, Master `7077`, Jupyter `8889` | токен `admin` |

---

## Создаваемые таблицы и слои DWH (PostgreSQL, БД `mydb`)

### 1. Слой `raw` (сырые данные из JSON)
Заполняется задачей `work_with_data.load_data` (`plugins/load_data.py`). Все таблицы содержат служебные поля `raw_id`, `_loaded_at`, `_source_file`.

| Таблица | Описание |
| --- | --- |
| `raw.users` | Пользователи сервиса (арендаторы и собственники) |
| `raw.phones` | Номера телефонов пользователей |
| `raw.apartments` | Карточки квартир |
| `raw.listing` | Объявления об аренде |
| `raw.contracts` | Договоры аренды |
| `raw.payments` | Платежи (`rent`, `deposit`, `commission`) |
| `raw.reviews` | Отзывы по договорам аренды |

### 2. Слой `dwh_staging` (`VIEW`, dbt)
Очистка и дедупликация сырых данных: дедупликация макросом `deduplicate`, нормализация названий городов макросом `clean_city`, приведение телефонов к формату `7XXXXXXXXXX` и выбор основного телефона, валидация `email`, нормализация статусов, обработка аномальных дат/чисел и фильтрация битых ключей.

| Представление | Источник |
| --- | --- |
| `dwh_staging.stg_users` | `raw.users` |
| `dwh_staging.stg_phones` | `raw.phones` |
| `dwh_staging.stg_apartments` | `raw.apartments` |
| `dwh_staging.stg_listing` | `raw.listing` |
| `dwh_staging.stg_contracts` | `raw.contracts` |
| `dwh_staging.stg_payments` | `raw.payments` |
| `dwh_staging.stg_reviews` | `raw.reviews` |

### 3. Слой `dwh_snapshots` (`TABLE`, dbt snapshot)
Хранение истории изменений (SCD Type 2) по стратегии `timestamp` (`unique_key: listing_id`, `updated_at: updated_at`).

| Таблица | Описание |
| --- | --- |
| `dwh_snapshots.snap_listings` | Исторические версии объявлений (`dbt_scd_id`, `dbt_valid_from`, `dbt_valid_to`) |

### 4. Слой `dwh_core` (`TABLE` / `INCREMENTAL`, dbt — Star Schema)
Модель данных «звезда» (измерения и таблицы фактов):

| Таблица | Материализация | Описание |
| --- | --- | --- |
| `dwh_core.dim_users` | `table` | Пользователи с основным телефоном и возрастной группой (`age_group`) |
| `dwh_core.dim_apartments` | `table` | Квартиры с расчётом среднего рейтинга (`avg_rating`) и числа отзывов (`reviews_count`) |
| `dwh_core.dim_listings` | `table` | SCD2-измерение объявлений на базе `snap_listings` (`listing_sk`, `valid_from`, `valid_to`, `is_current`) |
| `dwh_core.dim_date` | `table` | Календарь на период `2018-01-01` — `2027-12-31` (`date_id`, год, квартал, месяц, день недели, выходной) |
| `dwh_core.fct_contracts` | `table` | Факты договоров с привязкой к исторической версии объявления `listing_sk`, размером скидки (`discount_amount`) и временем до сдачи (`days_to_rent`) |
| `dwh_core.fct_payments` | `incremental` (`delete+insert`, `unique_key='payment_id'`) | Факты платежей с окном пересчёта 2 дня, расчётом дней просрочки (`overdue_days`) и флага просрочки (`is_overdue`) |

### 5. Слой `dwh_marts` (`TABLE`, dbt — аналитические витрины)
Итоговые витрины для отчётности и подключения к BI:

| Витрина | Описание |
| --- | --- |
| `dwh_marts.mart_contracts_wide` | Широкая витрина по договорам: город, комнаты, площадь, рейтинг квартиры, возрастная группа арендатора, аренда, цена объявления, скидка, депозит, `days_to_rent`, `price_per_sqm` |
| `dwh_marts.mart_monthly_payments` | Помесячная агрегация платежей в разрезе города, месяца, типа и статуса платежа: `payments_count`, `total_amount`, `overdue_count`, `overdue_rate_pct`, `avg_overdue_days` |

> [!NOTE]
> Команда `dbt build` также прогоняет тесты качества данных (`unique`, `not_null`, `accepted_values`, `relationships`), описанные в `dbt/models/staging/_staging.yml` и `dbt/models/core/_core.yml`.

---

## Как запустить проект

### Шаг 1. Предварительные требования и загрузка JAR
1. Установите **Docker / Docker Compose** и **Python 3.11+**.
2. Скачайте крупный JAR-файл для Spark/Airflow (323 MB, не хранится в Git) и поместите его в `spark/jars/`:
   - Ссылка: https://repo1.maven.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.12.526/aws-java-sdk-bundle-1.12.526.jar
   - Итоговый путь: `spark/jars/aws-java-sdk-bundle-1.12.526.jar` (файл нужен при сборке `Dockerfile.airflow`).

### Шаг 2. Поднятие инфраструктуры в Docker
Из корня проекта выполните:
```bash
docker compose up -d --build
```
Дождитесь завершения контейнера инициализации `airflow-init` и перехода в рабочий статус `airflow-webserver`, `airflow-scheduler`, `airflow-dag-processor`, `postgres-src` и `dbt`.

### Шаг 3. Первичная настройка PostgreSQL и Airflow (один раз)
1. **Создайте схему `raw` и таблицы-источники в PostgreSQL (`mydb`):**

<details>
<summary>SQL DDL для создания схемы <code>raw</code> и 7 таблиц</summary>

```bash
docker exec -i postgres-src psql -U postgres -d mydb <<'SQL'
CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.users (
    raw_id SERIAL PRIMARY KEY,
    _loaded_at TIMESTAMP DEFAULT now(),
    _source_file TEXT,
    user_id BIGINT,
    full_name TEXT,
    city TEXT,
    email TEXT,
    birth_date DATE,
    registration_address TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.phones (
    raw_id SERIAL PRIMARY KEY,
    _loaded_at TIMESTAMP DEFAULT now(),
    _source_file TEXT,
    phones_id BIGINT,
    user_id BIGINT,
    phone TEXT,
    is_primary BOOLEAN
);

CREATE TABLE IF NOT EXISTS raw.apartments (
    raw_id SERIAL PRIMARY KEY,
    _loaded_at TIMESTAMP DEFAULT now(),
    _source_file TEXT,
    apartments_id BIGINT,
    city TEXT,
    address TEXT,
    owner_id BIGINT,
    rooms_count SMALLINT,
    area NUMERIC(10, 2)
);

CREATE TABLE IF NOT EXISTS raw.listing (
    raw_id SERIAL PRIMARY KEY,
    _loaded_at TIMESTAMP DEFAULT now(),
    _source_file TEXT,
    listing_id BIGINT,
    apartments_id BIGINT,
    status TEXT,
    deposit NUMERIC(12, 2),
    monthly_price NUMERIC(12, 2),
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    closed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.contracts (
    raw_id SERIAL PRIMARY KEY,
    _loaded_at TIMESTAMP DEFAULT now(),
    _source_file TEXT,
    contract_id BIGINT,
    user_id BIGINT,
    listing_id BIGINT,
    monthly_rent NUMERIC(12, 2),
    deposit NUMERIC(12, 2),
    start_date DATE,
    end_date DATE,
    status TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.payments (
    raw_id SERIAL PRIMARY KEY,
    _loaded_at TIMESTAMP DEFAULT now(),
    _source_file TEXT,
    payment_id BIGINT,
    contract_id BIGINT,
    amount NUMERIC(10, 2),
    status TEXT,
    payment_type TEXT,
    billing_period DATE,
    paid_at TIMESTAMP,
    due_date DATE,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.reviews (
    raw_id SERIAL PRIMARY KEY,
    _loaded_at TIMESTAMP DEFAULT now(),
    _source_file TEXT,
    review_id BIGINT,
    author_id BIGINT,
    contract_id BIGINT,
    comment TEXT,
    rating SMALLINT,
    created_at TIMESTAMP
);
SQL
```

</details>

2. **Создайте подключение `postgres_pet` в Airflow:**
   Откройте Airflow UI (`http://localhost:8080`, логин/пароль: `admin` / `admin`), перейдите в **Admin → Connections** и добавьте подключение:
   - **Connection Id:** `postgres_pet`
   - **Connection Type:** `Postgres`
   - **Host:** `postgres-src`
   - **Port:** `5432`
   - **Database:** `mydb`
   - **Login / Password:** `postgres` / `postgres`

### Шаг 4. Локальное окружение для генератора данных
Установите зависимости (для самого генератора достаточно `Faker==33.3.1`, либо установите полный список из `requirements.txt`):
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Шаг 5. Запуск пайплайна (важный порядок действий!)

> [!IMPORTANT]
> **Обязательно соблюдайте порядок запуска:**
> 1. **Сначала включите DAG `elt_pet_project` в Airflow**, и только потом запускайте `scripts/generate_rental_data.py`.
> 2. **Почему это важно:** скрипт генерации данных работает поэтапно — он выгружает `batch_01` и создаёт файл-маркер `ready.flag`, затем ждёт 90 секунд, после чего выгружает `batch_02` (в котором приходят обновления статусов/цен для проверки SCD2-снапшота `snap_listings` и инкрементальной загрузки `fct_payments`) и снова создаёт `ready.flag`.
>    - Когда DAG уже включён (работает каждую минуту, `max_active_runs=1`), `FileSensor` (`wait_batch`) перехватывает первый `ready.flag`, удаляет его (`remove_flag`), загружает `batch_01`, переносит его в `data/archive/` и запускает `dbt build`. Следующий запуск DAG точно так же перехватывает второй `ready.flag` и обрабатывает `batch_02`.
>    - Если запустить `generate_rental_data.py` **до** включения DAG, оба батча окажутся в `data/incoming/` с одним `ready.flag`, из-за чего они не обработаются раздельно по расписанию (потеряется пошаговая фиксация истории в `snap_listings` и инкрементальность `fct_payments`).

Порядок команд:
1. В Airflow UI (`http://localhost:8080`) переведите переключатель DAG **`elt_pet_project`** в состояние **Active (unpaused)**.
2. После этого запустите генератор данных из корня проекта:
   ```bash
   python scripts/generate_rental_data.py --output-dir ./data/incoming
   ```
   *(Опционально для быстрого тестового прогона можно уменьшить объём, например: `--rows-per-table 1000`.)*

### Шаг 6. Проверка результатов
После завершения обоих запусков DAG проверьте витрины и снапшот в PostgreSQL:
```bash
docker exec -it postgres-src psql -U postgres -d mydb -c "SELECT count(*) FROM dwh_marts.mart_contracts_wide;"
docker exec -it postgres-src psql -U postgres -d mydb -c "SELECT * FROM dwh_marts.mart_monthly_payments LIMIT 10;"
docker exec -it postgres-src psql -U postgres -d mydb -c "SELECT count(*) FROM dwh_snapshots.snap_listings WHERE dbt_valid_to IS NOT NULL;"
```
При необходимости dbt можно запустить вручную:
```bash
docker exec -it dbt dbt build
```

Для подключения **Apache Superset** к базе воспользуйтесь инструкцией в `ИНСТРУКЦИИ/активация superset.txt`. Вспомогательные сценарии для Spark/Kafka/ClickHouse описаны в `Training_instruction.md` и папке `ИНСТРУКЦИИ/`.

---

## Структура проекта

```text
.
├── dags/
│   └── elt_pet_project.py        # Airflow DAG (FileSensor -> load_data -> archive & dbt build)
├── plugins/
│   └── load_data.py              # Загрузка JSON-батчей в PostgreSQL (схема raw)
├── dbt/
│   ├── dbt_project.yml           # Конфигурация dbt-проекта de1
│   ├── profiles.yml              # Подключение dbt к postgres-src
│   ├── macros/                   # Макросы clean_city и deduplicate
│   ├── snapshots/                # SCD2-снапшот snap_listings
│   └── models/                   # Слои staging, core и marts + data tests
├── scripts/
│   ├── generate_rental_data.py   # Генератор связанных батчей для ELT-пайплайна
│   └── ...                       # Скрипты для Spark / Kafka / MinIO / ClickHouse
├── config/                       # Конфиги Superset и Jupyter
├── spark/                        # Dockerfile.spark, requirements.txt и JAR-ы
├── ИНСТРУКЦИИ/                   # Заметки по Superset, Debezium и Spark-пайплайнам
├── docker-compose.yml
├── Dockerfile.airflow
├── Dockerfile.dbt
├── Dockerfile.superset
└── requirements.txt
```
