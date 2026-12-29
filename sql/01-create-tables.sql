-- FITTAU · יצירת הטבלאות לפי סכמה גרסה 2 (11 טבלאות)
-- מריצים את כל הקובץ: Ctrl+Shift+Enter. אפשר להריץ שוב, כי הוא מוחק ובונה מחדש.

CREATE SCHEMA IF NOT EXISTS fittau;
USE fittau;

-- מחיקה בסדר הפוך לסדר היצירה: ילדים לפני הורים
DROP TABLE IF EXISTS registration;
DROP TABLE IF EXISTS training;
DROP TABLE IF EXISTS purchase;
DROP TABLE IF EXISTS certification;
DROP TABLE IF EXISTS manager;
DROP TABLE IF EXISTS trainee;
DROP TABLE IF EXISTS calendar;
DROP TABLE IF EXISTS slot;
DROP TABLE IF EXISTS special_type;
DROP TABLE IF EXISTS coach;
DROP TABLE IF EXISTS plan;

-- ===== שכבה 1: טבלאות בלי FK =====

CREATE TABLE plan (
    plan_name        VARCHAR(30)   NOT NULL,
    price            DECIMAL(8,2)  NOT NULL,
    duration_months  TINYINT       NOT NULL,
    PRIMARY KEY (plan_name),
    CHECK (price > 0),
    CHECK (duration_months > 0)
);

CREATE TABLE coach (
    coach_id      CHAR(9)      NOT NULL,
    first_name    VARCHAR(30)  NOT NULL,
    last_name     VARCHAR(30)  NOT NULL,
    phone         VARCHAR(15)  NOT NULL,
    birth_date    DATE         NOT NULL,
    removal_date  DATE         NULL,          -- NULL = מאמן פעיל
    PRIMARY KEY (coach_id)
);

CREATE TABLE special_type (
    type_name         VARCHAR(50)   NOT NULL,
    price             DECIMAL(8,2)  NOT NULL,
    difficulty        TINYINT       NOT NULL,
    max_participants  TINYINT       NOT NULL,
    PRIMARY KEY (type_name),
    CHECK (price > 0),
    CHECK (difficulty BETWEEN 1 AND 5),
    CHECK (max_participants BETWEEN 1 AND 20)
);

CREATE TABLE slot (
    slot_day    TINYINT      NOT NULL,        -- 1 = ראשון ... 7 = שבת
    start_time  TIME         NOT NULL,
    slot_type   VARCHAR(10)  NOT NULL,
    PRIMARY KEY (slot_day, start_time),
    CHECK (slot_day BETWEEN 1 AND 7),
    CHECK (slot_type IN ('regular', 'special'))
);

CREATE TABLE calendar (
    cal_date  DATE     NOT NULL,
    week_day  TINYINT  NOT NULL,              -- 1 = ראשון ... 7 = שבת
    PRIMARY KEY (cal_date),
    CHECK (week_day BETWEEN 1 AND 7)
);

CREATE TABLE trainee (
    trainee_id         CHAR(9)       NOT NULL,
    first_name         VARCHAR(30)   NOT NULL,
    last_name          VARCHAR(30)   NOT NULL,
    phone              VARCHAR(15)   NOT NULL,
    birth_date         DATE          NOT NULL,
    email              VARCHAR(100)  NOT NULL,
    password           VARCHAR(255)  NOT NULL,
    registration_date  DATE          NOT NULL,
    signed_health      BOOLEAN       NOT NULL DEFAULT FALSE,
    approved           BOOLEAN       NOT NULL DEFAULT FALSE,
    city               VARCHAR(40)   NOT NULL,
    street             VARCHAR(60)   NOT NULL,
    house_number       VARCHAR(10)   NOT NULL,
    PRIMARY KEY (trainee_id),
    UNIQUE (email)
);

CREATE TABLE manager (
    manager_id  CHAR(9)       NOT NULL,
    first_name  VARCHAR(30)   NOT NULL,
    last_name   VARCHAR(30)   NOT NULL,
    phone       VARCHAR(15)   NOT NULL,
    birth_date  DATE          NOT NULL,
    email       VARCHAR(100)  NOT NULL,
    password    VARCHAR(255)  NOT NULL,
    PRIMARY KEY (manager_id),
    UNIQUE (email)
);

-- ===== שכבה 2: מפנות רק לשכבה 1 =====

CREATE TABLE certification (
    coach_id   CHAR(9)      NOT NULL,
    type_name  VARCHAR(50)  NOT NULL,
    PRIMARY KEY (coach_id, type_name),
    FOREIGN KEY (coach_id)  REFERENCES coach(coach_id),
    FOREIGN KEY (type_name) REFERENCES special_type(type_name)
);

CREATE TABLE purchase (
    trainee_id     CHAR(9)       NOT NULL,
    purchase_no    INT           NOT NULL,    -- רץ מחדש לכל מתאמן, ולכן בלי AUTO_INCREMENT
    purchase_time  DATETIME      NOT NULL,
    start_date     DATE          NOT NULL,
    amount_paid    DECIMAL(8,2)  NOT NULL,
    plan_name      VARCHAR(30)   NOT NULL,
    PRIMARY KEY (trainee_id, purchase_no),
    FOREIGN KEY (trainee_id) REFERENCES trainee(trainee_id),
    FOREIGN KEY (plan_name)  REFERENCES plan(plan_name),
    CHECK (amount_paid >= 0)
);

CREATE TABLE training (
    training_id    INT          NOT NULL AUTO_INCREMENT,
    training_date  DATE         NOT NULL,
    start_time     TIME         NOT NULL,
    type_name      VARCHAR(50)  NULL,         -- מלא רק באימון מיוחד
    coach_id       CHAR(9)      NOT NULL,     -- המאמן שמעביר
    manager_id     CHAR(9)      NOT NULL,     -- המנהל שקבע או החליף
    PRIMARY KEY (training_id),
    UNIQUE (training_date, start_time),
    FOREIGN KEY (training_date) REFERENCES calendar(cal_date),
    FOREIGN KEY (type_name)     REFERENCES special_type(type_name),
    FOREIGN KEY (coach_id)      REFERENCES coach(coach_id),
    FOREIGN KEY (manager_id)    REFERENCES manager(manager_id)
);

-- ===== שכבה 3 =====

CREATE TABLE registration (
    trainee_id    CHAR(9)       NOT NULL,
    training_id   INT           NOT NULL,
    is_cancelled  BOOLEAN       NOT NULL DEFAULT FALSE,
    amount_paid   DECIMAL(8,2)  NOT NULL DEFAULT 0,
    PRIMARY KEY (trainee_id, training_id),
    FOREIGN KEY (trainee_id)  REFERENCES trainee(trainee_id),
    FOREIGN KEY (training_id) REFERENCES training(training_id),
    CHECK (amount_paid >= 0)
);

-- בדיקה: צריך לראות 11 טבלאות
SHOW TABLES;
