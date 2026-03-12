# FSC Flight Data Validation Tool

A Python automation tool built to validate FSC flight operations data at SpiceJet Airlines.
Connects to MSSQL, classifies flights by fleet group, and compares live data against 
database summary views — identifying real discrepancies with SQL-backed evidence.

## What It Does

- Connects to MSSQL database and queries live flight records
- Classifies 150+ daily flights into fleet groups using tail number and flight type rules
- Calculates and compares block hours against the BlockTimeSummary view
- Detects ghost flights and duplicate entries using ChocksOff timestamps
- Generates Excel validation reports with PASS / FAIL / OUT OF SCOPE results

## Bug Found in Production

During validation runs, the tool identified:
- A phantom flight discrepancy in the BlockTimeSummary view
- Ghost flight duplicates in the database

Findings were documented in a formal test case report and submitted to the data engineering team.

## Tech Stack

| Tool | Purpose |
|------|---------|
| Python | Core scripting |
| pymssql | MSSQL database connection |
| pandas | Data processing |
| openpyxl | Excel report generation |
| SQL | Validation queries |

## Setup
```bash
pip install pymssql pandas openpyxl
```

Configure your database connection in `config.py`:
```python
SERVER = "YOUR_SERVER_NAME"
DATABASE = "YOUR_DATABASE_NAME"
USERNAME = "YOUR_USERNAME"
PASSWORD = "YOUR_PASSWORD"
```

## Author
Anushka Raut — [LinkedIn](https://linkedin.com/in/anushka-raut-2b3bbb28a)
