# FITTAU

A web system that manages a fitness studio: trainees and their subscriptions, the training schedule, registrations, coaches, payments and manager reports.

Final project of the courses Database Systems and Information Systems Engineering, Tel Aviv University. Group 042.

- **Live site:** http://fittau-042.eu-north-1.elasticbeanstalk.com
- **Repository:** https://github.com/yoalsh123-web/FITTAU
- **Built with:** Python, Flask, MySQL, Jinja and Bootstrap 5. Hosted on AWS Elastic Beanstalk.

![Home page](docs/home.png)

## What the site does

- **Guest:** register and log in. A manager approves every new user.
- **Trainee:** see the subscription status, sign the health declaration, buy a monthly or yearly plan, choose a day in the schedule, register to a training and cancel it. The site shows how many trainings were used and how many are left.
- **Manager:** approve users, see subscribers, add and remove coaches, update certifications, create and update special training types, update plan prices, schedule trainings, assign coaches and see three reports.

| Trainee: schedule and balance | Manager: weekly schedule |
|---|---|
| ![Trainee schedule](docs/trainee-schedule.png) | ![Manager schedule](docs/manager-schedule.png) |

![Manager reports](docs/manager-reports.png)

## Project structure

```
app.py               all the routes, grouped by user type
db.py                the only file that talks to MySQL
templates/           Jinja HTML pages, all extend base.html
static/              CSS and logo
sql/                 tables, sample data and the reports of Part A
scripts/             one-time helper: passwords for the demo users
docs/                the pictures of this file
.ebextensions/       settings for AWS Elastic Beanstalk
ROADMAP.md           every requirement, its page and its tables (in Hebrew)
```

## Run it locally (Windows)

1. In MySQL Workbench, run these files from the `sql` folder, in this order:
   - `01-create-tables.sql` creates the tables. It deletes existing tables in the `fittau` schema.
   - `03-seed-data.sql` adds the sample data.
   - `05-site-extra-data.sql` adds data for the site: subscription renewals, and a schedule until 31/03/2027.
2. In a terminal, in the project folder:
   ```
   conda activate InformationSystem
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. In `.env`, write your MySQL password, a random `SECRET_KEY`, and a password for the demo users in `DEMO_PASSWORD`.
4. Only once, give this password to all the demo users:
   ```
   python scripts/set_demo_passwords.py
   ```
5. Start the site and open http://127.0.0.1:5000
   ```
   python app.py
   ```

`04-reports.sql` has the five reports of Part A. Their submitted results are based on files 01 and 03 only, without 05.

## Demo accounts

| Role | Email |
|---|---|
| Manager | rina@fittau.co.il |
| Subscriber 1 | trainee01@mail.com |
| Subscriber 2 | trainee02@mail.com |

The password of the live site is only in the submission file. On your computer it is the `DEMO_PASSWORD` you chose.
