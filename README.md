# FITTAU

מערכת ניהול לסטודיו כושר, קבוצה 042. פרויקט גמר בקורס בסיסי נתונים והנדסת מערכות מידע.
האתר כתוב ב־Python עם Flask ועובד מול MySQL.

האתר החי: http://fittau-042.eu-north-1.elasticbeanstalk.com

## מה יש באתר

- **אורח:** הרשמה והתחברות.
- **מתאמן:** סטטוס מנוי, הצהרת בריאות, רכישת מנוי, לוח אימונים, הרשמה לאימון וביטול.
- **מנהל:** אישור משתמשים, פרטי מנויים, מאמנים והסמכות, סוגי אימונים מיוחדים, מחירי מסלולים, קביעת אימונים ושיבוץ מאמנים, ושלושה דוחות.

## מבנה הפרויקט

```
app.py               all the routes, grouped by user type
db.py                the only file that talks to MySQL
templates/           Jinja HTML pages, all extend base.html (Bootstrap 5)
static/              CSS and logo
sql/                 tables, sample data and the reports of Part A
scripts/             one-time helper: passwords for the demo users
.ebextensions/       settings for AWS Elastic Beanstalk
ROADMAP.md           every requirement, its page and its tables
```

## הרצה מקומית (Windows)

1. ב־MySQL Workbench מריצים לפי הסדר את הקבצים מהתיקייה sql:
   - `01-create-tables.sql` יוצר את הטבלאות. הוא מוחק טבלאות קיימות בסכמה fittau.
   - `03-seed-data.sql` מכניס את נתוני הדוגמה.
   - `05-site-extra-data.sql` מוסיף נתונים לאתר: חידושי מנוי ולוח אימונים עד 31.3.2027.
2. בתיקיית הפרויקט, בטרמינל:
   ```
   conda activate InformationSystem
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. בקובץ .env כותבים את סיסמת ה־MySQL, מפתח אקראי ב־SECRET_KEY, וסיסמה למשתמשי הדוגמה ב־DEMO_PASSWORD.
4. פעם אחת בלבד, כדי לתת את הסיסמה הזאת לכל משתמשי הדוגמה:
   ```
   python scripts/set_demo_passwords.py
   ```
5. מריצים את האתר ופותחים בדפדפן את http://127.0.0.1:5000
   ```
   python app.py
   ```

הקובץ `04-reports.sql` הוא חמשת הדוחות של חלק א׳. הפלטים שהוגשו חושבו על 01 ו־03 בלבד, בלי 05.

## חשבונות לבדיקה

| תפקיד | אימייל |
|---|---|
| מנהל | rina@fittau.co.il |
| מנוי 1 | trainee01@mail.com |
| מנוי 2 | trainee02@mail.com |

הסיסמה לאתר החי נמצאת רק בקובץ ההגשה. בהרצה מקומית זו הסיסמה שבחרתם ב־DEMO_PASSWORD.
