# ExpenseTracker-Django

Personal finance tracker built with **Django 5.2 LTS**, **Tailwind CSS + DaisyUI**, and **Chart.js** for monthly bank statement imports, expense categorization, savings tracking, and spending analytics.

> Full documentation is available in the [Project Wiki](https://github.com/Sornat11/ExpenseTracker-Django/wiki).

## Features

- **Expenses & Bulk Editor (`/expenses/expense/list/`, `/expenses/manage/`)**
  - Filter by name, date range, category, and sorting order.
  - Full-table bulk editor (50 rows/page) with inline date, name, amount, and category editing, new category creation, and rule saving.
  - Highlighting for uncategorized expenses and 1-click **Auto-categorize Unassigned** with a preview modal before applying.
- **Smart Bank CSV Importer (`/expenses/import-csv/`)**
  - Auto-detects UTF-8 / Windows-1250 encodings and `;` / `,` / `\t` delimiters.
  - Includes a **PKO BP** multi-column description extractor (`Lokalizacja:`, `Nazwa odbiorcy:`, `Tytuł:`) alongside a generic extractor.
  - 3-tier auto-categorization: saved `CategoryRule` patterns → built-in keyword rules → local pure-Python **TF-IDF k-NN** classifier trained on your existing expenses.
  - Inline preview editing, duplicate detection against the database, and automatic routing of income & savings transfers to `apps/accounts`.
- **Analytics & Trends (`/expenses/analytics/`)**
  - Quick presets (`Previous Month`, `Last 3M`, `Last 6M`, `This Year`, `All Time`) and `Exclude Savings` toggle.
  - KPI cards: Total Spent, Average & Median transaction, Top Category, Month-over-Month %, and End-of-Month Forecast.
  - Interactive charts: Monthly/Weekly Spending + Linear Trend, Category Doughnut with centered total, Daily/Weekly Moving Average + Trend, Weekday Spending (`Mon–Sun`), Top 5 Merchants, Top 5 Largest Expenses, and Spending Anomalies (`> μ + 2σ`).
- **Accounts & Savings (`/accounts/`)**
  - Track Checking, Savings, and Investment accounts with initial balances.
  - Automatic tracking of **Income**, **Savings Balance**, **Savings Rate (%)**, and **Autooszczędzanie** share.
  - Cumulative Savings Growth and Monthly Income vs Expenses charts.
- **Localization & Themes (`/expenses/settings/`)**
  - Full **EN / PL** interface switching (`django.conf.urls.i18n`), including translated built-in categories.
  - Selectable UI themes (`Fintech Navy`, `Midnight Emerald`, `Royal Violet`, `Clean Light`), Django Admin link, and full CSV backup export (`/expenses/export-csv/`).

## Project Architecture

```text
Django_Finance_Tracker/
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── local.py
│   │   └── prod.py
│   └── urls.py
├── apps/
│   ├── expenses/          # Category, Expense, CategoryRule, bulk editor, settings
│   ├── analytics/         # KPIs, linear trend, moving averages, anomaly detection
│   ├── imports/           # CSV parser, bank extractors, TF-IDF ML, ports & adapters
│   └── accounts/          # Account, AccountTransaction, cashflow & savings growth
├── templates/             # Global Tailwind + DaisyUI templates
├── locale/                # PL / EN translations (.po / .mo)
├── manage.py
├── pyproject.toml
└── requirements.txt
```

## Quick Start

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Open `http://127.0.0.1:8000/` in your browser.

## Running Tests

```powershell
python manage.py test
```
