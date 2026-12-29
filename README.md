# FITTAU

מערכת ניהול לסטודיו כושר, פרויקט גמר בקורס בסיסי נתונים ומערכות מידע.
נבנתה ב־Python עם Flask מול בסיס נתונים MySQL.

## מבנה הפרויקט

```
app.py               all Flask routes, grouped by user type
db.py                the only file that talks to MySQL (query_all / query_one / execute)
templates/           Jinja HTML pages, all extend base.html (Bootstrap 5)
static/              CSS and logo
scripts/             one-time helpers (demo passwords)
ROADMAP.md           requirements -> routes -> SQL, step by step
```

## הרצה מקומית (Windows)

1. ב־MySQL Workbench מריצים את 01-create-tables.sql ואחריו את 03-seed-data.sql.
2. בתיקיית הפרויקט, בטרמינל של סביבת ה־conda של הקורס:
   ```
   conda activate InformationSystem
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. פותחים את הקובץ .env וכותבים בו את הסיסמה של MySQL, מפתח אקראי ב־SECRET_KEY, וסיסמה למשתמשי הדמו ב־DEMO_PASSWORD.
4. פעם אחת בלבד, כדי שהסיסמאות של משתמשי הדמו יעבדו:
   ```
   python scripts/set_demo_passwords.py
   ```
5. מריצים את `python app.py` ופותחים בדפדפן את http://127.0.0.1:5000

## חשבונות לבדיקה

הסיסמה היא הערך שנכתב ב־DEMO_PASSWORD. הסיסמה לאתר החי נמסרת רק בקובץ ההגשה.

| תפקיד | אימייל |
|---|---|
| מנהל | rina@fittau.co.il |
| מנוי 1 | trainee01@mail.com |
| מנוי 2 | trainee02@mail.com |
