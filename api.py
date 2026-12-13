from flask import Flask, jsonify, request
from flasgger import Swagger
import mysql.connector

app = Flask(__name__)
app.json.ensure_ascii = False  # українські символи без \u-кодів

# Swagger UI буде доступний за адресою http://127.0.0.1:5000/apidocs/
app.config["SWAGGER"] = {"title": "Sensors API", "uiversion": 3}
Swagger(app)

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "root",
    "database": "sensors_db",
}

# Об'єднує показники з чотирьох таблиць через main_data
BASE_QUERY = """
    SELECT m.common_id, s.date, s.time, s.soil_humidity, a.air_humidity, t.temperature, l.light
    FROM main_data m
    JOIN soil_data s        ON m.soil_id = s.id
    JOIN air_data a         ON m.air_id = a.id
    JOIN temperature_data t ON m.temperature_id = t.id
    JOIN light_data l       ON m.light_id = l.id
"""

# Поля, які мають бути в тілі POST і PUT запитів
FIELDS = ["date", "time", "soil_humidity", "air_humidity", "temperature", "light"]


def format_time(value):
    # MySQL TIME приходить як timedelta: 9:05:00 → "09:05:00"
    seconds = int(value.total_seconds())
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def to_json_row(row):
    # DATE, TIME і DECIMAL переводимо в рядок і число, бо JSON їх напряму не підтримує
    return {
        "id": row["common_id"],
        "date": str(row["date"]),
        "time": format_time(row["time"]),
        "soil_humidity": float(row["soil_humidity"]),
        "air_humidity": float(row["air_humidity"]),
        "temperature": float(row["temperature"]),
        "light": float(row["light"]),
    }


def find_measurement(cur, common_id):
    cur.execute(BASE_QUERY + " WHERE m.common_id = %s", (common_id,))
    return cur.fetchone()


def read_body():
    # Повертає (дані, помилка): перевіряємо, що прийшов JSON з усіма полями
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, "Тіло запиту має бути JSON-об'єктом"
    missing = [f for f in FIELDS if f not in data]
    if missing:
        return None, "Бракує полів: " + ", ".join(missing)
    return data, None


@app.route("/api/measurements", methods=["GET"])
def get_measurements():
    """Список вимірів із пагінацією та фільтром за датою
    ---
    tags:
      - Measurements
    parameters:
      - name: page
        in: query
        type: integer
        default: 1
        description: Номер сторінки
      - name: per_page
        in: query
        type: integer
        default: 20
        description: Кількість записів на сторінці (1–100)
      - name: date_from
        in: query
        type: string
        format: date
        description: Початкова дата (РРРР-ММ-ДД)
      - name: date_to
        in: query
        type: string
        format: date
        description: Кінцева дата (РРРР-ММ-ДД)
    responses:
      200:
        description: Сторінка вимірів і дані для пагінації
    """
    # Пагінація: ?page=1&per_page=20
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 20, type=int), 1), 100)

    # Фільтр за датою: ?date_from=2026-11-12&date_to=2026-11-13
    where, params = [], []
    if request.args.get("date_from"):
        where.append("s.date >= %s")
        params.append(request.args["date_from"])
    if request.args.get("date_to"):
        where.append("s.date <= %s")
        params.append(request.args["date_to"])
    where_sql = " WHERE " + " AND ".join(where) if where else ""

    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)

    # Загальна кількість записів для розрахунку кількості сторінок
    cur.execute("SELECT COUNT(*) AS total FROM main_data m JOIN soil_data s ON m.soil_id = s.id" + where_sql, params)
    total = cur.fetchone()["total"]

    # З бази беремо лише одну сторінку (LIMIT і OFFSET)
    cur.execute(BASE_QUERY + where_sql + " ORDER BY m.common_id LIMIT %s OFFSET %s",
                params + [per_page, (page - 1) * per_page])
    rows = cur.fetchall()
    cur.close()
    conn.close()

    return jsonify({
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": (total + per_page - 1) // per_page,
        "data": [to_json_row(r) for r in rows],
    })


@app.route("/api/measurements/<int:common_id>", methods=["GET"])
def get_measurement(common_id):
    """Один вимір за id
    ---
    tags:
      - Measurements
    parameters:
      - name: common_id
        in: path
        type: integer
        required: true
        description: id запису в main_data
    responses:
      200:
        description: Знайдений вимір
      404:
        description: Запис не знайдено
    """
    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)
    row = find_measurement(cur, common_id)
    cur.close()
    conn.close()
    if row is None:
        return jsonify({"error": "Запис не знайдено"}), 404
    return jsonify(to_json_row(row))


