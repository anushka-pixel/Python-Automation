# main.py
# FSC Flight Data Validation Tool
# Connects to MSSQL, validates flight data against vwFleetBlockTimeSummary,
# and exports a formatted Excel report with PASS/FAIL/MISSING/OUT OF SCOPE results.
#
# Run: python main.py

import config
import utils
import queries
import validate
import report
import pandas as pd
from datetime import datetime, timedelta

# Optimization for CMD visibility
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 1000)


def main():
    # --- 1. SET DATE (D+1 = yesterday's data) ---
    target_date = datetime.now().date() - timedelta(days=1)
    FROM_DATE = target_date.strftime('%Y-%m-%d')
    TO_DATE   = FROM_DATE

    print(f"Running validation for: {FROM_DATE}")

    # --- 2. ESTABLISH CONNECTION ---
    conn = utils.get_connection(
        config.server, config.username,
        config.password, config.database, config.port
    )

    if conn is None:
        print("Aborting — Connection could not be established. Check VPN/network.")
        return

    try:
        # --- 3. FETCH DATA ---
        df      = queries.get_fsc_dashboard(conn, FROM_DATE, TO_DATE)
        df_view = queries.get_block_time_summary(conn, FROM_DATE, TO_DATE)
        conn.close()

        if df is None or df.empty:
            print(f"No records found for {FROM_DATE}. Check if schedule is uploaded.")
            return

        print(f"\nFetched {df.shape[0]} rows from FSCOTPDashboard")
        print(df.head())

        # --- 4. RUN VALIDATIONS ---
        print("\nRunning validations...")
        domestic_summary      = validate.validate_domestic(df)
        international_summary = validate.validate_international(df)
        consistency_issues    = validate.validate_flight_fleet_consistency(df)
        test_results          = validate.validate_block_time(df, df_view)

        # Enrich summaries with view data for side-by-side comparison
        domestic_summary      = validate.add_view_comparison(domestic_summary, df_view, "DOMESTIC")
        international_summary = validate.add_view_comparison(international_summary, df_view, "INTERNATIONAL")

        # --- 5. DISPLAY RESULTS ---
        print("\n" + "="*60)
        print(f"DOMESTIC SUMMARY ({FROM_DATE})")
        print("="*60)
        print(domestic_summary.dropna(subset=['FleetGroup']))

        print("\n" + "="*60)
        print(f"INTERNATIONAL SUMMARY ({FROM_DATE})")
        print("="*60)
        print(international_summary.dropna(subset=['FleetGroup']))

        # --- GHOST FLIGHT DETECTION ---
        ghost_flights = validate.detect_ghost_flights(df)

        print("\n" + "="*60)
        print("BLOCK TIME RECONCILIATION")
        print("="*60)

        failed_rows = test_results[test_results["Test Result"] == "FAIL"]
        important_failures = failed_rows[
            (~failed_rows["FleetGroup"].str.contains("UNCLASSIFIED", na=False)) &
            (failed_rows["FleetGroup"].notna())
        ]

        if not important_failures.empty:
            print("ATTENTION: DISCREPANCIES FOUND IN KEY FLEETS:")
            print(important_failures)
        else:
            print("All Commercial and Ferry Block Time tests passed!")
            ignored_count = len(test_results[test_results["Test Result"] == "OUT OF SCOPE"])
            if ignored_count > 0:
                print(f"(Note: {ignored_count} UNCLASSIFIED/Charter rows marked OUT OF SCOPE)")

        # --- 6. EXPORT ---
        report.export_report(
            domestic_summary, international_summary,
            consistency_issues, test_results,
            FROM_DATE, TO_DATE
        )
        print("\nProcess complete. Excel report exported.")

    except Exception as e:
        print(f"An error occurred during execution: {e}")


if __name__ == "__main__":
    main()

