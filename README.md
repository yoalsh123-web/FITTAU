# FITTAU

מערכת ניהול לסטודיו כושר, פרויקט גמר בקורס בסיסי נתונים ומערכות מידע.
נבנתה ב־Python עם Flask מול בסיס נתונים MySQL.

## מבנה הפרויקט

```
app.py               entry point, registers blueprints
db.py                the only place that talks to MySQL (query_all / query_one / execute)
blueprints/
  auth.py            login, logout, register
  trainee.py         trainee interface
  manager.py         manager interface and reports
templates/           Jinja HTML pages (Bootstrap 5 RTL)
static/              CSS and logo
scripts/             one-time helpers (demo passwords)
ROADMAP.md           requirements -> pages -> SQL, step by step
```

## הרצה מקומית (Windows)

1. ב־MySQL Workbench מריצים את 01-create-tables.sql ואחריו את 03-seed-data.sql.
2. בתיקיית הפרויקט, בטרמינל:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. פותחים את הקובץ .env וכותבים בו את הסיסמה של MySQL.
4. פעם אחת בלבד, כדי שהסיסמאות של משתמשי הדמו יעבדו:
   ```
   python scripts/set_demo_passwords.py
   ```
5. מריצים את `python app.py` ופותחים בדפדפן את http://127.0.0.1:5000

## חשבונות לבדיקה

הסיסמה לכל המשתמשים היא `Fittau123!`

| תפקיד | אימייל |
|---|---|
| מנהל | rina@fittau.co.il |
| מנוי 1 | trainee01@mail.com |
| מנוי 2 | trainee02@mail.com |