@app.route("/api/measurements", methods=["POST"])
def create_measurement():
    """Додати новий вимір
    ---
    tags:
      - Measurements
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required: [date, time, soil_humidity, air_humidity, temperature, light]
          properties:
            date:
              type: string
              example: "2026-11-20"
            time:
              type: string
              example: "12:00:00"
            soil_humidity:
              type: number
              example: 55.5
              description: Вологість ґрунту, % (0–100)
            air_humidity:
              type: number
              example: 65.0
              description: Вологість повітря, % (0–100)
            temperature:
              type: number
              example: 24.3
              description: Температура, °C
            light:
              type: number
              example: 450.0
              description: Освітленість, лк (≥ 0)
    responses:
      201:
        description: Вимір створено
      400:
        description: Неправильні дані (бракує полів або значення поза межами)
    """
    data, error = read_body()
    if error:
        return jsonify({"error": error}), 400

    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        d, t = data["date"], data["time"]

        # 1–4. Записуємо показник у кожну таблицю датчиків
        cur.execute("INSERT INTO soil_data (date, time, soil_humidity) VALUES (%s, %s, %s)",
                    (d, t, data["soil_humidity"]))
        soil_id = cur.lastrowid
        cur.execute("INSERT INTO air_data (date, time, air_humidity) VALUES (%s, %s, %s)",
                    (d, t, data["air_humidity"]))
        air_id = cur.lastrowid
        cur.execute("INSERT INTO temperature_data (date, time, temperature) VALUES (%s, %s, %s)",
                    (d, t, data["temperature"]))
        temperature_id = cur.lastrowid
        cur.execute("INSERT INTO light_data (date, time, light) VALUES (%s, %s, %s)",
                    (d, t, data["light"]))
        light_id = cur.lastrowid

        # 5. Зв'язуємо їх в основній таблиці
        cur.execute("INSERT INTO main_data (soil_id, air_id, temperature_id, light_id) VALUES (%s, %s, %s, %s)",
                    (soil_id, air_id, temperature_id, light_id))
        new_id = cur.lastrowid
        conn.commit()

        row = find_measurement(cur, new_id)
        return jsonify(to_json_row(row)), 201
    except mysql.connector.Error as e:
        conn.rollback()  # помилка (наприклад, CHECK) — нічого не зберігаємо
        return jsonify({"error": e.msg}), 400
    finally:
        cur.close()
        conn.close()


@app.route("/api/measurements/<int:common_id>", methods=["PUT"])
def update_measurement(common_id):
    """Змінити наявний вимір
    ---
    tags:
      - Measurements
    parameters:
      - name: common_id
        in: path
        type: integer
        required: true
        description: id запису в main_data
      - name: body
        in: body
        required: true
        schema:
          type: object
          required: [date, time, soil_humidity, air_humidity, temperature, light]
          properties:
            date:
              type: string
              example: "2026-11-20"
            time:
              type: string
              example: "12:00:00"
            soil_humidity:
              type: number
              example: 55.5
              description: Вологість ґрунту, % (0–100)
            air_humidity:
              type: number
              example: 65.0
              description: Вологість повітря, % (0–100)
            temperature:
              type: number
              example: 24.3
              description: Температура, °C
            light:
              type: number
              example: 450.0
              description: Освітленість, лк (≥ 0)
    responses:
      200:
        description: Вимір оновлено
      400:
        description: Неправильні дані
      404:
        description: Запис не знайдено
    """
    data, error = read_body()
    if error:
        return jsonify({"error": error}), 400

    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)
    try:
        # Знаходимо id записів у таблицях датчиків
        cur.execute("SELECT soil_id, air_id, temperature_id, light_id FROM main_data WHERE common_id = %s",
                    (common_id,))
        ids = cur.fetchone()
        if ids is None:
            return jsonify({"error": "Запис не знайдено"}), 404

        # Транзакція вже відкрита попереднім SELECT (autocommit вимкнено),
        # тому зміни збережуться лише після commit()
        d, t = data["date"], data["time"]
        cur.execute("UPDATE soil_data SET date = %s, time = %s, soil_humidity = %s WHERE id = %s",
                    (d, t, data["soil_humidity"], ids["soil_id"]))
        cur.execute("UPDATE air_data SET date = %s, time = %s, air_humidity = %s WHERE id = %s",
                    (d, t, data["air_humidity"], ids["air_id"]))
        cur.execute("UPDATE temperature_data SET date = %s, time = %s, temperature = %s WHERE id = %s",
                    (d, t, data["temperature"], ids["temperature_id"]))
        cur.execute("UPDATE light_data SET date = %s, time = %s, light = %s WHERE id = %s",
                    (d, t, data["light"], ids["light_id"]))
        conn.commit()

        return jsonify(to_json_row(find_measurement(cur, common_id)))
    except mysql.connector.Error as e:
        conn.rollback()
        return jsonify({"error": e.msg}), 400
    finally:
        cur.close()
        conn.close()


