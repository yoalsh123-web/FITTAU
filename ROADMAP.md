# FITTAU · מהדרישות לקוד

כל דרישה של חלק ב׳, הדף שמממש אותה והטבלאות שהוא משתמש בהן. כל ה־routes נמצאים בקובץ `app.py`.

## אורח

| דרישה | route | מה קורה במסד |
|---|---|---|
| רישום משתמש חדש | `/register` | INSERT ל־trainee. ת״ז ודוא״ל נבדקים גם מול manager |
| התחברות, והודעה למי שמחכה לאישור | `/login`, `/logout` | SELECT מ־manager ומ־trainee |

## מתאמן

| דרישה | route | מה קורה במסד |
|---|---|---|
| סטטוס המנוי | `/trainee/subscription` | SELECT מ־purchase ומ־plan. יום הסיום מחושב ולא נשמר |
| חתימה על הצהרת בריאות | `/trainee/health` | UPDATE ל־trainee |
| רכישת מנוי חודשי או שנתי | `/trainee/buy` | INSERT ל־purchase עם המחיר של אותו רגע |
| לוח אימונים ומקומות פנויים | `/trainee/schedule` | SELECT מ־training עם LEFT JOIN להרשמות פעילות. סינון לפי יום, ויתרת האימונים מ־`get_usage` |
| הרשמה לאימון | `/trainee/register/<id>` | נעילת שורות, בדיקת הכללים ו־INSERT ל־registration |
| האימונים שלי | `/trainee/my` | SELECT מ־registration |
| ביטול אימון עתידי | `/trainee/cancel/<id>` | UPDATE ל־is_cancelled. השורה נשמרת לדוחות |

## מנהל

| דרישה | route | מה קורה במסד |
|---|---|---|
| אישור משתמשים | `/manager/approve` | UPDATE ל־approved |
| פרטי מנויים | `/manager/trainees`, `/manager/trainees/<id>` | SELECT מ־trainee, purchase ו־plan |
| הוספה והסרה של מאמנים | `/manager/coaches`, `/manager/coaches/new`, `/manager/coaches/<id>/remove` | INSERT, ו־UPDATE ל־removal_date |
| עדכון הסמכות | `/manager/coaches/<id>` | INSERT ו־DELETE ב־certification כיחידה אחת |
| סוגי אימונים מיוחדים | `/manager/types`, `/manager/types/new` | INSERT ו־UPDATE ל־special_type |
| מחירי מסלולים | `/manager/plans` | UPDATE ל־plan |
| לוח אימונים | `/manager/schedule` | האימונים העתידיים לפי שבוע, גם מעבר ל־14 יום |
| קביעת אימון ושיבוץ מאמן | `/manager/trainings/new` | INSERT ל־calendar אם התאריך חסר, ואז ל־training |
| החלפת מאמן או שינוי סוג | `/manager/trainings/<id>` | UPDATE ל־training |
| דוח מנויים, דוח הכנסות ודוח פעילות | `/manager/reports` | שאילתות GROUP BY ו־SUM |

## כללים שנבדקים בשרת

- **גישה:** `check_access` רץ לפני כל בקשה. כתובות של `/manager/` פתוחות למנהל בלבד, ושל `/trainee/` למתאמן בלבד.
- **מנוי בתוקף:** הצהרת בריאות חתומה, ותקופה ששולמה וכוללת את היום.
- **הרשמה:** עד 14 יום קדימה ולפני תחילת האימון, רק אם יש מקום פנוי, ולא אחרי ביטול של אותו אימון.
- **מכסות:** עד 3 אימונים רגילים בשבוע (ראשון עד שבת), ו־2 מיוחדים בלי תשלום בכל חודש. מעבר לזה מאשרים תשלום.
- **אימון חדש:** תאריך עתידי, מועד קבוע פנוי שמתאים לסוג האימון, מאמן פעיל, ובאימון מיוחד גם מוסמך.
- **הסמכה:** אי אפשר להסיר אותה כשלמאמן יש אימון עתידי מאותו סוג.
- **שינוי סוג אימון:** רק כשאין לאימון הרשמות פעילות.
- **מחירים:** שינוי מחיר לא משנה סכומים שכבר שולמו.

## קבועים

- אימון נמשך 60 דקות. באימון רגיל יש עד 20 משתתפים, ובאימון מיוחד לפי הסוג.
- אימון שהתחיל הוא אימון שבו `TIMESTAMP(training_date, start_time) <= NOW()`.
- הרשמה פעילה היא הרשמה שבה `is_cancelled = FALSE`.
- אימון מיוחד הוא אימון שבו `type_name IS NOT NULL`.
- השעה ב־MySQL היא שעון ישראל. היא נקבעת בכל חיבור בקובץ `db.py`.
