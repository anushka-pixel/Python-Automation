# validate.py
# Core validation logic:
# - Fleet group classification
# - Domestic / International split
# - Block hours calculation
# - View comparison (PASS / FAIL / MISSING / OUT OF SCOPE)
# - Ghost flight detection

import pandas as pd

INTERNATIONAL_AIRPORTS = [
    'AUH','AYT','BGW','BKK','BTH','BUD','CAN','CMB','DAC','DAD',
    'DOH','DWC','DXB','ERZ','FJR','HAN','HKT','HRG','JED','KBL',
    'KTM','KWE','MCT','MED','NJF','NNG','PIK','PNH','POM','PRG',
    'RKT','SHJ','TBS','TGD','VCV','YYR'
]

# Specific tail numbers classified as Q400
Q400_TAILS = (
    "VT-SQA","VT-SQB","VT-SQC","VT-SQD","VT-SQE",
    "VT-SUB","VT-SUD","VT-SUH","VT-SUL","VT-SUM",
    "VT-SUO","VT-SUQ","VT-SUR","VTSJU"
)

# Specific EI tails operated by Smart Wings
SMARTWINGS_TAILS = ("EI-FFA","EI-FFB","EI-FFC","EI-FFD")

# Display order for fleet groups in reports
FLEET_ORDER = [
    "BOEING COMMERCIAL (DOMESTIC)",
    "SMART WINGS (DOMESTIC)",
    "CORENDON (DOMESTIC)",
    "ASCEND (DOMESTIC)",
    "BOEING ADDITIONAL (DOMESTIC)",
    "FLY 4 (DOMESTIC)",
    "Q400 (DOMESTIC)",
    "BOEING COMMERCIAL (INTERNATIONAL)",
    "FLY 4 (INTERNATIONAL)",
    "CORENDON (INTERNATIONAL)",
    "ASCEND (INTERNATIONAL)",
    "SMART WINGS (INTERNATIONAL)",
    "SMART WINGS FERRY (INTERNATIONAL)",
    "UNCLASSIFIED (DOMESTIC)",
    "UNCLASSIFIED (INTERNATIONAL)",
]


def get_expected_fleet_group(tail_no, type_of_flight, fleet, route_type="DOMESTIC"):
    """
    Classify a flight into its fleet group based on tail number and flight type.

    Rules (in priority order):
    1. EI-FF* + International + Ferry  → SMART WINGS FERRY (INTERNATIONAL)
    2. EI-FF* + International          → SMART WINGS (INTERNATIONAL)
    3. Non-commercial types (Charter, Ferry, TAXI etc.) → UNCLASSIFIED
    4. Q400 tail list                  → Q400
    5. VT% + OTHERS-R/NR              → BOEING ADDITIONAL
    6. Tail prefix rules               → respective fleet group
    """
    tail = str(tail_no).strip().upper()
    tof  = str(type_of_flight).strip().upper()

    # Smart Wings Ferry — EI-FF* international ferry flights
    if tail in SMARTWINGS_TAILS and route_type == "INTERNATIONAL" and tof == "FERRY":
        return "SMART WINGS FERRY (INTERNATIONAL)"

    # Smart Wings International — EI-FF* non-ferry international
    if tail in SMARTWINGS_TAILS and route_type == "INTERNATIONAL":
        return "SMART WINGS (INTERNATIONAL)"

    # Anything not Commercial/OTHERS → Unclassified (Charter, Ferry, TAXI, Back to Bay etc.)
    if tof not in ("COMMERCIAL", "OTHERS-R", "OTHERS - NR"):
        return f"UNCLASSIFIED ({route_type})"

    # Q400 = specific tail number list
    if tail in Q400_TAILS:
        return f"Q400 ({route_type})"

    # VT% OTHERS → Boeing Additional
    if tail.startswith("VT") and tof in ("OTHERS-R", "OTHERS - NR"):
        return f"BOEING ADDITIONAL ({route_type})"

    # Tail prefix rules
    if tail.startswith("VT"):    return f"BOEING COMMERCIAL ({route_type})"
    elif tail.startswith("OK"):  return f"SMART WINGS ({route_type})"
    elif tail.startswith("9H"):  return f"CORENDON ({route_type})"
    elif tail.startswith("TC"):  return f"CORENDON ({route_type})"
    elif tail.startswith("G"):   return f"ASCEND ({route_type})"
    elif tail.startswith("EI"):  return f"FLY 4 ({route_type})"
    else:                        return f"UNCLASSIFIED ({route_type})"


def minutes_to_hhmm(total_minutes):
    """Convert total minutes to HH:MM string format."""
    if pd.isna(total_minutes) or total_minutes == 0:
        return "00:00"
    total_minutes = int(total_minutes)
    h = total_minutes // 60
    m = total_minutes % 60
    return f"{h:02d}:{m:02d}"


