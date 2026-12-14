import json
import random
import time
import uuid
from datetime import datetime, timezone

from kafka import KafkaProducer


KAFKA_BROKER = "kafka:9092"
TOPIC_NAME = "product_sales"
MESSAGES_COUNT = 10


PRODUCTS = [
    {
        "product_id": 101,
        "product_name": "Wireless Mouse",
        "category": "Electronics",
        "price": 29.99,
    },
    {
        "product_id": 102,
        "product_name": "Mechanical Keyboard",
        "category": "Electronics",
        "price": 79.99,
    },
    {
        "product_id": 103,
        "product_name": "USB-C Cable",
        "category": "Accessories",
        "price": 12.50,
    },
    {
        "product_id": 104,
        "product_name": "Laptop Stand",
        "category": "Accessories",
        "price": 45.00,
    },
    {
        "product_id": 105,
        "product_name": "Webcam",
        "category": "Electronics",
        "price": 59.99,
    },
]


COUNTRIES = [
    "Germany",
    "France",
    "Italy",
    "Spain",
    "Netherlands",
]


producer = KafkaProducer(
    bootstrap_servers=[KAFKA_BROKER],
    value_serializer=lambda value: json.dumps(value).encode("utf-8"),
)


def generate_sale():
    product = random.choice(PRODUCTS)

    return {
        "event_id": str(uuid.uuid4()),
        "event_time": datetime.now(timezone.utc).isoformat(),
        "product_id": product["product_id"],
        "product_name": product["product_name"],
        "category": product["category"],
        "price": product["price"],
        "quantity": random.randint(1, 5),
        "customer_id": random.randint(1000, 9999),
        "country": random.choice(COUNTRIES),
    }


def main():
    print(f"Generating {MESSAGES_COUNT} sales messages...")

    for _ in range(MESSAGES_COUNT):
        sale = generate_sale()

        producer.send(TOPIC_NAME, value=sale)

        print(f"Sent: {sale}")

        time.sleep(1)

    producer.flush()
    producer.close()

    print("Sales generation completed.")


if __name__ == "__main__":
    main()