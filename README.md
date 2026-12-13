# 🌱 Серверна пагінація та фільтрація даних «розумної теплиці»

> *REST API на Flask з серверною пагінацією, фільтрацією за датою та вебінтерфейсом з графіками для даних датчиків теплиці (MySQL у Docker).*

---

## 👤 Автор

- **ПІБ**: Майстришин Оксана
- **Група**: ФеІ-23
- **Керівник**: Мисюк Роман, доцент
- **Дата виконання**: 13.12.2026

---

## 📌 Загальна інформація

- **Тип проєкту**: курсова робота (REST API + вебінтерфейс)
- **Мова програмування**: Python 3.14, JavaScript
- **СУБД**: MySQL 8.4 (у контейнері Docker)
- **Фреймворки / Бібліотеки**: Flask, Flasgger (Swagger UI), mysql-connector-python, Chart.js

---

## 🧠 Опис функціоналу

- 🗄️ Реляційна БД `sensors_db`: 4 таблиці показників датчиків і основна таблиця `main_data` із зовнішніми ключами
- ✅ Перевірка діапазонів значень на рівні БД (`CHECK`)
- 📥 Завантаження даних із CSV-файлів з перевіркою узгодженості, в одній транзакції
- 📄 Серверна пагінація (`LIMIT` / `OFFSET`), розмір сторінки до 100 записів
- 🔎 Фільтрація вимірів за періодом (`date_from`, `date_to`)
- ✏️ Створення, зміна та видалення вимірів (POST, PUT, DELETE)
- 📚 Інтерактивна документація API у Swagger UI
- 📊 Вебінтерфейс з графіками вибраного показника, усереднення за годину або день виконує MySQL

---

## 🧱 Опис основних файлів

| Файл / папка | Призначення |
|--------------|-------------|
| `api.py` | REST API на Flask з документацією Swagger |
| `upload_data.py` | Перевірка та завантаження CSV-файлів у базу даних |
| `static/index.html` | Вебінтерфейс з графіками (Chart.js) |
| `sql/create_db.sql` | SQL-скрипт створення бази даних і таблиць |
| `sensor_test_data/` | CSV-файли з показниками датчиків |
| `screenshots/` | Скриншоти роботи системи |
| `requirements.txt` | Залежності Python |

---

## ▶️ Як запустити проєкт "з нуля"

### 1. Встановлення інструментів

- Python 3.10+ (розроблено на 3.14)
- Docker Desktop
- Git

### 2. Клонування репозиторію

```bash
git clone https://github.com/sanamais/smart-greenhouse-pagination.git
cd smart-greenhouse-pagination
```

### 3. Віртуальне середовище та залежності

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Запуск MySQL у Docker

```bash
docker run --name sensors-mysql -e MYSQL_ROOT_PASSWORD=root -p 3306:3306 -v sensors_data:/var/lib/mysql -d mysql:8.4
```

Наступного разу достатньо `docker start sensors-mysql`. Зачекайте 15–20 секунд, поки MySQL запуститься.

### 5. Створення бази даних

PowerShell:

```powershell
Get-Content sql/create_db.sql | docker exec -i sensors-mysql mysql -uroot -proot
```

Git Bash / Linux / macOS:

```bash
docker exec -i sensors-mysql mysql -uroot -proot < sql/create_db.sql
```

### 6. Завантаження даних із CSV

```bash
python upload_data.py
```

Скрипт перевіряє файли з `sensor_test_data/` і завантажує 1000 вимірів в одній транзакції.

> Скрипт не очищає таблиці. Не запускайте його повторно на заповненій базі, інакше дані задублюються. Щоб завантажити заново, спершу видаліть контейнер разом з томом (`docker rm -f sensors-mysql` і `docker volume rm sensors_data`) і повторіть кроки 4–6.

### 7. Запуск API

```bash
python api.py
```

- Вебінтерфейс з графіками: http://127.0.0.1:5000/
- Документація Swagger UI: http://127.0.0.1:5000/apidocs/

