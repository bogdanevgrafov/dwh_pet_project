import argparse
import json
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path
from time import sleep

from faker import Faker


CITIES = ["Москва", "Санкт-Петербург", "Казань", "Екатеринбург", "Сочи"]
DIRTY_CITIES = [
    " москва",
    "МОСКВА ",
    "г. Москва",
    "СПб",
    "санкт-петербург",
    "казань ",
]
LISTING_STATUSES = ["active", "paused", "rented", "archived"]
PAYMENT_STATUSES = ["pending", "paid", "overdue"]
PAYMENT_TYPES = ["rent", "deposit", "commission"]
TABLES = ["phones", "users", "apartments", "listing", "contracts", "payments", "reviews"]
BASE_DATE = date(2018, 1, 1)


def random_date(rng, first, last):
    return first + timedelta(days=rng.randint(0, (last - first).days))


def random_timestamp(rng, first, last):
    start = datetime.combine(first, time.min)
    end = datetime.combine(last, time.max.replace(microsecond=0))
    seconds = int((end - start).total_seconds())
    return (start + timedelta(seconds=rng.randint(0, seconds))).replace(microsecond=0)


def timestamp(value):
    return value.strftime("%Y-%m-%d %H:%M:%S")


def money(value):
    return round(value, 2)


def dirty_city(rng, city):
    if city not in ("Москва", "Санкт-Петербург", "Казань") or rng.random() >= 0.20:
        return city
    if city == "Москва":
        return rng.choice(DIRTY_CITIES[:3])
    if city == "Санкт-Петербург":
        return rng.choice(DIRTY_CITIES[3:5])
    if city == "Казань":
        return DIRTY_CITIES[5]
    return city


def dirty_status(rng, status):
    if rng.random() >= 0.08:
        return status
    variants = {
        "active": [" ACTIVE ", "Active"],
        "paused": [" paused", "PAUSED "],
        "rented": ["Rented", " rented "],
        "archived": ["ARCHIVED ", " archived"],
        "pending": ["Pending ", " PENDING"],
        "paid": [" PAID", "Paid"],
        "overdue": [" OVERDUE ", "Overdue"],
    }
    return rng.choice(variants[status])


def phone_number(rng):
    digits = str(rng.randint(9_000_000_000, 9_999_999_999))
    format_choice = rng.randrange(3)
    if format_choice == 0:
        return f"+7 ({digits[:3]}) {digits[3:6]}-{digits[6:8]}-{digits[8:]}"
    if format_choice == 1:
        return f"8{digits}"
    return f"7-{digits[:3]}-{digits[3:6]}-{digits[6:8]}-{digits[8:]}"


def price_range(city):
    return {
        "Москва": (80_000, 160_000),
        "Санкт-Петербург": (70_000, 150_000),
        "Казань": (32_000, 90_000),
        "Екатеринбург": (32_000, 85_000),
        "Сочи": (50_000, 125_000),
    }[city]


def make_users(rng, fake, count, today):
    users = []
    valid_user_ids = []
    bad_emails = [
        "ivanov.example.com",
        "petrov @example.com",
        "sidorov@example .com",
    ]

    for index in range(1, count + 1):
        created = random_timestamp(rng, BASE_DATE, datetime.combine(today, time.min))
        updated = random_timestamp(rng, created.date(), today)
        city = rng.choice(CITIES)
        full_name = fake.name()
        if rng.random() < 0.08:
            full_name = full_name.replace(" ", "   ", 1)
        address = f"{fake.street_address()}, {city}"
        if rng.random() < 0.06:
            address = f" {address} "
        user_id = None if index == count else index
        if user_id is not None:
            valid_user_ids.append(user_id)

        email = fake.email()
        if index in (4, 5, 6):
            email = bad_emails[index - 4]
        elif index == 7:
            email = None

        users.append(
            {
                "user_id": user_id,
                "full_name": full_name,
                "city": dirty_city(rng, city),
                "email": email,
                "birth_date": random_date(
                    rng, date(1940, 1, 1), date(2005, 12, 31)
                ).isoformat(),
                "registration_address": address,
                "created_at": timestamp(created),
                "updated_at": timestamp(max(created, updated)),
            }
        )
    return users, valid_user_ids


def make_phones(rng, user_ids):
    phones = []
    phone_id = 1
    users_with_extra_primary = set(rng.sample(user_ids, min(2, len(user_ids))))
    for user_id in user_ids:
        phones.append(
            {
                "phones_id": phone_id,
                "user_id": user_id,
                "phone": phone_number(rng),
                "is_primary": True,
            }
        )
        phone_id += 1
        if rng.random() < 0.3 or user_id in users_with_extra_primary:
            phones.append(
                {
                    "phones_id": phone_id,
                    "user_id": user_id,
                    "phone": phone_number(rng),
                    "is_primary": user_id in users_with_extra_primary,
                }
            )
            phone_id += 1
    return phones


