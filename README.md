# Expense Tracker with Analytics Dashboard

A full stack web app where users sign up, log in, track expenses and see spending charts.

## Tech stack
Python, Flask, SQLite, Pandas, HTML, CSS, JavaScript, Chart.js

## Features
- Secure signup and login (hashed passwords, sessions)
- Add, view and delete expenses (CRUD)
- Pandas-powered summary API (`/api/summary`)
- Pie chart by category and bar chart by month
- Category filter for expenses
- CSV export of all expenses (Pandas)

## Run locally
    pip install -r requirements.txt
    python suyash_expenses.py
Then open http://127.0.0.1:5000

## Project structure
    suyash_expenses.py           - Flask routes, database, pandas analysis
    templates/        - HTML pages (Jinja2)
    static/style.css  - styling
