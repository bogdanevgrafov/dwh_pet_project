import os
import json
from airflow.providers.postgres.hooks.postgres import PostgresHook


TABLE_CONFIG = {
    "phones": {
        "table": "raw.phones",
        "columns": ["phones_id", "user_id", "phone", "is_primary"]
    },
    "users": {
        "table": "raw.users",
        "columns": ["user_id", "full_name", "city", "email", "birth_date", "registration_address", "created_at", "updated_at"]
    },
    "apartments": {
        "table": "raw.apartments",
        "columns": ["apartments_id", "city", "address", "owner_id", "rooms_count", "area"]
    },
    "listing": {
        "table": "raw.listing",
        "columns": ["listing_id", "apartments_id", "status", "deposit", "monthly_price", "created_at", "updated_at", "closed_at"]
    },
    "contracts": {
        "table": "raw.contracts",
        "columns": ["contract_id", "user_id", "listing_id", "monthly_rent", "deposit", "start_date", "end_date", "status", "created_at", "updated_at"]
    },
    "payments": {
        "table": "raw.payments",
        "columns": ["payment_id", "contract_id", "amount", "status", "payment_type", "billing_period", "paid_at", "due_date", "created_at", "updated_at"]
    },
    "reviews": {
        "table": "raw.reviews",
        "columns": ["review_id", "author_id", "contract_id", "comment", "rating", "created_at"]
    }
}

def extract():
    INCOMING_PATH = '/opt/airflow/data/incoming'

    batches = [
        d for d in os.listdir(INCOMING_PATH)
        if os.path.isdir(os.path.join(INCOMING_PATH, d)) and d.startswith("batch_")
    ]

    if not batches:
        print("No batches found")
        return None, None

    batches.sort()
    current_batch = batches[0]
    batch_path = os.path.join(INCOMING_PATH, current_batch)

    batch_data = {}
    for file_name in os.listdir(batch_path):
        if file_name.endswith(".json"):
            entity_name = file_name.replace(".json", "")
            file_path = os.path.join(batch_path, file_name)
            with open(file_path, 'r', encoding='utf-8') as json_file:
                batch_data[entity_name] = json.load(json_file)


    return current_batch, batch_data


def load(batch_name, data):
    pg_hook = PostgresHook(postgres_conn_id="postgres_pet")


    for entity in TABLE_CONFIG.keys():
        if entity not in data.keys():
            print(f'Error: Missing data for entity {entity}')
            return False

    for entity, config in TABLE_CONFIG.items():
        business_columns = config.get("columns")
        columns = ['_source_file'] + business_columns
        table = 'raw.' + entity
        source_file = f'{batch_name}/{entity}.json'

        tuples_data = []
        dict_data = data[entity]
        for row_dict in dict_data:
            tuple_data = [source_file] + [row_dict.get(col) for col in business_columns]
            tuples_data.append(tuple(tuple_data))

        if tuples_data:
            pg_hook.insert_rows(
                table=table,
                target_fields=columns,
                rows=tuples_data,
                commit_every=1000
            )

            print(f'Успешно загружено {len(tuples_data)} строк в таблицу {table}')

    return True

def extract_load():
    batch_name, data = extract()
    if not batch_name or not data:
        print('Error: Missing data for entity')
        return None

    success = load(batch_name, data)

    if not success:
        raise RuntimeError("Failed to load data")

    print('Success')
    return batch_name