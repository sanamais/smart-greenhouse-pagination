-- Потрібен MySQL 8.0.16+ (у старіших версіях CHECK не перевіряється)
CREATE DATABASE IF NOT EXISTS sensors_db CHARACTER SET utf8mb4;
USE sensors_db;

-- Вологість ґрунту, %
CREATE TABLE soil_data (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    date          DATE NOT NULL,
    time          TIME NOT NULL,
    soil_humidity DECIMAL(5,2) NOT NULL,
    CONSTRAINT chk_soil_humidity CHECK (soil_humidity BETWEEN 0 AND 100)
);

-- Вологість повітря, %
CREATE TABLE air_data (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    date         DATE NOT NULL,
    time         TIME NOT NULL,
    air_humidity DECIMAL(5,2) NOT NULL,
    CONSTRAINT chk_air_humidity CHECK (air_humidity BETWEEN 0 AND 100)
);

-- Температура, °C (може бути від'ємною, діапазон не обмежено)
CREATE TABLE temperature_data (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    date        DATE NOT NULL,
    time        TIME NOT NULL,
    temperature DECIMAL(5,2) NOT NULL
);

-- Освітленість, лк
CREATE TABLE light_data (
    id    INT AUTO_INCREMENT PRIMARY KEY,
    date  DATE NOT NULL,
    time  TIME NOT NULL,
    light DECIMAL(10,2) NOT NULL,
    CONSTRAINT chk_light CHECK (light >= 0)
);

-- Основна таблиця: створюється останньою, бо посилається на чотири попередні
CREATE TABLE main_data (
    common_id      INT AUTO_INCREMENT PRIMARY KEY,
    soil_id        INT NOT NULL,
    air_id         INT NOT NULL,
    temperature_id INT NOT NULL,
    light_id       INT NOT NULL,
    CONSTRAINT fk_main_soil        FOREIGN KEY (soil_id)        REFERENCES soil_data (id),
    CONSTRAINT fk_main_air         FOREIGN KEY (air_id)         REFERENCES air_data (id),
    CONSTRAINT fk_main_temperature FOREIGN KEY (temperature_id) REFERENCES temperature_data (id),
    CONSTRAINT fk_main_light       FOREIGN KEY (light_id)       REFERENCES light_data (id)
);
