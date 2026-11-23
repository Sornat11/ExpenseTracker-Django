# ExpenseTracker-Django

A web application for tracking personal expenses, built with **Django**, **SQLite**, and **Bootstrap**. It enables users to record, categorize, filter, and summarize their spending over custom timeframes.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-4.0+-092E20?style=flat-square&logo=django&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5-7952B3?style=flat-square&logo=bootstrap&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)

---

## Features

- **Expense Management**: Add, view, edit, and delete expense entries.
- **Category Organization**: Group expenses by custom user-defined categories.
- **Search & Filtering**: Filter records by date ranges, categories, and keyword searches.
- **Sorting & Pagination**: Sort by amount, date, or category with paginated results.
- **Spending Reports**: Aggregated summary views calculating total expenses per category, month, and year.

---

## Getting Started

### Prerequisites

- Python 3.10+
- `pip` package manager

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/Sornat11/ExpenseTracker-Django.git
   cd ExpenseTracker-Django
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On Linux/macOS:
   source venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Apply database migrations:
   ```bash
   python manage.py migrate
   ```

5. *(Optional)* Load demo categories and expenses:
   ```bash
   python manage.py loaddata fixtures.json
   ```

6. Start the development server:
   ```bash
   python manage.py runserver
   ```
   Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in your browser.

---

## Tech Stack

- **Backend:** Python, Django
- **Database:** SQLite
- **Frontend:** Django Templates, HTML5, CSS3, Bootstrap