> > Параметри підключення до БД (хост, порт, користувач, пароль `root`, база `sensors_db`) задані в `DB_CONFIG` у файлі `api.py` та у виклику `mysql.connector.connect(...)` у `upload_data.py`. Пароль `root` навчальний.

---

## 🔌 API приклади

| Метод | Адреса | Призначення |
|-------|--------|-------------|
| GET | `/api/measurements` | список вимірів із пагінацією та фільтром за датою |
| GET | `/api/measurements/{id}` | один вимір за ідентифікатором |
| POST | `/api/measurements` | створення нового виміру |
| PUT | `/api/measurements/{id}` | зміна наявного виміру |
| DELETE | `/api/measurements/{id}` | видалення виміру |
| GET | `/api/chart` | дані для графіка одного показника з групуванням |

### 📋 Список вимірів з пагінацією і фільтром

**GET /api/measurements?page=2&per_page=10&date_from=2026-11-13&date_to=2026-11-13**

Параметри: `page` (номер сторінки), `per_page` (1–100), `date_from`, `date_to`.

**Response:**

```json
{
  "page": 2,
  "per_page": 10,
  "total": 1000,
  "pages": 100,
  "data": [
    {
      "id": 11,
      "date": "2026-11-12",
      "time": "10:50:00",
      "soil_humidity": 35.3,
      "air_humidity": 73.08,
      "temperature": 27.39,
      "light": 236.08
    }
  ]
}
```

### ➕ Створення виміру

**POST /api/measurements**

```json
{
  "date": "2026-11-20",
  "time": "12:00:00",
  "soil_humidity": 50.0,
  "air_humidity": 60.0,
  "temperature": 25.0,
  "light": 400.0
}
```

Відповідь: `201 Created`. Некоректні дані (наприклад, вологість 150 %) повертають `400` і запис не створюється.

### 🗑️ Видалення

**DELETE /api/measurements/{id}**

Відповідь: `200`, а для неіснуючого запису `404`.

### 📊 Дані для графіка

**GET /api/chart?metric=temperature&group=hour**

- `metric`: `soil_humidity`, `air_humidity`, `temperature`, `light`
- `group`: `raw` (кожен вимір), `hour` (середнє за годину), `day` (середнє за день)
- `date_from`, `date_to`: межі періоду (необов'язково)

---

## 🖱️ Інструкція для користувача

1. Відкрийте http://127.0.0.1:5000/
2. Оберіть показник (вологість ґрунту, вологість повітря, температура, освітленість)
3. Задайте період або натисніть «Остання доба»
4. Оберіть режим: кожен вимір, середнє за годину або середнє за день
5. Під графіком відображаються мінімум, максимум і середнє значення

Для перевірки запитів API відкрийте Swagger UI (`/apidocs/`), оберіть запит, натисніть **Try it out**, введіть параметри та **Execute**.

---

## 📷 Приклади / скриншоти

![Swagger UI](screenshots/swagger.png)

![Графік температури](screenshots/chart-temperature.png)

![Схема бази даних](screenshots/db-schema.png)


---

## 🧪 Проблеми і рішення

| Проблема | Рішення |
|----------|---------|
| `Can't connect to MySQL server` | Перевірити, що контейнер запущений (`docker ps`), і зачекати 15–20 секунд після старту |
| `Unknown database 'sensors_db'` | Виконати крок 5 (створення бази даних) |
| Порт 3306 зайнятий | Зупинити локальний MySQL або змінити порт у `docker run`, у `DB_CONFIG` (`api.py`) та в `upload_data.py` |
| Порожній графік / `total: 0` | Виконати `python upload_data.py` |
| `winpty` не знайдено | Команду `winpty` потрібно використовувати лише в Git Bash на Windows |

---

## 🧾 Використані джерела / література

- [MySQL 8.4 Reference Manual](https://dev.mysql.com/doc/refman/8.4/en/)
- [Flask Documentation](https://flask.palletsprojects.com/)
- [Flasgger](https://github.com/flasgger/flasgger)
- [Docker Hub: mysql](https://hub.docker.com/_/mysql)
- [Chart.js Documentation](https://www.chartjs.org/docs/latest/)
