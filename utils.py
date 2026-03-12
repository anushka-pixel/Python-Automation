# utils.py
# Database connection and query execution helpers
 
import pymssql
import pandas as pd
 
 
def get_connection(server, username, password, database, port):
    """Establish and return a pymssql connection. Returns None if connection fails."""
    try:
        conn = pymssql.connect(
            server=server,
            user=username,
            password=password,
            database=database,
            port=int(port)
        )
        print("Connection Successful")
        return conn
    except Exception as e:
        print("Connection Failed")
        print("Error:", e)
        return None
 
 
def run_query(conn, query, params=None):
    """Execute a SQL query and return results as a pandas DataFrame."""
    try:
        cursor = conn.cursor(as_dict=True)
        cursor.execute(query, params or ())
        rows = cursor.fetchall()
        return pd.DataFrame(rows)
    except Exception as e:
        print("Query Failed:", e)
        return None