def make_apartments(rng, fake, count, user_ids):
    apartments = []
    for apartment_id in range(1, count + 1):
        city = rng.choice(CITIES)
        rooms = rng.randint(1, 4)
        area_ranges = {
            1: (22, 44),
            2: (36, 65),
            3: (52, 85),
            4: (72, 115),
        }
        low, high = area_ranges[rooms]
        area = money(rng.uniform(low, high))
        if apartment_id == 1:
            rooms = 0
        elif apartment_id == 2:
            area = -10.50
        elif apartment_id == 3:
            area = None
        apartments.append(
            {
                "apartments_id": apartment_id,
                "city": dirty_city(rng, city),
                "address": f"{fake.street_address()}, {city}",
                "owner_id": rng.choice(
                    user_ids[: count // 2]
                    if apartment_id <= count // 2
                    else user_ids
                ),
                "rooms_count": rooms,
                "area": area,
            }
        )
    return apartments


def make_listings(rng, apartments, today):
    count = len(apartments)
    statuses = []
    for start in (0, count // 2):
        end = min(start + count // 2, count)
        if start == count // 2:
            end = count
        batch_size = end - start
        rented_count = batch_size // 2
        batch_statuses = ["rented"] * rented_count
        other_statuses = ["active", "paused", "archived"]
        batch_statuses.extend(
            other_statuses[index % len(other_statuses)]
            for index in range(batch_size - rented_count)
        )
        rng.shuffle(batch_statuses)
        statuses.extend(batch_statuses)

    for index in range(3):
        if statuses[index] != "active":
            active_index = statuses.index("active", index + 1, count // 2)
            statuses[index], statuses[active_index] = (
                statuses[active_index],
                statuses[index],
            )

    listings = []
    for listing_id, (apartment, status) in enumerate(
        zip(apartments, statuses), start=1
    ):
        city = apartment["city"]
        if city not in CITIES:
            city = {
                " москва": "Москва",
                "МОСКВА ": "Москва",
                "г. Москва": "Москва",
                "СПб": "Санкт-Петербург",
                "санкт-петербург": "Санкт-Петербург",
                "казань ": "Казань",
            }[city]
        low, high = price_range(city)
        created = random_timestamp(
            rng, BASE_DATE, datetime.combine(today, time.min) - timedelta(days=1)
        )
        updated = random_timestamp(rng, created.date(), today)
        closed = None
        if status in ("rented", "archived"):
            closed = timestamp(random_timestamp(rng, created.date(), today))
        listings.append(
            {
                "listing_id": listing_id,
                "apartments_id": apartment["apartments_id"],
                "status": dirty_status(rng, status),
                "deposit": money(rng.uniform(0.5, 2.0) * low),
                "monthly_price": money(rng.uniform(low, high)),
                "created_at": timestamp(created),
                "updated_at": timestamp(max(created, updated)),
                "closed_at": closed,
            }
        )
    return listings


def make_contracts(rng, listings, apartments, user_ids, today):
    contracts = []
    apartment_by_id = {row["apartments_id"]: row for row in apartments}

    for listing in listings:
        if listing["status"].strip().lower() != "rented":
            continue
        apartment = apartment_by_id[listing["apartments_id"]]
        city = apartment["city"]
        if city not in CITIES:
            city = {
                " москва": "Москва",
                "МОСКВА ": "Москва",
                "г. Москва": "Москва",
                "СПб": "Санкт-Петербург",
                "санкт-петербург": "Санкт-Петербург",
                "казань ": "Казань",
            }[city]
        rent = money(listing["monthly_price"] * (1 - rng.uniform(0, 0.05)))
        deposit = money(rent * rng.uniform(0.5, 2.0))
        available_renters = (
            user_ids[: len(listings) // 2]
            if listing["listing_id"] <= len(listings) // 2
            else user_ids
        )
        renter = rng.choice(available_renters)
        if renter == apartment["owner_id"]:
            renter = user_ids[(user_ids.index(renter) + 1) % len(user_ids)]

        old_start = random_date(
            rng, date(2018, 1, 1), min(date(2021, 1, 1), today - timedelta(days=900))
        )
        old_end = random_date(rng, old_start + timedelta(days=90), today - timedelta(days=400))
        old_status = rng.choice(["completed", "terminated"])
        first_contract = {
            "contract_id": len(contracts) + 1,
            "user_id": renter,
            "listing_id": listing["listing_id"],
            "monthly_rent": rent,
            "deposit": deposit,
            "start_date": old_start.isoformat(),
            "end_date": old_end.isoformat(),
            "status": old_status,
            "created_at": timestamp(datetime.combine(old_start, time.min)),
            "updated_at": timestamp(random_timestamp(rng, old_start, today)),
        }
        contracts.append(first_contract)

        current_start = max(old_end + timedelta(days=1), today - timedelta(days=365))
        if current_start >= today:
            current_start = today - timedelta(days=30)
        current_end = today + timedelta(days=rng.randint(90, 730))
        contracts.append(
            {
                "contract_id": len(contracts) + 1,
                "user_id": renter,
                "listing_id": listing["listing_id"],
                "monthly_rent": rent,
                "deposit": deposit,
                "start_date": current_start.isoformat(),
                "end_date": current_end.isoformat(),
                "status": "active",
                "created_at": timestamp(datetime.combine(current_start, time.min)),
                "updated_at": timestamp(random_timestamp(rng, current_start, today)),
            }
        )

    if contracts:
        contracts[0]["end_date"] = (
            date.fromisoformat(contracts[0]["start_date"]) - timedelta(days=1)
        ).isoformat()
    return contracts


def make_payments(rng, contracts, count, today):
    payments = []
    contract_by_id = {row["contract_id"]: row for row in contracts}
    type_counts = {
        "rent": int(count * 0.8),
        "deposit": int(count * 0.1),
        "commission": count - int(count * 0.8) - int(count * 0.1),
    }
    types = [
        payment_type
        for payment_type, quantity in type_counts.items()
        for _ in range(quantity)
    ]
    rng.shuffle(types)

    for payment_id, payment_type in enumerate(types, start=1):
        contract = contract_by_id[((payment_id - 1) % len(contracts)) + 1]
        if payment_type == "rent":
            amount = contract["monthly_rent"]
        elif payment_type == "deposit":
            amount = contract["deposit"]
        else:
            amount = money(contract["monthly_rent"] * rng.uniform(0.15, 0.25))

        if payment_id <= 4:
            status = "pending"
        elif payment_id <= 6:
            status = "paid"
        elif payment_id <= 8:
            status = "overdue"
        else:
            status = rng.choices(PAYMENT_STATUSES, weights=[15, 70, 15], k=1)[0]
        if status == "pending":
            due_date = today + timedelta(days=rng.randint(1, 45))
            paid_at = None
        elif status == "overdue":
            due_date = today - timedelta(days=rng.randint(1, 60))
            paid_at = None
        else:
            due_date = today - timedelta(days=rng.randint(1, 60))
            paid_at = timestamp(
                random_timestamp(rng, due_date, today)
            )

        billing_period = date(due_date.year, due_date.month, 1)
        created = datetime.combine(
            min(due_date, today) - timedelta(days=rng.randint(1, 30)), time.min
        )
        updated = random_timestamp(rng, created.date(), today)
        payments.append(
            {
                "payment_id": payment_id,
                "contract_id": contract["contract_id"],
                "amount": amount,
                "status": status if payment_id <= 4 else dirty_status(rng, status),
                "payment_type": payment_type,
                "billing_period": billing_period.isoformat(),
                "paid_at": paid_at,
                "due_date": due_date.isoformat(),
                "created_at": timestamp(created),
                "updated_at": timestamp(max(created, updated)),
            }
        )

    anomaly_candidates = [
        row for row in payments if row["payment_type"] == "rent"
    ]
    if len(anomaly_candidates) >= 2:
        anomaly_candidates[-2]["amount"] = 0
        anomaly_candidates[-1]["amount"] = -500.00
    return payments


def make_reviews(rng, fake, count, contracts, today):
    reviews = []
    for review_id in range(1, count + 1):
        review_contract = rng.choice(
            contracts[: len(contracts) // 2]
            if review_id <= count // 2
            else contracts
        )
        created = random_timestamp(rng, BASE_DATE, today)
        rating = rng.randint(1, 5)
        if review_id == 1:
            rating = 9
        elif review_id == 2:
            rating = 0
        comment = fake.text(max_nb_chars=180)
        if review_id % 11 == 0:
            comment = f" {comment} "
        reviews.append(
            {
                "review_id": review_id,
                "author_id": review_contract["user_id"],
                "contract_id": review_contract["contract_id"],
                "comment": comment,
                "rating": rating,
                "created_at": timestamp(created),
            }
        )
    return reviews


def split_rows(rows, midpoint):
    return rows[:midpoint], rows[midpoint : 2 * midpoint]


def write_json(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output:
        json.dump(rows, output, ensure_ascii=False, indent=2)
        output.write("\n")


def generate(output_dir, count, seed, batch_delay):
    if count < 20:
        raise ValueError("--rows-per-table must be at least 20")
    rng = random.Random(seed)
    fake = Faker("ru_RU")
    fake.seed_instance(seed)
    today = date.today()
    midpoint = count // 2

    users, user_ids = make_users(rng, fake, count, today)
    phones = make_phones(rng, user_ids)
    apartments = make_apartments(rng, fake, count, user_ids)
    listings = make_listings(rng, apartments, today)
    contracts = make_contracts(rng, listings, apartments, user_ids, today)
    payments = make_payments(rng, contracts, count, today)
    reviews = make_reviews(rng, fake, count, contracts, today)
    rows_by_table = {
        "phones": phones,
        "users": users,
        "apartments": apartments,
        "listing": listings,
        "contracts": contracts,
        "payments": payments,
        "reviews": reviews,
    }

    batches = {"batch_01": {}, "batch_02": {}}
    for table, rows in rows_by_table.items():
        first, second = split_rows(rows, midpoint)
        batches["batch_01"][table] = first
        batches["batch_02"][table] = second

    # Repeat two unchanged payment records in the first batch for deduplication tests.
    batches["batch_01"]["payments"].extend(
        [dict(row) for row in batches["batch_01"]["payments"][:2]]
    )

    # Emit later versions of four pending first-batch payments.
    pending = [
        row
        for row in batches["batch_01"]["payments"]
        if row["status"] == "pending"
    ][:4]
    if len(pending) < 4:
        raise RuntimeError("Could not find four clean pending payments in batch_01")
    now = datetime.now().replace(microsecond=0)
    for index, old_row in enumerate(pending, start=1):
        update = dict(old_row)
        update["status"] = "paid"
        update["paid_at"] = timestamp(now + timedelta(seconds=index))
        update["due_date"] = (today - timedelta(days=1)).isoformat()
        update["updated_at"] = timestamp(now + timedelta(minutes=index))
        batches["batch_02"]["payments"].append(update)

    # Emit newer versions of three active listings from the first batch.
    active = [
        row
        for row in batches["batch_01"]["listing"]
        if row["status"].strip().lower() == "active"
    ][:3]
    if len(active) < 3:
        raise RuntimeError("Could not find three active listings in batch_01")
    for index, old_row in enumerate(active, start=1):
        update = dict(old_row)
        update["status"] = "paused"
        update["monthly_price"] = money(old_row["monthly_price"] * 0.97)
        update["updated_at"] = timestamp(now + timedelta(minutes=10 + index))
        batches["batch_02"]["listing"].append(update)

    # Two orphan records are intentional and are isolated to the second batch.
    for index, missing_contract_id in enumerate((999_998, 999_999), start=1):
        orphan = dict(batches["batch_02"]["payments"][index - 1])
        orphan["payment_id"] = count + index
        orphan["contract_id"] = missing_contract_id
        orphan["status"] = "overdue"
        orphan["paid_at"] = None
        orphan["due_date"] = (today - timedelta(days=index)).isoformat()
        orphan["amount"] = 1000.00
        batches["batch_02"]["payments"].append(orphan)

    for batch_index, (batch_name, tables) in enumerate(batches.items(), start=1):
        batch_dir = output_dir / batch_name
        batch_dir.mkdir(parents=True, exist_ok=True)
        ready_flag = output_dir / "ready.flag"
        ready_flag.unlink(missing_ok=True)
        for table, rows in tables.items():
            write_json(batch_dir / f"{table}.json", rows)
        ready_flag.touch()

        if batch_index == 1 and batch_delay > 0:
            print(f"Waiting {batch_delay} seconds before exporting batch_02")
            sleep(batch_delay)
    return {name: {table: len(rows) for table, rows in tables.items()} for name, tables in batches.items()}


def main():
    parser = argparse.ArgumentParser(
        description="Generate linked rental-platform JSON batches for raw tables."
    )
    parser.add_argument(
        "--rows-per-table",
        type=int,
        default=100_000,
        help="Target records per table across both batches (default: 100000, about 50000 per batch).",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--batch-delay", type=int, default=40,
                        help="Seconds to wait between batch exports (default: 40).")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data" / "incoming",
    )
    args = parser.parse_args()
    counts = generate(args.output_dir, args.rows_per_table, args.seed, 90)
    print(f"JSON batches written to: {args.output_dir.resolve()}")
    for batch_name, tables in counts.items():
        print(f"{batch_name}: " + ", ".join(f"{key}={value}" for key, value in tables.items()))


if __name__ == "__main__":
    main()
