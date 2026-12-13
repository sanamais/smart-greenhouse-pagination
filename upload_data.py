import csv
import mysql.connector
from pathlib import Path

# Папка з CSV-файлами датчиків
DATA_DIR = Path(__file__).parent / "sensor_test_data"


# Читання CSV-файлу в список словників
def read_csv(filename):
    with open(DATA_DIR / filename, "r", newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


soil_rows = read_csv("soil_data.csv")
air_rows = read_csv("air_data.csv")
temperature_rows = read_csv("temperature_data.csv")
light_rows = read_csv("light_data.csv")


# Дата + час — ключ, за яким зіставляються виміри різних датчиків
def make_key(row):
    return (row["date"].strip(), row["time"].strip())


datasets = [soil_rows, air_rows, temperature_rows, light_rows]

# Перевірка: у кожному файлі час вимірів не повторюється
for dataset in datasets:
    keys = [make_key(row) for row in dataset]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate timestamps found in a CSV file.")

# Перевірка: усі чотири файли містять однакові моменти часу
timestamp_sets = [{make_key(row) for row in dataset} for dataset in datasets]
if not all(s == timestamp_sets[0] for s in timestamp_sets):
    raise ValueError("The four CSV files do not have matching timestamps.")

print(f"Validated {len(soil_rows)} matching records.")

# Підключення до MySQL у Docker
conn = mysql.connector.connect(
    host="127.0.0.1",
    port=3306,
    user="root",
    password="root",
    database="sensors_db"
)
cursor = conn.cursor()

try:
    conn.start_transaction()

    # id кожного вставленого запису за його датою й часом
    soil_ids, air_ids, temperature_ids, light_ids = {}, {}, {}, {}

    # 1. Вологість ґрунту, %
    for row in soil_rows:
        cursor.execute(
            "INSERT INTO soil_data (`date`, `time`, soil_humidity) VALUES (%s, %s, %s)",
            (row["date"], row["time"], row["soil_humidity"])
        )
        soil_ids[make_key(row)] = cursor.lastrowid

    # 2. Вологість повітря, %
    for row in air_rows:
        cursor.execute(
            "INSERT INTO air_data (`date`, `time`, air_humidity) VALUES (%s, %s, %s)",
            (row["date"], row["time"], row["air_humidity"])
        )
        air_ids[make_key(row)] = cursor.lastrowid

    # 3. Температура, °C
    for row in temperature_rows:
        cursor.execute(
            "INSERT INTO temperature_data (`date`, `time`, temperature) VALUES (%s, %s, %s)",
            (row["date"], row["time"], row["temperature"])
        )
        temperature_ids[make_key(row)] = cursor.lastrowid

    # 4. Освітленість, лк (у CSV стовпець light_intensity, у базі — light)
    for row in light_rows:
        cursor.execute(
            "INSERT INTO light_data (`date`, `time`, light) VALUES (%s, %s, %s)",
            (row["date"], row["time"], row["light_intensity"])
        )
        light_ids[make_key(row)] = cursor.lastrowid

    # 5. Зв'язуємо чотири виміри одного моменту в main_data
    for key in soil_ids:
        cursor.execute(
            "INSERT INTO main_data (soil_id, air_id, temperature_id, light_id) VALUES (%s, %s, %s, %s)",
            (soil_ids[key], air_ids[key], temperature_ids[key], light_ids[key])
        )

    conn.commit()
    print("Successfully uploaded all data!")
    print(f"Main records: {len(soil_ids)}")

except Exception as error:
    conn.rollback()  # помилка — у базу не записується нічого
    print("Upload failed. Transaction rolled back.")
    print("Error:", error)

finally:
    cursor.close()
    conn.close()