# queries.py
# SQL queries to fetch data from FSCOTPDashboard and vwFleetBlockTimeSummary

import pandas as pd
from utils import run_query


def get_fsc_dashboard(conn, from_date, to_date):
    """Fetch raw flight data from FSCOTPDashboard for the given date range."""
    cursor = conn.cursor(as_dict=True)
    query = """
        SELECT TailNo, Fleet, TypeOfFlight,
               FlightDate, FlightNo,
               Departure, Arrival,
               BlockHour1, Cancelled, status, ChocksOff
        FROM dbo.FSCOTPDashboard
        WHERE FlightDate BETWEEN %s AND %s
        AND Cancelled = 0
    """
    cursor.execute(query, (from_date, to_date))
    rows = cursor.fetchall()
    return pd.DataFrame(rows)


def get_block_time_summary(conn, from_date, to_date):
    """Fetch aggregated flight count and block hours from vwFleetBlockTimeSummary."""
    query = """
        SELECT FlightDate, [Flight Type] AS FleetGroup,
               [Flight Count] AS FlightCount,
               BlockTime_Hours
        FROM dbo.vwFleetBlockTimeSummary
        WHERE FlightDate BETWEEN %s AND %s
    """
    return run_query(conn, query, (from_date, to_date))