@app.route("/api/measurements/<int:common_id>", methods=["DELETE"])
def delete_measurement(common_id):
    """Видалити вимір
    ---
    tags:
      - Measurements
    parameters:
      - name: common_id
        in: path
        type: integer
        required: true
        description: id запису в main_data
    responses:
      200:
        description: Вимір видалено
      404:
        description: Запис не знайдено
    """
    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT soil_id, air_id, temperature_id, light_id FROM main_data WHERE common_id = %s",
                    (common_id,))
        ids = cur.fetchone()
        if ids is None:
            return jsonify({"error": "Запис не знайдено"}), 404

        # Транзакція вже відкрита попереднім SELECT (autocommit вимкнено),
        # тому зміни збережуться лише після commit()
        # Спочатку main_data, бо вона посилається на таблиці датчиків (зовнішні ключі)
        cur.execute("DELETE FROM main_data WHERE common_id = %s", (common_id,))
        cur.execute("DELETE FROM soil_data WHERE id = %s", (ids["soil_id"],))
        cur.execute("DELETE FROM air_data WHERE id = %s", (ids["air_id"],))
        cur.execute("DELETE FROM temperature_data WHERE id = %s", (ids["temperature_id"],))
        cur.execute("DELETE FROM light_data WHERE id = %s", (ids["light_id"],))
        conn.commit()

        return jsonify({"message": f"Запис {common_id} видалено"})
    except mysql.connector.Error as e:
        conn.rollback()
        return jsonify({"error": e.msg}), 400
    finally:
        cur.close()
        conn.close()


# Дозволені показники для графіків: назва в запиті → (таблиця, стовпець)
METRICS = {
    "soil_humidity": ("soil_data", "soil_humidity"),
    "air_humidity": ("air_data", "air_humidity"),
    "temperature": ("temperature_data", "temperature"),
    "light": ("light_data", "light"),
}

# Як групувати точки графіка: кожен вимір, середнє за годину або за день
# (формат передаємо параметром, щоб символ % не плутався з параметрами запиту)
GROUPS = {
    "raw": "%Y-%m-%d %H:%i",
    "hour": "%Y-%m-%d %H:00",
    "day": "%Y-%m-%d",
}


@app.route("/api/chart", methods=["GET"])
def get_chart():
    """Дані для графіка одного показника з фільтром за періодом
    ---
    tags:
      - Charts
    parameters:
      - name: metric
        in: query
        type: string
        required: true
        enum: [soil_humidity, air_humidity, temperature, light]
        description: Показник
      - name: date_from
        in: query
        type: string
        description: Початок періоду (РРРР-ММ-ДД або РРРР-ММ-ДДTГГ:ХХ)
      - name: date_to
        in: query
        type: string
        description: Кінець періоду (РРРР-ММ-ДД або РРРР-ММ-ДДTГГ:ХХ)
      - name: group
        in: query
        type: string
        enum: [raw, hour, day]
        default: raw
        description: raw — кожен вимір, hour — середнє за годину, day — середнє за день
    responses:
      200:
        description: Точки графіка і статистика (мінімум, максимум, середнє)
      400:
        description: Невідомий показник або спосіб групування
    """
    metric = request.args.get("metric")
    group = request.args.get("group", "raw")
    if metric not in METRICS or group not in GROUPS:
        return jsonify({"error": "Невідомий показник або спосіб групування"}), 400
    table, column = METRICS[metric]  # назви беремо лише зі словника, не із запиту

    # Фільтр за періодом; дата без часу означає початок або кінець дня
    where, params = [], []
    date_from = request.args.get("date_from", "").replace("T", " ")
    date_to = request.args.get("date_to", "").replace("T", " ")
    if date_from:
        where.append("TIMESTAMP(date, time) >= %s")
        params.append(date_from)
    if date_to:
        where.append("TIMESTAMP(date, time) <= %s")
        params.append(date_to if " " in date_to else date_to + " 23:59:59")
    where_sql = " WHERE " + " AND ".join(where) if where else ""

    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)

    # Точки графіка: групування й усереднення виконує сервер БД
    cur.execute(f"SELECT DATE_FORMAT(TIMESTAMP(date, time), %s) AS label, ROUND(AVG({column}), 2) AS value "
                f"FROM {table}{where_sql} GROUP BY label ORDER BY label", [GROUPS[group]] + params)
    points = cur.fetchall()

    # Статистика за весь вибраний період
    cur.execute(f"SELECT COUNT(*) AS count, MIN({column}) AS min, MAX({column}) AS max, "
                f"ROUND(AVG({column}), 2) AS avg, "
                f"MIN(TIMESTAMP(date, time)) AS first, MAX(TIMESTAMP(date, time)) AS last "
                f"FROM {table}{where_sql}", params)
    stats = cur.fetchone()
    cur.close()
    conn.close()

    def num(v):
        return None if v is None else float(v)

    return jsonify({
        "metric": metric,
        "group": group,
        "labels": [p["label"] for p in points],
        "values": [float(p["value"]) for p in points],
        "stats": {
            "count": stats["count"],
            "min": num(stats["min"]),
            "max": num(stats["max"]),
            "avg": num(stats["avg"]),
            "first": stats["first"].strftime("%Y-%m-%dT%H:%M") if stats["first"] else None,
            "last": stats["last"].strftime("%Y-%m-%dT%H:%M") if stats["last"] else None,
        },
    })


# Фронтенд: сторінка з графіками за адресою http://127.0.0.1:5000/
@app.route("/")
def index():
    return app.send_static_file("index.html")


if __name__ == "__main__":
    app.run(debug=True)