def summarise(df, route_type="DOMESTIC"):
    """
    Group flights by fleet group and calculate flight counts and block hours.
    Flight count is deduplicated on (FlightNo, FlightDate, ChocksOff) to correctly
    handle multi-leg flights and exclude ghost duplicates.
    """
    df = df.copy()
    df["BlockHour1"] = pd.to_numeric(df["BlockHour1"], errors="coerce").fillna(0)

    def assign_fleet_group(row):
        return get_expected_fleet_group(
            row["TailNo"], row["TypeOfFlight"], row["Fleet"], route_type
        )

    df["FleetGroup"] = df.apply(assign_fleet_group, axis=1)
    df["FleetGroup"] = df["FleetGroup"].fillna(f"UNCLASSIFIED ({route_type})")

    # Deduplicate on ChocksOff to count sectors correctly
    flight_counts = (
        df.drop_duplicates(subset=["FlightNo", "FlightDate", "ChocksOff"])
        .groupby("FleetGroup")
        .size()
        .rename("FlightCount")
        .reset_index()
    )

    block_totals = (
        df.groupby("FleetGroup")["BlockHour1"]
        .sum()
        .rename("TotalMinutes")
        .reset_index()
    )

    summary = flight_counts.merge(block_totals, on="FleetGroup")
    summary["PlannedBlockHours"] = summary["TotalMinutes"].apply(minutes_to_hhmm)
    summary = summary.drop(columns=["TotalMinutes"])

    summary["FleetGroup"] = pd.Categorical(
        summary["FleetGroup"], categories=FLEET_ORDER, ordered=True
    )
    summary = summary.sort_values("FleetGroup").reset_index(drop=True)

    total_minutes = df["BlockHour1"].sum()
    total_row = pd.DataFrame([{
        "FleetGroup": "TOTAL BLOCK HOURS",
        "FlightCount": summary["FlightCount"].sum(),
        "PlannedBlockHours": minutes_to_hhmm(total_minutes)
    }])
    return pd.concat([summary, total_row], ignore_index=True)


def add_view_comparison(summary, df_view, route_type):
    """Merge vwFleetBlockTimeSummary data into the summary sheet for side-by-side comparison."""

    def convert_hours_to_hhmm(x):
        return minutes_to_hhmm(round(float(x) * 60))

    df_v = df_view[df_view["FleetGroup"].str.contains(route_type, na=False)].copy()
    df_v["BlockTime_Hours"] = df_v["BlockTime_Hours"].apply(float)
    df_v["BlockTime_Hours"] = df_v["BlockTime_Hours"].apply(convert_hours_to_hhmm)
    df_v = df_v.rename(columns={
        "FlightCount":    "View_FlightCount",
        "BlockTime_Hours":"View_BlockHours"
    })[["FleetGroup", "View_FlightCount", "View_BlockHours"]]

    total_row = summary[summary["FleetGroup"] == "TOTAL BLOCK HOURS"].copy()
    data_rows = summary[summary["FleetGroup"] != "TOTAL BLOCK HOURS"].copy()
    data_rows["FleetGroup"] = data_rows["FleetGroup"].astype(str)

    merged = data_rows.merge(df_v, on="FleetGroup", how="left")
    merged = merged.rename(columns={
        "FlightCount":       "Our_FlightCount",
        "PlannedBlockHours": "Our_BlockHours"
    })
    merged["FlightCount_Diff"] = merged["Our_FlightCount"] - merged["View_FlightCount"]

    total_row = total_row.rename(columns={
        "FlightCount":       "Our_FlightCount",
        "PlannedBlockHours": "Our_BlockHours"
    })
    return pd.concat([merged, total_row], ignore_index=True)


def validate_domestic(df):
    """Filter and summarise domestic flights (both departure and arrival are domestic airports)."""
    df_dom = df[
        (df["status"] != "cancelled") &
        (~df["Departure"].isin(INTERNATIONAL_AIRPORTS)) &
        (~df["Arrival"].isin(INTERNATIONAL_AIRPORTS))
    ].copy()
    print(f"  Domestic flights     : {len(df_dom)} rows")
    return summarise(df_dom, route_type="DOMESTIC")


def validate_international(df):
    """Filter and summarise international flights (departure or arrival is an international airport)."""
    df_intl = df[
        (df["status"] != "cancelled") &
        (
            (df["Departure"].isin(INTERNATIONAL_AIRPORTS)) |
            (df["Arrival"].isin(INTERNATIONAL_AIRPORTS))
        )
    ].copy()
    print(f"  International flights: {len(df_intl)} rows")
    return summarise(df_intl, route_type="INTERNATIONAL")


def validate_flight_fleet_consistency(df):
    """Check that each FlightNo maps to exactly one fleet type on a given date."""
    inconsistent = (
        df.groupby(["FlightNo", "FlightDate"])["Fleet"]
        .nunique()
        .reset_index()
        .rename(columns={"Fleet": "FleetTypeCount"})
    )
    violations = inconsistent[inconsistent["FleetTypeCount"] > 1]
    if not violations.empty:
        detail = df.merge(
            violations[["FlightNo", "FlightDate"]],
            on=["FlightNo", "FlightDate"]
        )
        detail = detail[["FlightNo", "FlightDate", "TailNo", "Fleet"]].drop_duplicates()
        print(f"  Fleet consistency  : {len(violations)} flights have multiple fleet types ❌")
        return detail
    else:
        print(f"  Fleet consistency  : All flights have consistent fleet types ✅")
        return pd.DataFrame()


