-- FITTAU · חמשת הדוחות של חלק א׳ (בלי VIEW)
-- "אימון שהתקיים" = רגע ההתחלה שלו (תאריך + שעה) כבר עבר: TIMESTAMP(training_date, start_time) < NOW()
-- "הרשמה פעילות" = is_cancelled = FALSE
-- "אימון מיוחד" = type_name IS NOT NULL
USE fittau;

-- ===================== דוח 1: תפוסה לפי מועד קבוע =====================
SELECT s.slot_day AS slot_day,
       s.start_time AS start_time,
       s.slot_type AS slot_type,
       COUNT(DISTINCT t.training_id) AS trainings_held,
       ROUND(IFNULL(COUNT(r.trainee_id)
                    / COUNT(DISTINCT t.training_id), 0), 2) AS avg_participants
FROM slot s
LEFT JOIN calendar c      ON c.week_day = s.slot_day
LEFT JOIN training t      ON t.training_date = c.cal_date
                         AND t.start_time    = s.start_time
                         AND TIMESTAMP(t.training_date, t.start_time) < NOW()
LEFT JOIN registration r  ON r.training_id  = t.training_id
                         AND r.is_cancelled = FALSE
GROUP BY s.slot_day, s.start_time, s.slot_type
ORDER BY avg_participants DESC, trainings_held DESC;

-- ===================== דוח 2: העדפות מתאמנים לפי קבוצת גיל =====================
SELECT CASE
         WHEN TIMESTAMPDIFF(YEAR, tr.birth_date, CURDATE()) <= 25 THEN 'up to 25'
         WHEN TIMESTAMPDIFF(YEAR, tr.birth_date, CURDATE()) <= 35 THEN '26-35'
         WHEN TIMESTAMPDIFF(YEAR, tr.birth_date, CURDATE()) <= 45 THEN '36-45'
         WHEN TIMESTAMPDIFF(YEAR, tr.birth_date, CURDATE()) <= 55 THEN '46-55'
         ELSE '56+'
       END AS age_group,
       COUNT(DISTINCT r.trainee_id) AS distinct_trainees,
       COUNT(*) AS registrations,
       SUM(t.type_name IS NOT NULL) AS special_regs,
       SUM(t.start_time <  '12:00') AS morning_regs,
       SUM(t.start_time >= '12:00' AND t.start_time < '17:00') AS noon_regs,
       SUM(t.start_time >= '17:00') AS evening_regs,
       SUM(r.amount_paid) AS extra_payments
FROM registration r
JOIN trainee  tr ON tr.trainee_id = r.trainee_id
JOIN training t  ON t.training_id = r.training_id
WHERE r.is_cancelled = FALSE
  AND TIMESTAMP(t.training_date, t.start_time) < NOW()
GROUP BY age_group
ORDER BY MIN(TIMESTAMPDIFF(YEAR, tr.birth_date, CURDATE()));

-- ===================== דוח 3: פעילות מאמנים =====================
SELECT co.coach_id,
       CONCAT(co.first_name, ' ', co.last_name) AS coach_name,
       COUNT(DISTINCT CASE WHEN t.type_name IS NULL     THEN t.training_id END) AS regular_trainings,
       COUNT(CASE WHEN t.type_name IS NULL     THEN r.trainee_id END) AS regular_active_regs,
       COUNT(DISTINCT CASE WHEN t.type_name IS NOT NULL THEN t.training_id END) AS special_trainings,
       COUNT(CASE WHEN t.type_name IS NOT NULL THEN r.trainee_id END) AS special_active_regs,
       COUNT(DISTINCT t.training_id) AS total_trainings
FROM coach co
JOIN training t           ON t.coach_id = co.coach_id
                         AND TIMESTAMP(t.training_date, t.start_time) < NOW()
LEFT JOIN registration r  ON r.training_id  = t.training_id
                         AND r.is_cancelled = FALSE
GROUP BY co.coach_id, co.first_name, co.last_name
ORDER BY total_trainings DESC;

-- ===================== דוח 4: ניצול הזכאות לאימונים מיוחדים =====================
SELECT tr.trainee_id,
       CONCAT(tr.first_name, ' ', tr.last_name) AS trainee_name,
       DATE_FORMAT(t.training_date, '%Y-%m') AS training_month,
       SUM(r.is_cancelled = FALSE) AS active_special_regs,
       SUM(r.is_cancelled = FALSE AND r.amount_paid = 0) AS active_free_regs,
       SUM(r.amount_paid > 0) AS paid_regs_incl_cancelled,
       SUM(r.amount_paid) AS extra_paid
FROM registration r
JOIN trainee  tr ON tr.trainee_id = r.trainee_id
JOIN training t  ON t.training_id = r.training_id
WHERE t.type_name IS NOT NULL
GROUP BY tr.trainee_id, tr.first_name, tr.last_name, DATE_FORMAT(t.training_date, '%Y-%m')
ORDER BY training_month, extra_paid DESC, tr.trainee_id;

-- ===================== דוח 5: סיכום יומי =====================
SELECT t.training_date AS day,
       COUNT(DISTINCT t.training_id) AS trainings_held,
       COUNT(CASE WHEN r.is_cancelled = FALSE THEN 1 END) AS active_regs,
       COUNT(CASE WHEN r.is_cancelled = TRUE  THEN 1 END) AS cancelled_regs,
       IFNULL(SUM(r.amount_paid), 0) AS extra_payments
FROM training t
LEFT JOIN registration r ON r.training_id = t.training_id
WHERE TIMESTAMP(t.training_date, t.start_time) < NOW()
GROUP BY t.training_date
ORDER BY t.training_date DESC;