def validate_block_time(df_dashboard, df_view):
    """
    Compare our calculated flight counts and block hours against vwFleetBlockTimeSummary.
    Each fleet group is assigned: PASS / FAIL / MISSING / OUT OF SCOPE.

    - PASS         : flight count matches AND block hours differ by ≤ 0.1 hrs
    - FAIL         : any difference beyond tolerance
    - MISSING      : fleet group exists in one source but not the other
    - OUT OF SCOPE : UNCLASSIFIED groups (Charter, Ferry, TAXI etc.)
    """
    df_dash = df_dashboard.copy()
    df_dash["BlockHour1"] = pd.to_numeric(df_dash["BlockHour1"], errors="coerce").fillna(0)

    def get_route_type(row):
        if row["Departure"] in INTERNATIONAL_AIRPORTS or row["Arrival"] in INTERNATIONAL_AIRPORTS:
            return "INTERNATIONAL"
        return "DOMESTIC"

    def assign_fleet(row):
        return get_expected_fleet_group(
            row["TailNo"], row["TypeOfFlight"], row["Fleet"], row["RouteType"]
        )

    def calc_block_hours(minutes):
        return round(minutes.sum() / 60, 2)

    def get_test_result(row):
        fleet_group = str(row["FleetGroup"]) if pd.notna(row["FleetGroup"]) else ""
        if "UNCLASSIFIED" in fleet_group:
            return "OUT OF SCOPE"
        if pd.isna(row["FlightCount_Diff"]) or pd.isna(row["BlockHours_Diff"]):
            return "MISSING"
        if row["FlightCount_Diff"] == 0 and abs(row["BlockHours_Diff"]) <= 0.1:
            return "PASS"
        return "FAIL"

    df_dash["RouteType"]  = df_dash.apply(get_route_type, axis=1)
    df_dash["FleetGroup"] = df_dash.apply(assign_fleet, axis=1)
    df_dash["FleetGroup"] = df_dash["FleetGroup"].fillna("UNCLASSIFIED (DOMESTIC)")

    # Deduplicate on ChocksOff — same FlightNo + same ChocksOff = ghost flight (don't double count)
    df_deduped = df_dash.drop_duplicates(subset=["FlightNo", "FlightDate", "ChocksOff"])

    dash_summary = (
        df_deduped.groupby(["FlightDate", "FleetGroup"])
        .agg(
            DashFlightCount=("FlightNo",   "count"),
            DashBlockHours =("BlockHour1", calc_block_hours)
        )
        .reset_index()
    )

    df_view = df_view.copy()
    df_view["BlockTime_Hours"] = df_view["BlockTime_Hours"].apply(float)
    df_view["FlightDate"]      = pd.to_datetime(df_view["FlightDate"]).dt.date
    dash_summary["FlightDate"] = pd.to_datetime(dash_summary["FlightDate"]).dt.date

    merged = dash_summary.merge(
        df_view.rename(columns={
            "FlightCount":    "ViewFlightCount",
            "BlockTime_Hours":"ViewBlockHours"
        }),
        on=["FlightDate", "FleetGroup"],
        how="outer"
    )

    merged["FlightCount_Diff"] = merged["DashFlightCount"] - merged["ViewFlightCount"]
    merged["BlockHours_Diff"]  = (merged["DashBlockHours"] - merged["ViewBlockHours"]).round(2)
    merged["Test Result"]      = merged.apply(get_test_result, axis=1)

    merged = merged.rename(columns={
        "DashFlightCount":  "Our_FlightCount",
        "ViewFlightCount":  "View_FlightCount",
        "DashBlockHours":   "Our_BlockHours",
        "ViewBlockHours":   "View_BlockHours",
        "FlightCount_Diff": "FlightCount_Difference",
        "BlockHours_Diff":  "BlockHours_Difference"
    })

    passed       = len(merged[merged["Test Result"] == "PASS"])
    failed       = len(merged[merged["Test Result"] == "FAIL"])
    missing      = len(merged[merged["Test Result"] == "MISSING"])
    out_of_scope = len(merged[merged["Test Result"] == "OUT OF SCOPE"])
    print(f"  Block time check   : {passed} passed | {failed} failed | {missing} missing | {out_of_scope} out of scope")
    return merged


def detect_ghost_flights(df):
    """
    Identify ghost flights — same FlightNo + same ChocksOff appearing more than once.
    These are true duplicates (not multi-leg flights) and should not exist in the DB.
    """
    duplicates = df[df.duplicated(subset=["FlightNo", "ChocksOff"], keep=False)]
    if not duplicates.empty:
        print(f"\n{'!'*60}")
        print("ALERT: GHOST FLIGHTS (DUPLICATES) DETECTED IN DB")
        print(f"{'!'*60}")
        print(duplicates[["FlightNo", "TailNo", "Fleet", "Departure", "Arrival", "ChocksOff"]])
        print("\nNote: Same FlightNo + same ChocksOff = true duplicate. DB team to investigate.")
    return duplicates