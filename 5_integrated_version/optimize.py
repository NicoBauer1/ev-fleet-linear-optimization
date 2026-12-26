"""
Truck fleet optimization - INTEGRATED MODEL WITH BATTERY STORAGE AND GRID UPGRADE

This model makes the charging schedule a direct part of the MIP optimization.

THIS VERSION CONTAINS:
  - Battery storage option for peak shaving
  - Grid upgrade option (additional transformer)

STRATEGIC DECISIONS:
  - Which truck types to buy (Diesel, BET-414, BET-621)?
  - Which chargers to buy?
  - Which truck type drives which tour?
  - Install battery storage? (power and capacity)
  - Upgrade the grid connection? (binary decision)

OPERATIONAL DECISIONS:
  - SOC of every electric truck in every interval
  - Charging power of every electric truck in every interval
  - Spot assignment in every interval
  - Charge/discharge of the storage in every interval
  - Peak grid import (to optimize the cost)

HOW THE BATTERY STORAGE WORKS:
  - Charges when the grid load is low (off-peak times)
  - Discharges when the grid load is high (peak shaving)
  - Lowers peak_grid_import -> lower demand charge
  - Parameters: 30 EUR/kW + 350 EUR/kWh + 2% OPEX, 98% efficiency, 97.5% DoD

GRID UPGRADE:
  - Base: 500 kW grid connection
  - Option: +500 kW for 10,000 EUR/year (new transformer)
  - The solver decides whether the upgrade pays off

Solver: Gurobi
"""

import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from gurobipy import Model, GRB, quicksum

# Fonts of all charts: the first installed font of each list is used
plt.rcParams['font.sans-serif'] = ['Segoe UI', 'Helvetica Neue', 'Arial', 'DejaVu Sans']
plt.rcParams['font.monospace'] = ['Consolas', 'Menlo', 'DejaVu Sans Mono']

# Folder of this script, the base of all relative paths
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DATA_DIR = os.path.join(SCRIPT_DIR, 'raw_data')

# Output folders for dashboards and CSV exports
DASHBOARDS_DIR = os.path.join(SCRIPT_DIR, 'dashboards')
CSV_EXPORTS_DIR = os.path.join(SCRIPT_DIR, 'csv_exports')

# Create the folders if they do not exist
os.makedirs(DASHBOARDS_DIR, exist_ok=True)
os.makedirs(CSV_EXPORTS_DIR, exist_ok=True)

# =============================================================================
# PARAMETERS - global settings of the optimization model
# =============================================================================
# These parameters control the whole model and should be adapted
# to the problem at hand.

# -----------------------------------------------------------------------------
# TIME PARAMETERS
# -----------------------------------------------------------------------------
OPERATING_DAYS = 260        # Operating days per year (52 weeks, Mon-Fri)
                            # Used to calculate the cost per year

TIME_INTERVALS = 96         # Number of time intervals per day
                            # 96 = 24 hours * 4 intervals/hour = steps of 15 min
                            # Index 0 = 00:00-00:15, Index 95 = 23:45-24:00

INTERVAL_HOURS = 0.25       # Length of an interval in hours (15 min = 0.25 h)
                            # Needed to calculate energy:
                            # energy [kWh] = power [kW] * INTERVAL_HOURS

INTERVAL_MINUTES = 15       # Length of an interval in minutes (for display)

# -----------------------------------------------------------------------------
# START AND END OF DAY AND NIGHT
# -----------------------------------------------------------------------------
# At night (18:00-06:00) no staff is at the depot to re-plug the trucks.
# This restriction affects the spot assignment.

NIGHT_START = 18 * 4        # 18:00 = interval 72 (18*4)
                            # From here on: no re-plugging

NIGHT_END = 6 * 4           # 06:00 = interval 24 (6*4)
                            # Until here: no re-plugging

DAY_START = 6 * 4           # 06:00 = interval 24
                            # From here on: staff at the depot, re-plugging possible

DAY_END = 18 * 4            # 18:00 = interval 72
                            # Until here: staff at the depot

# -----------------------------------------------------------------------------
# DIESEL COST PARAMETERS
# -----------------------------------------------------------------------------
DIESEL_PRICE = 1.60         # EUR per liter of diesel (price at the pump)

TOLL_RATE = 0.34            # EUR per kilometer on toll roads
                            # Applies only to tolled kilometers (distance_toll)

# -----------------------------------------------------------------------------
# ELECTRICITY COST PARAMETERS
# -----------------------------------------------------------------------------
# The electricity cost has three parts:
# 1. Energy price: cost per kWh used
# 2. Base fee: fixed cost of the connection per year
# 3. Demand charge: cost based on the highest load (peak load)

ELECTRICITY_ENERGY_PRICE = 0.25  # EUR per kWh (variable part)
                                 # Total energy cost = energy * energy price

ELECTRICITY_BASE_FEE = 1000  # EUR per year (fixed cost of the connection)
                             # Does not depend on consumption

ELECTRICITY_DEMAND_CHARGE = 150  # EUR per kW of peak load per year
                                 # Important: The solver minimizes the peak load.
                                 # Cost per year = max(grid import over all t) * demand charge

# -----------------------------------------------------------------------------
# CO2 EMISSION FACTORS (for comparisons in the dashboards)
# -----------------------------------------------------------------------------
CO2_DIESEL_PER_LITER = 2.65  # kg CO2 per liter of diesel
                             # Standard value for diesel fuel

CO2_ELECTRICITY_PER_KWH = 0.4  # kg CO2 per kWh of electricity (German grid mix)
                               # Depends on the electricity mix (0.0 for 100% green electricity)

# -----------------------------------------------------------------------------
# CHARGER PARAMETERS
# -----------------------------------------------------------------------------
MAX_CHARGERS = 3            # Maximum number of chargers that can be bought
                            # The solver decides how many are really needed

CHARGING_SPOTS_PER_CHARGER = 2  # Number of charging spots per charger
                                # Every charger can serve 2 trucks at the same time
                                # BUT: the two trucks share the power of the charger

MAX_TOTAL_SPOTS = MAX_CHARGERS * CHARGING_SPOTS_PER_CHARGER  # = at most 6 spots

# =============================================================================
# EXTENSION: GRID CONNECTION AND BATTERY STORAGE (ACTIVE)
# =============================================================================
# These parameters allow two additional options:
# 1. GRID UPGRADE: a new transformer raises the maximum power of the grid connection
# 2. BATTERY STORAGE: a buffer for peak shaving (cuts load peaks)
#
# Note: All storage and grid options are active in this file.
# The solver can still choose a plan without them.
# -----------------------------------------------------------------------------

# GRID CONNECTION PARAMETERS
# -----------------------------------------------------------------------------
GRID_MAX_POWER_BASE = 500          # kW - base power of the grid connection
GRID_UPGRADE_POWER = 500           # kW - additional power from the transformer upgrade
GRID_UPGRADE_COST = 10000          # EUR/year - cost of the upgrade option

# BATTERY STORAGE PARAMETERS
# -----------------------------------------------------------------------------
STORAGE_CAPEX_POWER = 30           # EUR per kW of power per year
STORAGE_CAPEX_CAPACITY = 350       # EUR per kWh of capacity per year
STORAGE_OPEX_RATE = 0.02           # 2% of the total investment as OPEX
STORAGE_EFFICIENCY = 0.98          # Round-trip efficiency (98%)
STORAGE_DOD = 0.975                # Maximum depth of discharge (DoD), 97.5%
STORAGE_MAX_POWER = 500            # kW - maximum storage power (charge/discharge)
STORAGE_MAX_CAPACITY = 1000        # kWh - maximum storage capacity

# -----------------------------------------------------------------------------
# OPTIMIZATION PARAMETERS (a separate big-M value for each use)
# -----------------------------------------------------------------------------
# The big-M values are chosen separately for each use to:
# 1. Improve numerical stability (smaller M = better LP relaxation)
# 2. Make the solver more efficient (tighter bounds)
# Important: M must be larger than the maximum value of its variable.
BIG_M_SOC = 700             # > largest battery capacity (BET-621: 621 kWh)
BIG_M_POWER = 500           # > highest charging power (400 kW charger)
BIG_M = 10000               # Fallback for general cases (rarely used)

MAX_ETRUCKS = 14            # Maximum number of electric truck slots in the model
                            # Worst case: each of the 14 day tours needs its own truck
                            # The solver decides how many are really active

# -----------------------------------------------------------------------------
# VISUALIZATION CONSTANTS (for the dashboards)
# -----------------------------------------------------------------------------
FIGURE_DPI = 150            # DPI of all saved charts
PIE_EXPLODE = 0.02          # Explode value for pie charts
YLIM_FACTOR = 1.2           # Factor for the y-axis range (20% headroom)
TICK_POSITIONS = [i * 4 for i in range(25)]       # X-axis ticks (every hour)
TICK_LABELS = [f"{i:02d}:00" for i in range(25)]  # X-axis labels (time of day)

# Colors of the spots (the same in all dashboards)
SPOT_COLORS = {
    0: '#1f77b4',  # Spot 1 - Blue
    1: '#ff7f0e',  # Spot 2 - Orange
    2: '#2ca02c',  # Spot 3 - Green
    3: '#d62728',  # Spot 4 - Red
    4: '#9467bd',  # Spot 5 - Purple
    5: '#8c564b',  # Spot 6 - Brown
}

# =============================================================================
# HELPER FUNCTIONS - time conversion and checks
# =============================================================================

def time_to_interval(time_str: str) -> int:
    """
    Converts a time string to an interval index.

    Formula: interval = hour * 4 + minute // 15

    Examples:
        "00:00" -> 0    (start of the day)
        "06:00" -> 24   (day begins, staff arrives)
        "12:00" -> 48   (noon)
        "18:00" -> 72   (night begins, staff leaves)
        "23:45" -> 95   (last interval)

    Args:
        time_str: Time in the format "HH:MM"

    Returns:
        Interval index (0-95)
    """
    h, m = map(int, time_str.split(':'))
    return h * 4 + m // 15

def interval_to_time(interval: int) -> str:
    """
    Converts an interval index back to a time string.

    Formula: hour = interval // 4, minute = (interval % 4) * 15

    Args:
        interval: Interval index (0-95, values above 95 wrap around)

    Returns:
        Time string in the format "HH:MM"
    """
    interval = interval % 96  # Wrap around, because the day is a cycle
    h = interval // 4
    m = (interval % 4) * 15
    return f"{h:02d}:{m:02d}"

def is_night_interval(interval: int) -> bool:
    """
    Checks whether an interval is at night (18:00-06:00).

    At night no staff is at the depot, so special rules apply:
    - No re-plugging of charging cables
    - A truck must stay at its spot or park without charging

    Args:
        interval: Interval index

    Returns:
        True at night (no staff), False during the day (staff at the depot)
    """
    interval = interval % 96
    return interval >= NIGHT_START or interval < NIGHT_END

def is_day_interval(interval: int) -> bool:
    """
    Checks whether an interval is during the day (06:00-18:00).
    Opposite of is_night_interval().
    """
    return not is_night_interval(interval)

# =============================================================================
# HELPER FUNCTIONS - dashboards and charts
# =============================================================================

def set_time_axis(ax, rotation=45):
    """
    Sets the x-axis ticks and labels of charts over time.
    Uses the global TICK_POSITIONS and TICK_LABELS.
    """
    ax.set_xticks(TICK_POSITIONS)
    ax.set_xticklabels(TICK_LABELS, rotation=rotation)

def save_dashboard(filename, dpi=None):
    """
    Saves a dashboard and closes the figure.
    Applies tight_layout() automatically.
    """
    import matplotlib.pyplot as plt
    plt.tight_layout()
    plt.savefig(filename, dpi=dpi or FIGURE_DPI, bbox_inches='tight')
    plt.close()

def handle_dashboard_error(dashboard_name, error, error_list):
    """
    Handles all dashboard errors in the same way.
    """
    import matplotlib.pyplot as plt
    error_list.append((dashboard_name, str(error)))
    print(f"  {dashboard_name}: ERROR - {error}")
    plt.close('all')


def get_spots_for_charger(k, spots_per_charger=2):
    """
    Returns the spot indices of a charger position.
    Position 0 -> Spots [0, 1]
    Position 1 -> Spots [2, 3]
    Position 2 -> Spots [4, 5]
    """
    return list(range(k * spots_per_charger, (k + 1) * spots_per_charger))

# =============================================================================
# LOAD DATA - CSV files with routes, trucks and chargers
# =============================================================================
# The model needs 4 CSV files:
# 1. routes.csv          - all tours with start and end time, distance, etc.
# 2. diesel_trucks.csv   - diesel truck data (cost, consumption)
# 3. electric_trucks.csv - electric truck data (cost, battery, consumption)
# 4. chargers.csv        - charger data (cost, power)

print("=" * 80)
print("TRUCK FLEET OPTIMIZATION - WITH BATTERY STORAGE AND GRID UPGRADE")
print("=" * 80)
print("NOTE: The charging schedule is part of the MIP optimization.")
print("      This guarantees feasible solutions.")
print("      This version includes battery storage and the grid upgrade option.")

# -----------------------------------------------------------------------------
# LOAD ROUTES
# -----------------------------------------------------------------------------
# routes.csv contains: route_id, starttime, endtime, distance_total, distance_toll
routes_df = pd.read_csv(os.path.join(RAW_DATA_DIR, 'routes.csv'), sep=';', encoding='utf-8-sig')

# Convert start and end times to interval indices (0-95)
routes_df['start_interval'] = routes_df['starttime'].apply(time_to_interval)
routes_df['end_interval'] = routes_df['endtime'].apply(time_to_interval)

# -----------------------------------------------------------------------------
# LOAD TRUCK DATA
# -----------------------------------------------------------------------------
# diesel_trucks.csv: capex_yearly, opex_yearly, vehicle_tax_yearly, avg_diesel_per_100km
diesel_trucks_df = pd.read_csv(os.path.join(RAW_DATA_DIR, 'diesel_trucks.csv'), sep=';')
diesel_truck = diesel_trucks_df.iloc[0]  # Only one diesel type

# electric_trucks.csv: truck_model, capex_yearly, opex_yearly, ghg_credit_yearly,
#                      soc_max_kWh, avg_energy_kWh_per_100km, max_power
electric_trucks_df = pd.read_csv(os.path.join(RAW_DATA_DIR, 'electric_trucks.csv'), sep=';')

# -----------------------------------------------------------------------------
# LOAD CHARGER DATA
# -----------------------------------------------------------------------------
# chargers.csv: charger_model, capex_yearly, opex_yearly, max_power, charging_spots
chargers_df = pd.read_csv(os.path.join(RAW_DATA_DIR, 'chargers.csv'), sep=';')

# -----------------------------------------------------------------------------
# BUILD THE DATA STRUCTURES
# -----------------------------------------------------------------------------
# TRUCK_TYPES: list of all truck types ['Diesel', 'BET-414', 'BET-621']
# ETRUCK_TYPES: list of the electric truck types only ['BET-414', 'BET-621']
# truck_data: dictionary with all truck data, access with truck_data['BET-414']['soc_max_kWh']

TRUCK_TYPES = ['Diesel']    # Diesel is always available
ETRUCK_TYPES = []           # Electric truck types are loaded from the CSV file
truck_data = {'Diesel': diesel_truck}

for _, etruck in electric_trucks_df.iterrows():
    name = etruck['truck_model']       # e.g. 'BET-414'
    TRUCK_TYPES.append(name)           # Add to the list of all types
    ETRUCK_TYPES.append(name)          # Add to the list of electric trucks
    truck_data[name] = etruck          # Store the data

# CHARGER_TYPES: list of all charger types ['DC-50', 'DC-200', ...]
# charger_data: dictionary with the charger data
CHARGER_TYPES = chargers_df['charger_model'].tolist()
charger_data = {row['charger_model']: row for _, row in chargers_df.iterrows()}

print(f"\nParameters:")
print(f"  Operating days/year: {OPERATING_DAYS}")
print(f"  Time intervals: {TIME_INTERVALS} (each {INTERVAL_MINUTES} min)")
print(f"  Max electric trucks: {MAX_ETRUCKS}")
print(f"  Max chargers: {MAX_CHARGERS} ({MAX_TOTAL_SPOTS} spots)")
print(f"\nAvailable truck types: {TRUCK_TYPES}")
print(f"Available chargers: {CHARGER_TYPES}")

# =============================================================================
# ROUTE ANALYSIS - calculate feasibility and energy needed
# =============================================================================

n = len(routes_df)              # n = number of tours (used everywhere in the model)
routes = routes_df.to_dict('records')  # List of dictionaries for easy access

print(f"\nNumber of tours: {n}")

# -----------------------------------------------------------------------------
# ENERGY CONSUMPTION PER TOUR AND ELECTRIC TRUCK TYPE
# -----------------------------------------------------------------------------
# energy_consumption[i][et] = energy in kWh that tour i needs with electric truck type et
# Formula: energy = (distance / 100) * consumption_per_100km
#
# Example: tour of 150 km with a consumption of 120 kWh/100km
#          -> energy needed = (150/100) * 120 = 180 kWh

energy_consumption = {i: {} for i in range(n)}

# route_feasible_etruck[i][et] = True if tour i is feasible with electric truck type et
# A tour is feasible if the energy needed <= battery capacity
# Note: There is no MIN_SOC buffer, the solver decides how far a battery is discharged

route_feasible_etruck = {i: {} for i in range(n)}

for i, route in enumerate(routes):
    km = route['distance_total']  # Total distance of the tour in km

    for et in ETRUCK_TYPES:
        # Consumption in kWh per 100 km (from electric_trucks.csv)
        consumption = truck_data[et]['avg_energy_kWh_per_100km']

        # Battery capacity in kWh (from electric_trucks.csv)
        battery_cap = truck_data[et]['soc_max_kWh']

        # Calculate the energy needed for this tour
        energy_needed = (km / 100) * consumption
        energy_consumption[i][et] = energy_needed

        # Feasibility check: is one full battery enough for the tour?
        # No buffer - 180 kWh needed and 200 kWh of capacity -> feasible
        route_feasible_etruck[i][et] = energy_needed <= battery_cap

# =============================================================================
# COST CALCULATION - fixed cost, variable cost, charger cost
# =============================================================================
# The total cost has several parts:
#
# 1. FIXED COST (per truck and year):
#    - Diesel:         CAPEX + OPEX + vehicle tax
#    - Electric truck: CAPEX + OPEX - GHG quota credit (revenue)
#
# 2. VARIABLE COST (per tour and year):
#    - Diesel:         fuel cost + toll cost
#    - Electric truck: electricity cost (energy price only, peak load separately)
#
# 3. CHARGER COST (per charger and year):
#    - CAPEX (depreciation) + OPEX (maintenance)
#
# 4. ELECTRICITY INFRASTRUCTURE:
#    - Base fee (fixed)
#    - Demand charge * peak load (minimized by the solver)

# -----------------------------------------------------------------------------
# CHARGER COST: total cost per charger type and year
# -----------------------------------------------------------------------------
# Formula: charger_costs[ct] = capex_yearly + opex_yearly
# Example: DC-200 = 10,000 EUR + 1,500 EUR = 11,500 EUR/year
charger_costs = {ct: charger_data[ct]['capex_yearly'] + charger_data[ct]['opex_yearly']
                 for ct in CHARGER_TYPES}

# -----------------------------------------------------------------------------
# FIXED COST: fixed cost per truck type and year (does not depend on the mileage)
# -----------------------------------------------------------------------------
# This cost arises as soon as a truck is bought or leased.
#
# Diesel truck:
#   fix_costs['Diesel'] = capex_yearly + opex_yearly + vehicle_tax_yearly
#   - CAPEX: depreciation or lease
#   - OPEX:  maintenance, repairs, insurance
#   - Tax:   vehicle tax (electric trucks do not pay it)
#
# Electric truck:
#   fix_costs['BET-414'] = capex_yearly + opex_yearly - ghg_credit_yearly
#   - CAPEX: depreciation (higher than for diesel)
#   - OPEX:  maintenance (lower than for diesel)
#   - GHG:   GHG quota credit (revenue, so it is subtracted)
fix_costs = {}
for t in TRUCK_TYPES:
    if t == 'Diesel':
        # Diesel: sum of all cost items (no credit)
        fix_costs[t] = truck_data[t]['capex_yearly'] + truck_data[t]['opex_yearly'] + truck_data[t]['vehicle_tax_yearly']
    else:
        # Electric truck: the GHG quota credit is subtracted as revenue
        fix_costs[t] = truck_data[t]['capex_yearly'] + truck_data[t]['opex_yearly'] - truck_data[t]['ghg_credit_yearly']

# -----------------------------------------------------------------------------
# VARIABLE COST: operating cost per tour and year (depends on the mileage)
# -----------------------------------------------------------------------------
# This cost depends on the distance driven.
# var_costs[i][t] = variable cost if tour i is driven by truck type t
#
# Diesel truck:
#   var_costs[i]['Diesel'] = fuel + toll
#   - Fuel = (km/100) * consumption * diesel price
#   - Toll = toll km * toll rate (tolled kilometers only)
#
# Electric truck:
#   var_costs[i]['BET-414'] = electricity cost (energy price only)
#   - Electricity = (km/100) * consumption * energy price
#   - Note: The demand charge is a separate term in the objective function
var_costs = {i: {} for i in range(n)}
fuel_costs = {i: 0.0 for i in range(n)}        # Fuel cost per tour only
toll_costs = {i: 0.0 for i in range(n)}        # Toll cost per tour only

for i, route in enumerate(routes):
    # Kilometers per year = kilometers per day * operating days
    km_year = route['distance_total'] * OPERATING_DAYS
    toll_km_year = route['distance_toll'] * OPERATING_DAYS

    for t in TRUCK_TYPES:
        if t == 'Diesel':
            # Diesel: fuel + toll (calculated separately)
            # Consumption in liters = (km / 100) * avg_diesel_per_100km
            diesel_liters = (km_year / 100) * truck_data[t]['avg_diesel_per_100km']
            fuel_costs[i] = diesel_liters * DIESEL_PRICE
            toll_costs[i] = toll_km_year * TOLL_RATE
            var_costs[i][t] = fuel_costs[i] + toll_costs[i]  # Total for the optimization
        else:
            # Electric truck: electricity cost only (energy price)
            # Consumption in kWh = (km / 100) * avg_energy_kWh_per_100km
            kwh = (km_year / 100) * truck_data[t]['avg_energy_kWh_per_100km']
            var_costs[i][t] = kwh * ELECTRICITY_ENERGY_PRICE

# =============================================================================
# TOUR COMPATIBILITY - which tours can be chained?
# =============================================================================
# compatible[i][j] = True if the same truck can drive tour j after tour i
# Condition: end of tour i <= start of tour j (no overlap)
#
# Example: tour i ends at 10:00 (interval 40), tour j starts at 14:00 (interval 56)
#          -> compatible[i][j] = True (after tour i the truck can return to the depot and drive tour j)
#
# gap_intervals[i][j] = number of free intervals between tour i and tour j
#                     = time at the depot for charging
compatible = [[False] * n for _ in range(n)]
gap_intervals = [[0] * n for _ in range(n)]

for i in range(n):
    for j in range(n):
        if i != j and routes[i]['end_interval'] <= routes[j]['start_interval']:
            compatible[i][j] = True
            # Gap = time at the depot (can be used for charging)
            gap_intervals[i][j] = routes[j]['start_interval'] - routes[i]['end_interval']

# =============================================================================
# TOUR ACTIVITY MATRIX - when is which tour active?
# =============================================================================
# tour_active[i][t] = 1 if tour i is active at time t (truck on tour)
#                   = 0 if tour i is not active at time t (truck at the depot)
#
# This matrix is used to:
# 1. Find out when a truck cannot charge (during a tour)
# 2. Calculate the energy used per interval (the SOC falls during a tour)
#
# Example: tour from 08:00 to 12:00
#   - start_interval = 32 (08:00)
#   - end_interval = 48 (12:00)
#   - tour_active[i][32..47] = 1, all others = 0

tour_active = {}
for i in range(n):
    tour_active[i] = {}
    start_t = routes[i]['start_interval']
    end_t = routes[i]['end_interval']
    for t in range(TIME_INTERVALS):
        # Note: end_t is exclusive (at end_t the truck is already back at the depot)
        tour_active[i][t] = 1 if start_t <= t < end_t else 0

# -----------------------------------------------------------------------------
# ENERGY USED PER INTERVAL - spread evenly over the tour
# -----------------------------------------------------------------------------
# tour_energy_per_interval[i][et] = energy that tour i uses per interval
#                                   if it is driven by electric truck type et
#
# Assumption: The energy use is spread evenly over the duration of the tour.
#             This is a simplification - in reality the consumption varies.
#
# Formula: energy_per_interval = total_energy / duration_in_intervals
#
# Example: a tour needs 100 kWh and takes 4 intervals (1 hour)
#          -> the SOC falls by 25 kWh per interval
tour_energy_per_interval = {i: {} for i in range(n)}
for i in range(n):
    start_t = routes[i]['start_interval']
    end_t = routes[i]['end_interval']
    duration = end_t - start_t if end_t > start_t else 1  # At least 1 to avoid a division by zero
    for et in ETRUCK_TYPES:
        tour_energy_per_interval[i][et] = energy_consumption[i][et] / duration

# =============================================================================
# GUROBI OPTIMIZATION MODEL - INTEGRATED
# =============================================================================
# This model combines:
# - Strategic decisions (fleet mix, chargers)
# - Operational decisions (charging schedule, spot assignment)
# in one optimization problem.

print("\n" + "=" * 80)
print("BUILDING THE INTEGRATED MIP MODEL WITH STORAGE AND GRID UPGRADE")
print("=" * 80)

model = Model("Fleet_Mix_Integrated_with_Storage")
# -----------------------------------------------------------------------------
# SOLVER PARAMETERS
# -----------------------------------------------------------------------------
model.setParam('OutputFlag', 1)     # 1 = show the solver output
model.setParam('MIPGap', 0.042)     # 4.2% gap - the optimization stops as soon as the gap is this small
                                    # (gap = (best solution - best lower bound) / best solution)
model.setParam('TimeLimit', 1800)   # 1800 seconds = time limit of 30 min
model.setParam('Threads', 0)        # 0 = use all available CPU threads

# =============================================================================
# STRATEGIC VARIABLES - long-term decisions
# =============================================================================
# These variables set the strategic level:
# - Which truck types are bought?
# - How many of each type?
# - Which truck type drives which tour?
# - Which chargers are installed?

print("\n[1/7] Creating strategic variables...")

# -----------------------------------------------------------------------------
# w[i,t] - TOUR-TO-TYPE ASSIGNMENT (binary)
# -----------------------------------------------------------------------------
# w[i,t] = 1 if tour i is driven by a truck of type t
# w[i,t] = 0 otherwise
#
# Every tour must be driven by exactly one type (the constraint follows below)
#
# Important: If an electric truck type cannot drive the tour (battery too small),
#            the upper bound (ub) is set to 0 -> the variable is fixed to 0
w = {}
for i in range(n):
    for t in TRUCK_TYPES:
        # An electric truck can drive the tour only if its battery is large enough (route_feasible_etruck)
        ub = 0 if (t in ETRUCK_TYPES and not route_feasible_etruck[i][t]) else 1
        w[i, t] = model.addVar(vtype=GRB.BINARY, ub=ub, name=f"w_{i}_{t}")

# -----------------------------------------------------------------------------
# x[i,j] - TOUR CHAINING (binary)
# -----------------------------------------------------------------------------
# x[i,j] = 1 if the same truck drives tour j directly after tour i
# x[i,j] = 0 otherwise
#
# Exists only for compatible pairs (i,j) with compatible[i][j] = True,
# i.e. tour i ends and the truck is back at the depot before tour j starts.
#
# Example: x[3,7] = 1 means: one truck drives tour 3, then tour 7
x = {(i, j): model.addVar(vtype=GRB.BINARY, name=f"x_{i}_{j}")
     for i in range(n) for j in range(n) if compatible[i][j]}

# -----------------------------------------------------------------------------
# y[i] - FIRST TOUR OF A TRUCK (binary)
# -----------------------------------------------------------------------------
# y[i] = 1 if tour i is the first tour of the day for a truck
# y[i] = 0 if tour i follows another tour (of the same truck)
#
# The number of y[i]=1 is the number of trucks needed.
# (Every truck has exactly one first tour)
y = {i: model.addVar(vtype=GRB.BINARY, name=f"y_{i}") for i in range(n)}

# -----------------------------------------------------------------------------
# num_trucks_type[t] - NUMBER OF TRUCKS TO BUY PER TYPE (decision variable)
# -----------------------------------------------------------------------------
# num_trucks_type['Diesel'] = number of diesel trucks to buy
# num_trucks_type['BET-414'] = number of BET-414 trucks to buy
# num_trucks_type['BET-621'] = number of BET-621 trucks to buy
#
# DECISION: How many trucks of each type to buy?
# CONSTRAINT: At least as many as the assigned tours need
num_trucks_type = {t: model.addVar(vtype=GRB.INTEGER, lb=0, name=f"num_{t}") for t in TRUCK_TYPES}

# -----------------------------------------------------------------------------
# z[c] - NUMBER OF CHARGERS PER TYPE (integer)
# -----------------------------------------------------------------------------
# z['DC-50'] = number of 50 kW chargers
# z['DC-200'] = number of 200 kW chargers
# z['DC-400'] = number of 400 kW chargers
#
# At most MAX_CHARGERS (3) chargers in total
z = {ct: model.addVar(vtype=GRB.INTEGER, lb=0, ub=MAX_CHARGERS, name=f"z_{ct}") for ct in CHARGER_TYPES}

# -----------------------------------------------------------------------------
# AUXILIARY VARIABLES
# -----------------------------------------------------------------------------
# uses_etruck = 1 if at least one electric truck is bought, 0 otherwise
# Used to enforce "at least 1 charger if there is an electric truck"
uses_etruck = model.addVar(vtype=GRB.BINARY, name="uses_etruck")

# Note: These values are not defined as variables (mathematically redundant):
# - total_chargers := Σ z[c]  (calculated directly)
# - total_spots := 2 × Σ z[c]  (calculated directly)
# - max_installed_power := Σ z[c] × power[c]  (calculated directly)

# =============================================================================
# EXTENSION: VARIABLES FOR GRID CONNECTION AND BATTERY STORAGE
# =============================================================================
# With these variables the model can optimize the grid upgrade and the storage
# -----------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# GRID UPGRADE - binary decision whether the transformer is upgraded
# ---------------------------------------------------------------------------
# grid_upgrade = 1 if an additional transformer is installed
# grid_upgrade = 0 otherwise
# Cost: GRID_UPGRADE_COST EUR/year
grid_upgrade = model.addVar(vtype=GRB.BINARY, name="grid_upgrade")

# Note: grid_max_power := GRID_MAX_POWER_BASE + grid_upgrade * GRID_UPGRADE_POWER
#       is used directly in the constraints (no separate variable)

# ---------------------------------------------------------------------------
# BATTERY STORAGE - power and capacity
# ---------------------------------------------------------------------------
# storage_power = installed storage power in kW (for charge and discharge)
# storage_capacity = installed storage capacity in kWh
storage_power = model.addVar(vtype=GRB.CONTINUOUS, lb=0, ub=STORAGE_MAX_POWER,
                                  name="storage_power")
storage_capacity = model.addVar(vtype=GRB.CONTINUOUS, lb=0, ub=STORAGE_MAX_CAPACITY,
                                    name="storage_capacity")

# Storage SOC per time interval (state of charge in kWh)
storage_soc = {}
for t in range(TIME_INTERVALS):
    storage_soc[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"storage_soc_{t}")

# Charging power of the storage per time interval (positive = charge)
storage_charge = {}
for t in range(TIME_INTERVALS):
    storage_charge[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"storage_charge_{t}")

# Discharging power of the storage per time interval (positive = discharge)
storage_discharge = {}
for t in range(TIME_INTERVALS):
    storage_discharge[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"storage_discharge_{t}")

# Grid import per time interval (what really comes from the grid)
# grid_import[t] = grid_load[t] + storage_charge[t] - storage_discharge[t]
grid_import = {}
for t in range(TIME_INTERVALS):
    grid_import[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"grid_import_{t}")

# Peak grid import (maximum over all time intervals)
peak_grid_import = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name="peak_grid_import")

print("      Variables for grid upgrade and battery storage created")
# -----------------------------------------------------------------------------

model.update()

# =============================================================================
# OPERATIONAL VARIABLES - decisions with a time index (steps of 15 min)
# =============================================================================
# These variables set the operational level:
# - What is the state of charge (SOC) of every electric truck in every interval?
# - At what power does it charge in every interval?
# - At which charging spot is every electric truck in every interval?
#
# DIMENSIONS:
# - i = electric truck slot (up to n slots, one for every tour that could be the first of a truck)
# - t = time interval (0-95 for 00:00-23:45)
# - s = charging spot (0-5 for at most 3 chargers with 2 spots each)

print("[2/7] Creating operational variables (with a time index)...")
print(f"      {n} potential electric trucks x {TIME_INTERVALS} intervals = {n * TIME_INTERVALS} SOC variables")

# -----------------------------------------------------------------------------
# etruck_active[i] - IS THIS SLOT AN ACTIVE ELECTRIC TRUCK? (binary)
# -----------------------------------------------------------------------------
# etruck_active[i] = 1 if tour i is the start of an electric truck chain
# etruck_active[i] = 0 otherwise
#
# Every "slot" stands for a potential electric truck.
# Slot i is active if:
#   - y[i] = 1 (tour i is the first tour of a truck) AND
#   - w[i,et] = 1 for one electric truck type et
#
# Number of active slots = number of electric trucks
etruck_active = {}
for i in range(n):
    etruck_active[i] = model.addVar(vtype=GRB.BINARY, name=f"ea_{i}")

# -----------------------------------------------------------------------------
# etruck_type[i,et] - WHICH ELECTRIC TRUCK TYPE IS SLOT i? (binary)
# -----------------------------------------------------------------------------
# etruck_type[i,'BET-414'] = 1 if slot i is a BET-414
# etruck_type[i,'BET-621'] = 1 if slot i is a BET-621
#
# Exactly one type is active if etruck_active[i] = 1
# All types are 0 if etruck_active[i] = 0
etruck_type = {}
for i in range(n):
    for et in ETRUCK_TYPES:
        etruck_type[i, et] = model.addVar(vtype=GRB.BINARY, name=f"et_{i}_{et}")

# -----------------------------------------------------------------------------
# soc[i,t] - STATE OF CHARGE (continuous, kWh)
# -----------------------------------------------------------------------------
# soc[i,t] = state of charge of the battery of electric truck slot i at time t
#
# Dynamics (SOC equation):
#   soc[i,t+1] = soc[i,t] + power[i,t] * INTERVAL_HOURS - energy_use[i,t]
#
# Where:
#   - power[i,t] * 0.25 = energy charged in 15 minutes
#   - energy_use[i,t] = energy used during a tour
#
# Bounds:
#   - soc >= 0 (never a negative charge)
#   - soc <= battery_cap[i] (never more than the capacity)
soc = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        soc[i, t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"soc_{i}_{t}")

# -----------------------------------------------------------------------------
# power[i,t] - CHARGING POWER (continuous, kW)
# -----------------------------------------------------------------------------
# power[i,t] = charging power of electric truck slot i at time t
#
# Bounds:
#   - power >= 0 (no discharge possible, energy is used only on tour)
#   - power <= max_charge_power[i] (limited by the truck)
#   - power <= spot_charger_power[s] (limited by the charger)
#   - total power at one charger <= charger power (power sharing)
#
# Charging is possible only if:
#   - at_depot[i,t] = 1 (truck at the depot)
#   - at_spot[i,s,t] = 1 for one spot s (truck at a charging spot)
power = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        power[i, t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"pow_{i}_{t}")

# -----------------------------------------------------------------------------
# at_depot[i,t] - IS THE TRUCK AT THE DEPOT? (binary)
# -----------------------------------------------------------------------------
# at_depot[i,t] = 1 if electric truck slot i is at the depot at time t
# at_depot[i,t] = 0 if electric truck slot i is on tour
#
# at_depot = etruck_active AND NOT on_any_tour
# (only active electric trucks can be "at the depot", and only while none of their tours is running)
at_depot = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        at_depot[i, t] = model.addVar(vtype=GRB.BINARY, name=f"dep_{i}_{t}")

# -----------------------------------------------------------------------------
# spot_active[s] - DOES THIS CHARGING SPOT EXIST? (binary)
# -----------------------------------------------------------------------------
# spot_active[s] = 1 if spot s belongs to a charger that was bought
# spot_active[s] = 0 if no charger is installed at this position
#
# Mapping: Spots 0-1 = charger position 0
#          Spots 2-3 = charger position 1
#          Spots 4-5 = charger position 2
spot_active = {}
for s in range(MAX_TOTAL_SPOTS):
    spot_active[s] = model.addVar(vtype=GRB.BINARY, name=f"sa_{s}")

# -----------------------------------------------------------------------------
# at_spot[i,s,t] - IS THE TRUCK AT THIS CHARGING SPOT? (binary)
# -----------------------------------------------------------------------------
# at_spot[i,s,t] = 1 if electric truck slot i is plugged in at spot s at time t
# at_spot[i,s,t] = 0 otherwise
#
# Constraints:
#   - sum over s for fixed i,t <= at_depot[i,t] (at most one spot, and only at the depot)
#   - sum over i for fixed s,t <= spot_active[s] (at most 1 truck per spot)
#
# Note: A truck can be at the depot without being at a spot (parking without charging)
at_spot = {}
for i in range(n):
    for s in range(MAX_TOTAL_SPOTS):
        for t in range(TIME_INTERVALS):
            at_spot[i, s, t] = model.addVar(vtype=GRB.BINARY, name=f"as_{i}_{s}_{t}")

# -----------------------------------------------------------------------------
# spot_charger_power[s] - CHARGER POWER FOR THIS SPOT (continuous, kW)
# -----------------------------------------------------------------------------
# spot_charger_power[s] = maximum power of the charger that spot s belongs to
#
# It depends on charger_type_at_pos and is calculated in the model:
#   spot_charger_power[0] = power of the charger at position 0
#   spot_charger_power[1] = power of the charger at position 0 (same charger)
#   spot_charger_power[2] = power of the charger at position 1
#   ...
#
# Important: Both spots of a charger share its power (power sharing).
spot_charger_power = {}
for s in range(MAX_TOTAL_SPOTS):
    spot_charger_power[s] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"scp_{s}")

# -----------------------------------------------------------------------------
# grid_load[t] - TOTAL GRID LOAD (continuous, kW)
# -----------------------------------------------------------------------------
# grid_load[t] = total charging power of all electric trucks at time t
#              = sum(power[i,t] for all i)
#
# Used for:
#   - Peak load: the highest grid_load[t] over all t
#   - Charts: grid load profile over the day
grid_load = {}
for t in range(TIME_INTERVALS):
    grid_load[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"grid_{t}")

model.update()

var_count = model.NumVars
print(f"      Total number of variables: {var_count}")

# =============================================================================
# STRATEGIC CONSTRAINTS - conditions for the fleet mix and the tour assignment
# =============================================================================
# These constraints make sure that:
# 1. Every tour is assigned to exactly one truck type
# 2. Tour chains are consistent (same type, no overlap)
# 3. The number of trucks is counted correctly
# 4. The number of chargers stays within its limit

print("[3/7] Creating strategic constraints...")

# -----------------------------------------------------------------------------
# CONSTRAINT: TOUR ASSIGNMENT (exactly one type per tour)
# -----------------------------------------------------------------------------
# Formula: Σ_t w[i,t] = 1  for all i
# Meaning: Every tour must be driven by exactly one truck type
#          (not by none, not by several)
for i in range(n):
    model.addConstr(quicksum(w[i, t] for t in TRUCK_TYPES) == 1, name=f"tour_assign_{i}")

# -----------------------------------------------------------------------------
# CONSTRAINT: TOUR CHAINING (at most 1 successor)
# -----------------------------------------------------------------------------
# Formula: Σ_j x[i,j] <= 1  for all i
# Meaning: Every tour can have at most one direct successor
#          (directly after tour i a truck drives at most one tour j)
for i in range(n):
    successors = [x[i, j] for j in range(n) if (i, j) in x]
    if successors:
        model.addConstr(quicksum(successors) <= 1, name=f"max_succ_{i}")

# -----------------------------------------------------------------------------
# CONSTRAINT: ORIGIN OF A TOUR (either first tour OR has a predecessor)
# -----------------------------------------------------------------------------
# Formula: y[j] + Σ_i x[i,j] = 1  for all j
# Meaning: Every tour EITHER:
#          - is the first tour of a truck (y[j] = 1), OR
#          - has exactly one predecessor (x[i,j] = 1 for exactly one i)
#
# Without a compatible predecessor it must be a first tour.
for j in range(n):
    predecessors = [x[i, j] for i in range(n) if (i, j) in x]
    if predecessors:
        model.addConstr(y[j] + quicksum(predecessors) == 1, name=f"pred_{j}")
    else:
        # No predecessor possible -> must be a first tour
        model.addConstr(y[j] == 1, name=f"first_{j}")

# -----------------------------------------------------------------------------
# CONSTRAINT: TYPE CONSISTENCY (chained tours have the same type)
# -----------------------------------------------------------------------------
# Formula: x[i,j] <= w[i,t] - w[j,t] + 1  AND
#          x[i,j] <= w[j,t] - w[i,t] + 1  for all i,j,t
#
# Meaning: If tours i and j are chained (x[i,j] = 1), both must
#          have the same type (w[i,t] = w[j,t] for all t)
#
# Proof by contradiction:
#   If x[i,j]=1 and w[i,t]=1, w[j,t]=0:
#   -> chain_a: 1 <= 1 - 0 + 1 = 2 ✓
#   -> chain_b: 1 <= 0 - 1 + 1 = 0 ✗ (constraint violated)
for i in range(n):
    for j in range(n):
        if (i, j) in x:
            for t in TRUCK_TYPES:
                model.addConstr(x[i, j] <= w[i, t] - w[j, t] + 1, name=f"chain_a_{i}_{j}_{t}")
                model.addConstr(x[i, j] <= w[j, t] - w[i, t] + 1, name=f"chain_b_{i}_{j}_{t}")

# -----------------------------------------------------------------------------
# CONSTRAINT: TRUCK COUNT (number per type)
# -----------------------------------------------------------------------------
# Auxiliary variable: start_type[i,t] = y[i] AND w[i,t]
#                     = 1 if tour i is the first tour of a truck of type t
#
# Linearization of "AND" with three constraints:
#   start_type <= y[i]       (if y=0, then start_type=0)
#   start_type <= w[i,t]     (if w=0, then start_type=0)
#   start_type >= y + w - 1  (if y=1 and w=1, then start_type>=1)
#
# Then: num_trucks_type[t] = Σ_i start_type[i,t]
start_type = {}
for i in range(n):
    for t in TRUCK_TYPES:
        start_type[i, t] = model.addVar(vtype=GRB.BINARY, name=f"st_{i}_{t}")
        model.addConstr(start_type[i, t] <= y[i], name=f"st_a_{i}_{t}")
        model.addConstr(start_type[i, t] <= w[i, t], name=f"st_b_{i}_{t}")
        model.addConstr(start_type[i, t] >= y[i] + w[i, t] - 1, name=f"st_c_{i}_{t}")

for t in TRUCK_TYPES:
    model.addConstr(num_trucks_type[t] >= quicksum(start_type[i, t] for i in range(n)), name=f"min_trucks_{t}")

# -----------------------------------------------------------------------------
# CONSTRAINT: MAXIMUM NUMBER OF CHARGERS
# -----------------------------------------------------------------------------
# Σ z[c] <= MAX_CHARGERS (at most 3 chargers)
model.addConstr(quicksum(z[ct] for ct in CHARGER_TYPES) <= MAX_CHARGERS, name="max_chargers")

# -----------------------------------------------------------------------------
# CONSTRAINT: AT LEAST 1 CHARGER IF THERE ARE ELECTRIC TRUCKS
# -----------------------------------------------------------------------------
# Logic: uses_etruck = 1 if at least one electric truck is bought
#        Then Σ z[c] >= 1 must hold
#
# Trick: uses_etruck >= num_trucks_type[et] / 100
#        -> If num_trucks_type[et] >= 1, then uses_etruck >= 0.01 -> uses_etruck = 1
for et in ETRUCK_TYPES:
    model.addConstr(uses_etruck >= num_trucks_type[et] / 100, name=f"use_et_{et}")
model.addConstr(quicksum(z[ct] for ct in CHARGER_TYPES) >= uses_etruck, name="min_chargers")

model.update()

# =============================================================================
# LINK BETWEEN STRATEGIC AND OPERATIONAL VARIABLES
# =============================================================================
# This section links the strategic decisions (fleet mix)
# with the operational variables (SOC, power, spot assignment).
#
# Key idea: Every tour i that is the first tour of an electric truck
# defines an "electric truck slot" with its own SOC profile, charging power, etc.

print("[4/7] Linking strategic and operational decisions...")

# -----------------------------------------------------------------------------
# CONSTRAINT: ACTIVATION OF AN ELECTRIC TRUCK SLOT
# -----------------------------------------------------------------------------
# Logic: etruck_active[i] = y[i] AND (w[i,et1] OR w[i,et2] OR ...)
#        = 1 if tour i is the first tour of an electric truck
#        = 0 if tour i does not start an electric truck chain
#
# Linearization:
#   etruck_active <= y[i]                              (if y=0, then ea=0)
#   etruck_active <= Σ_{et} w[i,et]                    (if all w=0, then ea=0)
#   etruck_active >= y[i] + Σ_{et} w[i,et] - 1         (if y=1 and one w=1, then ea>=1)
for i in range(n):
    model.addConstr(etruck_active[i] <= y[i], name=f"ea_y_{i}")
    model.addConstr(etruck_active[i] <= quicksum(w[i, et] for et in ETRUCK_TYPES), name=f"ea_et_{i}")
    model.addConstr(etruck_active[i] >= y[i] + quicksum(w[i, et] for et in ETRUCK_TYPES) - 1, name=f"ea_comb_{i}")

    # -------------------------------------------------------------------------
    # CONSTRAINT: ELECTRIC TRUCK TYPE OF A SLOT
    # -------------------------------------------------------------------------
    # Logic: etruck_type[i,et] = etruck_active[i] AND w[i,et]
    #        = 1 if slot i is active AND tour i is driven by type et
    #
    # This gives the type of the electric truck in slot i:
    #   - Battery capacity (soc_max_kWh)
    #   - Maximum charging power (max_power)
    #   - Consumption (avg_energy_kWh_per_100km)
    for et in ETRUCK_TYPES:
        model.addConstr(etruck_type[i, et] <= etruck_active[i], name=f"ett_a_{i}_{et}")
        model.addConstr(etruck_type[i, et] <= w[i, et], name=f"ett_b_{i}_{et}")
        model.addConstr(etruck_type[i, et] >= etruck_active[i] + w[i, et] - 1, name=f"ett_c_{i}_{et}")

    # -------------------------------------------------------------------------
    # CONSTRAINT: EXACTLY ONE TYPE IF ACTIVE
    # -------------------------------------------------------------------------
    # Formula: Σ_{et} etruck_type[i,et] = etruck_active[i]
    # Meaning: If the slot is active (=1), exactly one type is active
    #          If the slot is not active (=0), no type is active
    model.addConstr(quicksum(etruck_type[i, et] for et in ETRUCK_TYPES) == etruck_active[i], name=f"one_type_{i}")

# =============================================================================
# DEPOT PRESENCE CONSTRAINTS - when is an electric truck at the depot?
# =============================================================================
# For every electric truck slot and every interval, this section determines
# whether the truck is at the depot (and can charge there) or on tour.
#
# Main logic:
#   at_depot[i,t] = etruck_active[i] AND NOT on_any_tour[i,t]
#
# Here, on_any_tour[i,t] = 1 if any tour in the chain of slot i
# is active at time t.

print("[5/7] Creating depot presence constraints...")

# -----------------------------------------------------------------------------
# AUXILIARY VARIABLE: on_any_tour[i,t] - is the truck on any tour?
# -----------------------------------------------------------------------------
# on_any_tour[i,t] = 1 if electric truck slot i is on a tour at time t
# on_any_tour[i,t] = 0 if electric truck slot i is at the depot at time t
on_any_tour = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        on_any_tour[i, t] = model.addVar(vtype=GRB.BINARY, name=f"oat_{i}_{t}")

# -----------------------------------------------------------------------------
# AUXILIARY VARIABLE: tour_in_chain[i,j] - does tour j belong to the chain of slot i?
# -----------------------------------------------------------------------------
# An electric truck slot i defines a "chain" of tours that are all driven by
# the same physical truck.
#
# Example: Slot i starts with tour i=3, then tour 7 follows (x[3,7]=1),
#          then tour 12 (x[7,12]=1)
#          -> tour_in_chain[3,3] = 1 (first tour)
#          -> tour_in_chain[3,7] = 1 (chained by x[3,7])
#          -> tour_in_chain[3,12] = 1 (chained by x[7,12])
tour_in_chain = {}
for i in range(n):
    for j in range(n):
        tour_in_chain[i, j] = model.addVar(vtype=GRB.BINARY, name=f"tic_{i}_{j}")

# -----------------------------------------------------------------------------
# CONSTRAINT: A TOUR BELONGS TO ITS OWN CHAIN
# -----------------------------------------------------------------------------
# Formula: tour_in_chain[i,i] = etruck_active[i]
# Meaning: Tour i belongs to its own chain if slot i is active
for i in range(n):
    model.addConstr(tour_in_chain[i, i] == etruck_active[i], name=f"tic_self_{i}")

# -----------------------------------------------------------------------------
# CONSTRAINT: CONTINUATION OF A CHAIN (transitive)
# -----------------------------------------------------------------------------
# Logic: Tour j belongs to the chain of slot i if:
#        1. Slot i is active (etruck_active[i] = 1)
#        2. The chain contains a predecessor k (tour_in_chain[i,k] = 1)
#           AND k is directly chained with j (x[k,j] = 1)
#
# Formula: tour_in_chain[i,j] >= tour_in_chain[i,k] + x[k,j] - 1
#          for all k for which x[k,j] exists
#
# Also: tour_in_chain[i,j] <= etruck_active[i] (only if the slot is active)
for i in range(n):
    for j in range(n):
        if i != j:
            # Possible only if the slot is active
            model.addConstr(tour_in_chain[i, j] <= etruck_active[i], name=f"tic_act_{i}_{j}")

            # Transitive chain logic
            predecessors = [(k, j) for k in range(n) if (k, j) in x]
            if predecessors:
                for k, _ in predecessors:
                    # If k is in the chain and x[k,j]=1, then j is in the chain
                    model.addConstr(tour_in_chain[i, j] >= tour_in_chain[i, k] + x[k, j] - 1,
                                   name=f"tic_chain_{i}_{k}_{j}")

# -----------------------------------------------------------------------------
# CONSTRAINT: NO TOUR IN MORE THAN ONE CHAIN (upper bound)
# -----------------------------------------------------------------------------
# Formula: Σ_i tour_in_chain[i,j] = Σ_{et} w[j,et]  for all j
#
# Meaning: Every tour j belongs to exactly as many electric truck chains
#          as there are electric truck types that drive it (0 or 1).
#   - If tour j is driven by a diesel truck: Σ w[j,et] = 0 → no chain
#   - If tour j is driven by an electric truck: Σ w[j,et] = 1 → exactly one chain
#
# This constraint keeps a tour from being assigned by mistake to several
# electric truck chains (mathematical completeness).
for j in range(n):
    model.addConstr(
        quicksum(tour_in_chain[i, j] for i in range(n)) == quicksum(w[j, et] for et in ETRUCK_TYPES),
        name=f"tic_unique_{j}"
    )

# -----------------------------------------------------------------------------
# CONSTRAINT: CALCULATION OF ON_ANY_TOUR
# -----------------------------------------------------------------------------
# Logic: on_any_tour[i,t] = OR over all j: (tour_in_chain[i,j] AND tour_active[j][t])
#
# Linearization of the OR:
#   on_any_tour[i,t] <= Σ_j tour_in_chain[i,j] * tour_active[j][t]  (upper bound)
#   on_any_tour[i,t] >= tour_in_chain[i,j]  for all j with tour_active[j][t]=1  (lower bound)
#
# Note: tour_active[j][t] is a constant (from the matrix), not a variable.
for i in range(n):
    for t in range(TIME_INTERVALS):
        # Only look at tours that are active at time t (constant, not a variable)
        active_tours_at_t = [tour_in_chain[i, j] for j in range(n) if tour_active[j][t] == 1]
        if active_tours_at_t:
            # Upper bound: if no tour of the chain is active, then on_any_tour=0
            model.addConstr(on_any_tour[i, t] <= quicksum(active_tours_at_t), name=f"oat_ub_{i}_{t}")
            # Lower bound: if any tour of the chain is active, then on_any_tour=1
            for j in range(n):
                if tour_active[j][t] == 1:
                    model.addConstr(on_any_tour[i, t] >= tour_in_chain[i, j], name=f"oat_lb_{i}_{t}_{j}")
        else:
            # No tour is active at this time -> on_any_tour=0
            model.addConstr(on_any_tour[i, t] == 0, name=f"oat_zero_{i}_{t}")

# -----------------------------------------------------------------------------
# CONSTRAINT: CALCULATION OF AT_DEPOT
# -----------------------------------------------------------------------------
# Logic: at_depot[i,t] = etruck_active[i] AND NOT on_any_tour[i,t]
#
# Linearization:
#   at_depot <= etruck_active[i]           (only active slots can be at the depot)
#   at_depot <= 1 - on_any_tour[i,t]       (not at the depot while on tour)
#   at_depot >= etruck_active - on_any_tour (if active and not on tour -> at the depot)
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(at_depot[i, t] <= etruck_active[i], name=f"dep_act_{i}_{t}")
        model.addConstr(at_depot[i, t] <= 1 - on_any_tour[i, t], name=f"dep_tour_{i}_{t}")
        model.addConstr(at_depot[i, t] >= etruck_active[i] - on_any_tour[i, t], name=f"dep_comb_{i}_{t}")

model.update()

# =============================================================================
# SOC DYNAMICS CONSTRAINTS - state of charge of the battery over time
# =============================================================================
# This section models how the state of charge (SOC) develops over time:
#
# BASIC EQUATION (for every electric truck slot i and every time step t):
#   soc[i, t+1] = soc[i, t] + power[i, t] * INTERVAL_HOURS - energy_use[i, t]
#
# Where:
#   - soc[i,t]: state of charge of the battery in kWh
#   - power[i,t]: charging power in kW
#   - INTERVAL_HOURS: 0.25 h (15 minutes)
#   - energy_use[i,t]: energy used during a tour (in kWh)
#
# Important: The equation is cyclic: soc[i,0] = soc[i,95] + ... (24-hour cycle)

print("[6/7] Creating SOC dynamics constraints...")

# -----------------------------------------------------------------------------
# BATTERY CAPACITY AND MAX. CHARGING POWER PER SLOT (expressions, not variables)
# -----------------------------------------------------------------------------
# battery_cap[i] := Σ etruck_type[i,et] × soc_max_kWh[et]
# max_charge_power[i] := Σ etruck_type[i,et] × max_power[et]
#
# Note: These are defined as expressions, not as variables.
# This is mathematically cleaner, because they are derived values.
battery_cap = {}
max_charge_power = {}
for i in range(n):
    battery_cap[i] = quicksum(etruck_type[i, et] * truck_data[et]['soc_max_kWh'] for et in ETRUCK_TYPES)
    max_charge_power[i] = quicksum(etruck_type[i, et] * truck_data[et]['max_power'] for et in ETRUCK_TYPES)

# -----------------------------------------------------------------------------
# ENERGY USED PER INTERVAL - consumption during tours
# -----------------------------------------------------------------------------
# energy_use[i,t] = energy that electric truck slot i uses in interval t (kWh)
#
# Calculation (complex, because it is a product of 3 factors):
#   energy_use[i,t] = Σ_j Σ_{et} tour_in_chain[i,j] * etruck_type[i,et] * energy_per_interval[j][et]
#
# Where:
#   - tour_in_chain[i,j] = 1 if tour j belongs to the chain of slot i
#   - etruck_type[i,et] = 1 if slot i is of type et
#   - energy_per_interval[j][et] = energy used per interval if type et drives tour j
#
# LINEARIZATION: tour_in_chain and etruck_type are both binary, so
# an auxiliary variable aux can model their product:
#   aux = tour_in_chain[i,j] * etruck_type[i,et]
# with the standard conditions: aux <= a, aux <= b, aux >= a + b - 1
energy_use = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        energy_use[i, t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"eu_{i}_{t}")

        # Collect all combinations (tour j, type et) where tour j is active at time t
        consumption_terms = []
        for j in range(n):
            if tour_active[j][t] == 1:
                for et in ETRUCK_TYPES:
                    # The product tour_in_chain * etruck_type is needed here
                    # (it is linearized below)
                    pass

        # Full linearization: create auxiliary variables for every product
        for et in ETRUCK_TYPES:
            for j in range(n):
                if tour_active[j][t] == 1:
                    consumption_terms.append((tour_in_chain[i, j], etruck_type[i, et],
                                             tour_energy_per_interval[j][et]))

        # Linearization of the product terms
        if consumption_terms:
            energy_use_terms = []
            for idx, (tic_var, et_var, coef) in enumerate(consumption_terms):
                # aux = tic_var * et_var (both binary)
                aux = model.addVar(vtype=GRB.BINARY, name=f"aux_eu_{i}_{t}_{idx}")
                model.addConstr(aux <= tic_var, name=f"aux_a_{i}_{t}_{idx}")
                model.addConstr(aux <= et_var, name=f"aux_b_{i}_{t}_{idx}")
                model.addConstr(aux >= tic_var + et_var - 1, name=f"aux_c_{i}_{t}_{idx}")
                energy_use_terms.append(aux * coef)

            model.addConstr(energy_use[i, t] == quicksum(energy_use_terms), name=f"eu_def_{i}_{t}")
        else:
            model.addConstr(energy_use[i, t] == 0, name=f"eu_zero_{i}_{t}")

# -----------------------------------------------------------------------------
# CONSTRAINT: SOC BOUNDS
# -----------------------------------------------------------------------------
# Formulas:
#   1. soc[i,t] >= 0  (already set by lb=0)
#   2. soc[i,t] <= battery_cap[i]  (never more than the battery holds)
#   3. soc[i,t] <= BIG_M_SOC * etruck_active[i]  (SOC = 0 if the slot is not active)
#
# Constraint 3 is important: inactive slots have no physical truck,
# so their SOC must be 0. BIG_M_SOC > largest battery capacity.
for i in range(n):
    for t in range(TIME_INTERVALS):
        # SOC <= battery capacity
        model.addConstr(soc[i, t] <= battery_cap[i], name=f"soc_ub_{i}_{t}")
        # SOC = 0 if the slot is not active (no physical truck)
        model.addConstr(soc[i, t] <= BIG_M_SOC * etruck_active[i], name=f"soc_act_{i}_{t}")

# -----------------------------------------------------------------------------
# CONSTRAINT: SOC DYNAMICS (state equation)
# -----------------------------------------------------------------------------
# Core equation of the optimization: the energy balance of the battery.
#
# Formula: soc[i, t+1] = soc[i, t] + power[i, t] * Δt - energy_use[i, t]
#
# Where:
#   - soc[i,t]: state of charge at the start of interval t [kWh]
#   - power[i,t]: charging power during interval t [kW]
#   - Δt = INTERVAL_HOURS = 0.25 h (15 min)
#   - energy_use[i,t]: energy used during interval t [kWh]
#
# Example: soc=100 kWh, power=200 kW, energy_use=0, Δt=0.25 h
#          -> soc_next = 100 + 200*0.25 - 0 = 150 kWh
for i in range(n):
    for t in range(TIME_INTERVALS - 1):
        model.addConstr(
            soc[i, t + 1] == soc[i, t] + power[i, t] * INTERVAL_HOURS - energy_use[i, t],
            name=f"soc_dyn_{i}_{t}"
        )

    # -------------------------------------------------------------------------
    # CYCLIC CONDITION (the day is a cycle)
    # -------------------------------------------------------------------------
    # The day repeats itself: soc[i, 0] = soc[i, 95] + energy charged - energy used
    #
    # This makes sure that there is enough charge at the end of the day (23:45)
    # to start again on the next day (00:00).
    # Without this condition the solver could "cheat": start with a full
    # battery and end with an empty one.
    model.addConstr(
        soc[i, 0] == soc[i, TIME_INTERVALS - 1] + power[i, TIME_INTERVALS - 1] * INTERVAL_HOURS - energy_use[i, TIME_INTERVALS - 1],
        name=f"soc_cyclic_{i}"
    )

# Note: No constraint has to set the SOC to 0 - the cyclic condition (above)
# already makes sure that energy charged = energy used over the day.

# -----------------------------------------------------------------------------
# CONSTRAINT: MINIMUM SOC AT THE START OF A TOUR
# -----------------------------------------------------------------------------
# At the start of a tour the battery must hold enough energy for the whole tour.
#
# Formula: If tour j belongs to the chain of slot i AND slot i is of type et:
#          soc[i, start_t] >= energy_consumption[j][et]
#
# Note: There is no extra buffer. The solver may discharge the truck down to 0.
#
# LINEARIZATION: product of two binary variables (tour_in_chain, etruck_type)
for i in range(n):
    for j in range(n):
        start_t = routes[j]['start_interval']
        for et in ETRUCK_TYPES:
            # Energy needed = consumption of the tour with this truck type
            min_soc_needed = energy_consumption[j][et]

            # aux_min = tour_in_chain[i,j] AND etruck_type[i,et]
            # Linearization: aux <= a, aux <= b, aux >= a + b - 1
            aux_min = model.addVar(vtype=GRB.BINARY, name=f"aux_min_{i}_{j}_{et}")
            model.addConstr(aux_min <= tour_in_chain[i, j], name=f"amin_a_{i}_{j}_{et}")
            model.addConstr(aux_min <= etruck_type[i, et], name=f"amin_b_{i}_{j}_{et}")
            model.addConstr(aux_min >= tour_in_chain[i, j] + etruck_type[i, et] - 1, name=f"amin_c_{i}_{j}_{et}")

            # soc >= min_soc_needed if aux_min = 1 (the tour belongs to the slot and has type et)
            model.addConstr(soc[i, start_t] >= min_soc_needed * aux_min, name=f"min_soc_{i}_{j}_{et}")

# -----------------------------------------------------------------------------
# CONSTRAINT: CHARGING ONLY AT THE DEPOT
# -----------------------------------------------------------------------------
# Formula: power[i,t] <= max_charge_power[i] * at_depot[i,t]
#
# Meaning: A truck can charge only while it is at the depot (not on tour).
# If at_depot = 0: power <= 0 (no charging)
# If at_depot = 1: power <= max_charge_power (charging possible)
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(power[i, t] <= max_charge_power[i] * at_depot[i, t], name=f"pow_depot_{i}_{t}")

model.update()

# =============================================================================
# SPOT ASSIGNMENT AND CHARGER POWER CONSTRAINTS
# =============================================================================
# This section models:
# 1. Which chargers are installed at which positions
# 2. Which spots belong to which chargers
# 3. How the power is shared between spots (power sharing)
# 4. When each electric truck is at which spot
#
# Important: Every charger has 2 spots that share its power.
# If both spots are occupied, the two trucks split the power between them.

print("[7/7] Creating spot assignment and power sharing constraints...")

# =============================================================================
# DYNAMIC MAPPING OF CHARGERS TO POSITIONS
# =============================================================================
# PROBLEM: The solver decides dynamically which chargers are bought.
#          We cannot know in advance whether a 50 kW, 200 kW or 400 kW
#          charger is at position 0.
#
# SOLUTION: charger_type_at_pos[k, ct] = 1 if charger type ct is at position k
#           Position k then has spots 2*k and 2*k+1 with the power of ct.

print("      Dynamic mapping of chargers to positions...")

# -----------------------------------------------------------------------------
# VARIABLE: CHARGER TYPE PER POSITION
# -----------------------------------------------------------------------------
# charger_type_at_pos[k, ct] = 1 if charger type ct is installed at position k
#
# Example: z['DC-200'] = 1, z['DC-50'] = 2
#          Possible assignment:
#          - Position 0: DC-200 (charger_type_at_pos[0,'DC-200'] = 1)
#          - Position 1: DC-50  (charger_type_at_pos[1,'DC-50'] = 1)
#          - Position 2: DC-50  (charger_type_at_pos[2,'DC-50'] = 1)
charger_type_at_pos = {}
for k in range(MAX_CHARGERS):
    for ct in CHARGER_TYPES:
        charger_type_at_pos[k, ct] = model.addVar(vtype=GRB.BINARY, name=f"ct_pos_{k}_{ct}")

    # -------------------------------------------------------------------------
    # CONSTRAINT: AT MOST ONE CHARGER TYPE PER POSITION
    # -------------------------------------------------------------------------
    # Formula: Σ_{ct} charger_type_at_pos[k, ct] <= 1
    # Meaning: Every position has at most one charger (or none)
    model.addConstr(
        quicksum(charger_type_at_pos[k, ct] for ct in CHARGER_TYPES) <= 1,
        name=f"one_type_pos_{k}"
    )

# -----------------------------------------------------------------------------
# CONSTRAINT: ASSIGNED POSITIONS = NUMBER OF CHARGERS
# -----------------------------------------------------------------------------
# Formula: Σ_k charger_type_at_pos[k, ct] = z[ct]
# Meaning: The number of positions with type ct must be equal to
#          the number z[ct] of chargers bought.
#
# Example: z['DC-50'] = 2
#          -> charger_type_at_pos[k,'DC-50'] = 1 for exactly 2 positions
for ct in CHARGER_TYPES:
    model.addConstr(
        quicksum(charger_type_at_pos[k, ct] for k in range(MAX_CHARGERS)) == z[ct],
        name=f"z_link_{ct}"
    )

# -----------------------------------------------------------------------------
# CONSTRAINT: SPOT POWER AND SPOT ACTIVATION
# -----------------------------------------------------------------------------
# Mapping: Position k has spots 2*k and 2*k+1
#          Position 0 -> Spots 0, 1
#          Position 1 -> Spots 2, 3
#          Position 2 -> Spots 4, 5
#
# The power of a spot is the power of the charger at this position.
# Both spots of a position have the same charger power (they share it)
for k in range(MAX_CHARGERS):
    s1 = k * 2      # First spot of this position (e.g. spot 0 for position 0)
    s2 = k * 2 + 1  # Second spot of this position (e.g. spot 1 for position 0)

    # Charger power at this position = sum(type[k,ct] * power[ct])
    # Exactly one type = 1 (or none), so the result is the right power
    current_power = quicksum(
        charger_type_at_pos[k, ct] * charger_data[ct]['max_power']
        for ct in CHARGER_TYPES
    )

    # Both spots get the same charger power (for the power sharing constraint)
    model.addConstr(spot_charger_power[s1] == current_power, name=f"scp_pos_{k}_a")
    model.addConstr(spot_charger_power[s2] == current_power, name=f"scp_pos_{k}_b")

    # A spot is active only if there is a charger at the position
    # has_charger_at_pos = 1 if any type is at position k
    has_charger_at_pos = quicksum(charger_type_at_pos[k, ct] for ct in CHARGER_TYPES)
    model.addConstr(spot_active[s1] == has_charger_at_pos, name=f"sa_pos_{k}_a")
    model.addConstr(spot_active[s2] == has_charger_at_pos, name=f"sa_pos_{k}_b")

# -----------------------------------------------------------------------------
# CONSTRAINT: SPOT CAPACITY (at most 1 truck per spot)
# -----------------------------------------------------------------------------
# Formula: Σ_i at_spot[i, s, t] <= spot_active[s]
# Meaning: At most 1 truck can be at a spot at any time.
#          Also: no truck at inactive spots (spot_active=0 -> no trucks)
for s in range(MAX_TOTAL_SPOTS):
    for t in range(TIME_INTERVALS):
        model.addConstr(quicksum(at_spot[i, s, t] for i in range(n)) <= spot_active[s],
                       name=f"spot_cap_{s}_{t}")

# -----------------------------------------------------------------------------
# CONSTRAINT: A TRUCK AT NO MORE THAN ONE SPOT
# -----------------------------------------------------------------------------
# Formula: Σ_s at_spot[i, s, t] <= at_depot[i, t]
# Meaning: Every truck can be at no more than one spot at any time.
#          Also: only trucks at the depot can be at a spot.
#
# Note: A truck can be at the depot without being at a spot (parking)
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(quicksum(at_spot[i, s, t] for s in range(MAX_TOTAL_SPOTS)) <= at_depot[i, t],
                       name=f"one_spot_{i}_{t}")

# -----------------------------------------------------------------------------
# CONSTRAINT: NO SPOT SWITCH WITHIN THE SAME CHARGER
# -----------------------------------------------------------------------------
# PROBLEM: Both spots of a charger share its power (power sharing).
#          So a switch between spots s1 and s2 of the same charger makes
#          no physical difference - it is the same hardware.
#
# SOLUTION: Keep a truck from switching from one spot to the other spot
#           of the same charger while it stays at the depot.
#
# Formula: at_spot[i, s1, t] + at_spot[i, s2, t_next] + at_depot[i, t_next] <= 2
# Meaning: If a truck is at spot s1 AND still at the depot in the next interval,
#          it must not be at spot s2 (the other spot of the same charger).
#
# EXCEPTION: If the truck leaves for a tour (at_depot=0), the constraint is met.
#            After its return it can be plugged in at another spot.

print("      Creating constraint: no spot switch within the same charger...")

same_charger_constraint_count = 0
for k in range(MAX_CHARGERS):
    s1 = k * 2      # First spot of charger k
    s2 = k * 2 + 1  # Second spot of charger k

    for i in range(n):
        for t in range(TIME_INTERVALS):
            t_next = (t + 1) % TIME_INTERVALS  # Wrap around for the 24-hour cycle

            # Prevent the switch s1 -> s2
            model.addConstr(
                at_spot[i, s1, t] + at_spot[i, s2, t_next] + at_depot[i, t_next] <= 2,
                name=f"no_switch_s1s2_{k}_{i}_{t}"
            )

            # Prevent the switch s2 -> s1
            model.addConstr(
                at_spot[i, s2, t] + at_spot[i, s1, t_next] + at_depot[i, t_next] <= 2,
                name=f"no_switch_s2s1_{k}_{i}_{t}"
            )

            same_charger_constraint_count += 2

print(f"      Spot switch constraints: {same_charger_constraint_count} (prevent switches within a charger)")

# -----------------------------------------------------------------------------
# CONSTRAINT: CHARGING ONLY AT A SPOT
# -----------------------------------------------------------------------------
# Formula: power[i, t] <= BIG_M_POWER * Σ_s at_spot[i, s, t]
# Meaning: Charging power > 0 only if the truck is at a spot.
#
# Together with the earlier constraint: charging = at the depot AND at a spot
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(power[i, t] <= BIG_M_POWER * quicksum(at_spot[i, s, t] for s in range(MAX_TOTAL_SPOTS)),
                       name=f"pow_spot_{i}_{t}")

# =============================================================================
# NIGHT RULE: no staff for re-plugging (18:00-06:00)
# =============================================================================
# BUSINESS RULE: No staff is at the depot at night (18:00-06:00).
# This means: nobody can plug in or unplug charging cables or move trucks.
#
# CONSEQUENCE for the optimization:
# - A truck that is at a spot at night must stay there
# - A truck that is not at a spot at night cannot be plugged in before 06:00
#
# TWO OPTIONS for every truck when the night begins:
#   Option 1: Park without charging -> stays without a spot until 06:00
#   Option 2: Plug in right away -> must stay at the spot until its tour starts or until 06:00

print("[7b/7] Creating night rule constraints...")

# -----------------------------------------------------------------------------
# DEFINITION OF THE NIGHT INTERVALS
# -----------------------------------------------------------------------------
# Night = no staff = 18:00 to 06:00
# In intervals:
#   - 72 to 95: 18:00-23:45 (evening)
#   - 0 to 23:  00:00-05:45 (night/morning)
#
# Important: The step 05:45 -> 06:00 (interval 23 -> 24) is not restricted.
#            At 06:00 the staff is there and can re-plug.

print("      Night rule: no staff at the depot from 18:00 to 06:00...")

night_intervals = list(range(NIGHT_START, TIME_INTERVALS)) + list(range(0, NIGHT_END))

night_constraint_count = 0
for i in range(n):
    for s in range(MAX_TOTAL_SPOTS):
        for t in night_intervals:
            # Next interval with wrap-around (95+1 -> 0)
            t_next = (t + 1) % TIME_INTERVALS

            # EXCEPTION: The step to DAY_START (06:00) is free.
            # Staff is back from here on -> no restriction
            if t_next == DAY_START:
                continue

            # -----------------------------------------------------------------
            # CONSTRAINT: NO UNPLUGGING AT NIGHT (without a departure)
            # -----------------------------------------------------------------
            # Formula: at_spot[i,s,t] <= at_spot[i,s,t_next] + on_any_tour[i,t_next]
            # Meaning: If a truck is at the spot at time t (at_spot=1),
            #          it must also be at the spot at time t+1 (at_spot=1)
            #          OR leave for a tour (on_any_tour=1).
            #
            # Prevents: unplugging and parking at the depot (without staff)
            model.addConstr(
                at_spot[i, s, t] <= at_spot[i, s, t_next] + on_any_tour[i, t_next],
                name=f"no_unplug_{i}_{s}_{t}"
            )

            # -----------------------------------------------------------------
            # CONSTRAINT: NO PLUGGING IN AT NIGHT (without an arrival)
            # -----------------------------------------------------------------
            # Formula: at_spot[i,s,t_next] <= at_spot[i,s,t] + on_any_tour[i,t]
            # Meaning: If a truck is at the spot at time t+1,
            #          it must already have been at the spot at time t
            #          OR have just returned from a tour.
            #
            # Prevents: "ghost plugging" without staff
            model.addConstr(
                at_spot[i, s, t_next] <= at_spot[i, s, t] + on_any_tour[i, t],
                name=f"no_ghost_plug_{i}_{s}_{t}"
            )
            night_constraint_count += 2

# -----------------------------------------------------------------------------
# Note: Electric trucks can park without a spot at night (they are plugged in from 06:00 on)

print(f"      Night intervals: {len(night_intervals)} (18:00-06:00)")
print(f"      Night constraints: {night_constraint_count} (unplug + plug in)")
print(f"      NOTE: The step 05:45->06:00 is not restricted (staff is there)")

# SPOT SWITCH: allowed during the day (staff is there), blocked at night by the night constraints

# POWER SHARING: every charger has 2 spots that share its power

print("      Power sharing constraints...")

# For every charger position (0, 1, 2): total charging power <= charger power
for k in range(MAX_CHARGERS):
    s1 = k * 2      # First spot of this position (e.g. spot 0)
    s2 = k * 2 + 1  # Second spot of this position (e.g. spot 1)

    for t in range(TIME_INTERVALS):
        # Collect all charging power at this charger
        power_on_charger = []

        for i in range(n):
            # For every possible electric truck slot: check whether it is at spot s1 or s2
            for s in [s1, s2]:
                # -----------------------------------------------------------------
                # LINEARIZATION: aux_ps = power[i,t] * at_spot[i,s,t]
                # -----------------------------------------------------------------
                # Problem: the product of a continuous variable (power) and
                #          a binary variable (at_spot) is not linear
                #
                # Solution: auxiliary variable aux_ps with three constraints:
                #   aux_ps <= power[i,t]                         (if at_spot=1: aux=power)
                #   aux_ps <= BIG_M_POWER * at_spot[i,s,t]       (if at_spot=0: aux<=0)
                #   aux_ps >= power - BIG_M_POWER*(1-at_spot)    (if at_spot=1: aux>=power)
                #
                # Effect: aux_ps = power if at_spot=1, otherwise aux_ps = 0
                aux_ps = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"aux_ps_{i}_{s}_{t}")
                model.addConstr(aux_ps <= power[i, t], name=f"aps_a_{i}_{s}_{t}")
                model.addConstr(aux_ps <= BIG_M_POWER * at_spot[i, s, t], name=f"aps_b_{i}_{s}_{t}")
                model.addConstr(aux_ps >= power[i, t] - BIG_M_POWER * (1 - at_spot[i, s, t]), name=f"aps_c_{i}_{s}_{t}")
                power_on_charger.append(aux_ps)

        # -----------------------------------------------------------------
        # CONSTRAINT: POWER SHARING (total <= charger power)
        # -----------------------------------------------------------------
        # Formula: Σ power_on_charger <= spot_charger_power[s1]
        # Meaning: The total charging power at the 2 spots of a charger
        #          must not exceed the rated power of the charger.
        model.addConstr(
            quicksum(power_on_charger) <= spot_charger_power[s1],
            name=f"charger_cap_{k}_{t}"
        )

# -----------------------------------------------------------------------------
# CONSTRAINT: CALCULATION OF THE GRID LOAD
# -----------------------------------------------------------------------------
# grid_load[t] = total charging power of all electric trucks at time t
# Used for the charts and to calculate the grid import.
for t in range(TIME_INTERVALS):
    model.addConstr(grid_load[t] == quicksum(power[i, t] for i in range(n)), name=f"grid_def_{t}")

# =============================================================================
# EXTENSION: CONSTRAINTS FOR GRID CONNECTION AND BATTERY STORAGE
# =============================================================================
# With these constraints the model can optimize the grid upgrade and the storage
# -----------------------------------------------------------------------------

print("[7c/7] Creating grid upgrade and battery storage constraints...")

# ---------------------------------------------------------------------------
# CONSTRAINT: CALCULATION OF THE GRID IMPORT
# ---------------------------------------------------------------------------
# Grid import = charging load + storage charge - storage discharge
# Discharging the storage lowers the grid import (peak shaving)
for t in range(TIME_INTERVALS):
    model.addConstr(grid_import[t] == grid_load[t] + storage_charge[t] - storage_discharge[t],
                   name=f"grid_import_def_{t}")

# ---------------------------------------------------------------------------
# CONSTRAINT: GRID IMPORT <= MAXIMUM POWER OF THE GRID CONNECTION
# ---------------------------------------------------------------------------
# The grid import must not exceed the maximum power of the grid connection.
# grid_max_power := GRID_MAX_POWER_BASE + grid_upgrade * GRID_UPGRADE_POWER
for t in range(TIME_INTERVALS):
    model.addConstr(grid_import[t] <= GRID_MAX_POWER_BASE + grid_upgrade * GRID_UPGRADE_POWER,
                   name=f"grid_import_max_{t}")

# ---------------------------------------------------------------------------
# CONSTRAINT: PEAK GRID IMPORT (to calculate the demand charge)
# ---------------------------------------------------------------------------
# peak_grid_import >= grid_import[t] for all t
# (The solver minimizes peak_grid_import in the objective function)
for t in range(TIME_INTERVALS):
    model.addConstr(peak_grid_import >= grid_import[t], name=f"peak_grid_{t}")

# ---------------------------------------------------------------------------
# CONSTRAINT: POWER LIMITS OF THE STORAGE
# ---------------------------------------------------------------------------
# The installed storage power limits charge and discharge
for t in range(TIME_INTERVALS):
    model.addConstr(storage_charge[t] <= storage_power, name=f"storage_charge_max_{t}")
    model.addConstr(storage_discharge[t] <= storage_power, name=f"storage_discharge_max_{t}")

# ---------------------------------------------------------------------------
# CONSTRAINT: SOC BOUNDS OF THE STORAGE
# ---------------------------------------------------------------------------
# The SOC must be between 0 and capacity * DoD
# (DoD = depth of discharge, the usable share of the capacity)
for t in range(TIME_INTERVALS):
    model.addConstr(storage_soc[t] <= storage_capacity * STORAGE_DOD,
                   name=f"storage_soc_max_{t}")

# ---------------------------------------------------------------------------
# CONSTRAINT: SOC DYNAMICS OF THE STORAGE
# ---------------------------------------------------------------------------
# SOC equation with efficiency losses:
# soc[t+1] = soc[t] + charge[t] * sqrt(eff) * dt - discharge[t] / sqrt(eff) * dt
# Simplified (round trip on discharge): soc[t+1] = soc[t] + charge[t]*dt - discharge[t]/eff*dt
import math
SQRT_EFF = math.sqrt(STORAGE_EFFICIENCY)  # about 0.99 for a round trip of 98%
for t in range(TIME_INTERVALS - 1):
    model.addConstr(
        storage_soc[t + 1] == storage_soc[t] +
        storage_charge[t] * SQRT_EFF * INTERVAL_HOURS -
        storage_discharge[t] / SQRT_EFF * INTERVAL_HOURS,
        name=f"storage_soc_dyn_{t}"
    )
# Cyclic condition (the day is a cycle)
model.addConstr(
    storage_soc[0] == storage_soc[TIME_INTERVALS - 1] +
    storage_charge[TIME_INTERVALS - 1] * SQRT_EFF * INTERVAL_HOURS -
    storage_discharge[TIME_INTERVALS - 1] / SQRT_EFF * INTERVAL_HOURS,
    name="storage_soc_cyclic"
)

# ---------------------------------------------------------------------------
# CONSTRAINT: NO CHARGE AND DISCHARGE AT THE SAME TIME
# ---------------------------------------------------------------------------
# Keeps the storage from charging and discharging at the same time (physically impossible)
# Binary variable storage_mode[t]: 1 = charge mode, 0 = discharge mode
#
storage_mode = {}
for t in range(TIME_INTERVALS):
    storage_mode[t] = model.addVar(vtype=GRB.BINARY, name=f"storage_mode_{t}")
    model.addConstr(storage_charge[t] <= storage_power * storage_mode[t], name=f"storage_no_charge_when_discharge_{t}")
    model.addConstr(storage_discharge[t] <= storage_power * (1 - storage_mode[t]), name=f"storage_no_discharge_when_charge_{t}")

print(f"      Grid upgrade constraints:    {TIME_INTERVALS + 1}")
print(f"      Battery storage constraints: {TIME_INTERVALS * 6 + 1}")  # +2*TIME_INTERVALS, because charge and discharge exclude each other

model.update()

constraint_count = model.NumConstrs
print(f"\nModel created:")
print(f"  Variables: {model.NumVars}")
print(f"  Constraints: {constraint_count}")

# =============================================================================
# OBJECTIVE FUNCTION - minimize the total cost per year
# =============================================================================
# The objective function adds up all relevant cost items and is minimized.
#
# COST ITEMS:
#
# 1. FIXED COST OF THE TRUCKS (per year):
#    Σ fix_costs[t] * num_trucks_type[t]
#    = sum over all types: (CAPEX + OPEX + vehicle tax - GHG quota credit) * number of trucks
#
# 2. VARIABLE COST (per year):
#    Σ var_costs[i][t] * w[i,t]
#    = sum over all tours: fuel + toll or electricity, for the type that drives the tour
#
# 3. CHARGER COST (per year):
#    Σ charger_costs[c] * z[c]
#    = sum over all charger types: (CAPEX + OPEX) * number of chargers
#
# 4. ELECTRICITY BASE FEE (fixed per year):
#    ELECTRICITY_BASE_FEE = 1,000 EUR
#
# 5. DEMAND CHARGE (optimized):
#    ELECTRICITY_DEMAND_CHARGE * peak_grid_import
#    = 150 EUR/kW * highest grid import of the year
#
#    Important: This is the main reason for the integrated optimization.
#    The solver spreads the charging over time so that
#    no high load peaks occur (peak shaving).

print("\nSetting the objective function with grid upgrade and battery storage...")

# Calculate the storage cost
# CAPEX = power * STORAGE_CAPEX_POWER + capacity * STORAGE_CAPEX_CAPACITY
# OPEX = STORAGE_OPEX_RATE * CAPEX
# Total = CAPEX + OPEX = CAPEX * (1 + STORAGE_OPEX_RATE)
storage_cost_factor = (1 + STORAGE_OPEX_RATE)  # 1.02 for 2% OPEX

model.setObjective(
    # -----------------------------------------------------------------
    # TERM 1: Fixed cost of all trucks (diesel + electric)
    # -----------------------------------------------------------------
    quicksum(fix_costs[t] * num_trucks_type[t] for t in TRUCK_TYPES) +

    # -----------------------------------------------------------------
    # TERM 2: Variable cost of all tours (diesel/electricity/toll)
    # -----------------------------------------------------------------
    quicksum(var_costs[i][t] * w[i, t] for i in range(n) for t in TRUCK_TYPES) +

    # -----------------------------------------------------------------
    # TERM 3: Investment and operating cost of the chargers
    # -----------------------------------------------------------------
    quicksum(charger_costs[ct] * z[ct] for ct in CHARGER_TYPES) +

    # -----------------------------------------------------------------
    # TERM 4: Fixed cost of the electricity connection
    # -----------------------------------------------------------------
    ELECTRICITY_BASE_FEE +

    # -----------------------------------------------------------------
    # TERM 5: Demand charge (based on the grid import, not on the charging load)
    # Important: With storage, peak_grid_import is minimized, not the peak of the charging load.
    # -----------------------------------------------------------------
    ELECTRICITY_DEMAND_CHARGE * peak_grid_import +

    # -----------------------------------------------------------------
    # TERM 6: Cost of the grid upgrade
    # -----------------------------------------------------------------
    GRID_UPGRADE_COST * grid_upgrade +

    # -----------------------------------------------------------------
    # TERM 7: Cost of the battery storage
    # CAPEX for power + CAPEX for capacity, each * (1 + STORAGE_OPEX_RATE)
    # -----------------------------------------------------------------
    STORAGE_CAPEX_POWER * storage_cost_factor * storage_power +
    STORAGE_CAPEX_CAPACITY * storage_cost_factor * storage_capacity,

    GRB.MINIMIZE  # Minimize the total cost
)

print("  Objective function with grid upgrade and battery storage is set")
# Note: The solver can still choose a plan without storage and grid upgrade.

# =============================================================================
# OPTIMIZATION
# =============================================================================

print("\n" + "=" * 80)
print("STARTING THE INTEGRATED OPTIMIZATION")
print("=" * 80)
print("NOTE: The model is much larger than the base model.")
print("      The optimization can take several minutes.")

model.optimize()

# =============================================================================
# EVALUATE THE RESULTS - extract the optimal solution
# =============================================================================
# After the optimization the results are read and shown:
# - model.objVal: optimal objective value (total cost)
# - variable.X: optimal value of the decision variable
# - model.MIPGap: optimality gap (0 = proven optimal)
#
# GUROBI STATUS CODES:
# - GRB.OPTIMAL: optimal solution found (gap = 0 or below the MIPGap limit)
# - GRB.TIME_LIMIT: time limit reached, best solution found so far
# - GRB.INFEASIBLE: no feasible solution exists
# - GRB.UNBOUNDED: the problem is unbounded

if model.status == GRB.OPTIMAL or model.status == GRB.TIME_LIMIT:
    print(f"\n{'='*80}")
    if model.status == GRB.OPTIMAL:
        print("OPTIMAL SOLUTION FOUND")
    else:
        print("TIME LIMIT - BEST SOLUTION FOUND:")
    print(f"{'='*80}")

    print(f"Total cost: {model.objVal:,.2f} EUR/year")
    print(f"MIP Gap: {model.MIPGap*100:.2f}%")

    # Extract the results
    truck_counts = {t: int(num_trucks_type[t].X) for t in TRUCK_TYPES}

    print(f"\n>>> OPTIMAL FLEET:")
    for t in TRUCK_TYPES:
        if truck_counts[t] > 0:
            print(f"    {truck_counts[t]} x {t}")

    print(f"\n>>> OPTIMAL CHARGER CONFIGURATION:")
    charger_config = {}
    for ct in CHARGER_TYPES:
        count = int(z[ct].X)
        if count > 0:
            power_ct = charger_data[ct]['max_power']
            charger_config[ct] = {'count': count, 'power': power_ct}
            print(f"    {count} x {ct} ({power_ct} kW)")

    # Number of chargers bought (for the dashboards)
    num_chargers_purchased = sum(int(z[ct].X) for ct in CHARGER_TYPES)

    # =========================================================================
    # EXTRACT THE SPOT INFO: charger type and maximum power per spot
    # =========================================================================
    # spot_info[s] = {'charger_type': 'DC-200', 'max_power': 200, 'position': 0}
    # Used for the labels in the dashboards
    spot_info = {}
    for k in range(MAX_CHARGERS):
        s1 = k * 2      # First spot of the position
        s2 = k * 2 + 1  # Second spot of the position

        # Find the charger type at this position
        charger_at_pos = None
        power_at_pos = 0
        for ct in CHARGER_TYPES:
            if charger_type_at_pos[k, ct].X > 0.5:
                charger_at_pos = ct
                power_at_pos = charger_data[ct]['max_power']
                break

        spot_info[s1] = {
            'charger_type': charger_at_pos,
            'max_power': power_at_pos,
            'position': k,
            'spot_label': f"Spot {s1+1}"  # 1-based for display
        }
        spot_info[s2] = {
            'charger_type': charger_at_pos,
            'max_power': power_at_pos,
            'position': k,
            'spot_label': f"Spot {s2+1}"  # 1-based for display
        }

    # Print the spot configuration
    print(f"\n>>> SPOT CONFIGURATION (assignment to chargers):")
    for k in range(num_chargers_purchased):
        s1, s2 = k * 2, k * 2 + 1
        ct = spot_info[s1]['charger_type']
        pw = spot_info[s1]['max_power']
        print(f"    Position {k+1}: {ct} ({pw} kW) -> Spot {s1+1} and Spot {s2+1}")

    max_installed_power_val = sum(int(z[ct].X) * charger_data[ct]['max_power'] for ct in CHARGER_TYPES)
    max_inst = max_installed_power_val
    # The objective uses peak_grid_import, so the peak of the charging load
    # is calculated here from grid_load
    peak_actual = max(grid_load[t].X for t in range(TIME_INTERVALS))

    print(f"\n>>> GRID LOAD:")
    print(f"    Max. installed power:  {max_inst:.2f} kW")
    print(f"    Peak load (optimized): {peak_actual:.2f} kW")
    print(f"    Utilization: {(peak_actual/max_inst)*100:.2f}%" if max_inst > 0 else "    No charging spots")

    # Cost breakdown (note: the final demand charge is calculated after the storage results are extracted)
    fix_total = sum(fix_costs[t] * truck_counts[t] for t in TRUCK_TYPES)
    charger_total = sum(charger_costs[ct] * int(z[ct].X) for ct in CHARGER_TYPES)
    # PRELIMINARY: the demand charge is updated after the storage results are extracted
    peak_cost_preliminary = ELECTRICITY_DEMAND_CHARGE * peak_actual

    print(f"\n>>> COST BREAKDOWN (overview - see below for details):")
    print(f"    Truck fixed cost:   {fix_total:,.2f} EUR/year")
    print(f"    Charger cost:       {charger_total:,.2f} EUR/year")
    print(f"    Base fee:           {ELECTRICITY_BASE_FEE:,.2f} EUR/year")
    print(f"    Demand charge:      {peak_cost_preliminary:,.2f} EUR/year (based on the charging load)")
    print(f"    Variable cost:      see detailed calculation")

    # =============================================================================
    # EXTRACT THE SOC PROFILE
    # =============================================================================

    print(f"\n>>> ACTIVE ELECTRIC TRUCK SLOTS:")
    active_slots = []
    for i in range(n):
        if etruck_active[i].X > 0.5:
            # Determine the type
            slot_type = None
            for et in ETRUCK_TYPES:
                if etruck_type[i, et].X > 0.5:
                    slot_type = et
                    break

            # Extract the SOC profile and normalize it to a baseline of 0
            # ---------------------------------------------------------------------
            # REASON: The solver picks an arbitrary "baseline" for the SOC.
            # For example, the SOC of a truck could run from 130 to 414 kWh, although 0 to 284 kWh
            # would cost the same. For the charts, the SOC profile is shifted
            # so that its minimum is 0.
            # Note: This does not change the solution of the model, only how it is shown.
            # ---------------------------------------------------------------------
            soc_profile_raw = [soc[i, t].X for t in range(TIME_INTERVALS)]
            soc_min_val = min(soc_profile_raw)
            soc_profile = [s - soc_min_val for s in soc_profile_raw]  # Normalized
            power_profile = [power[i, t].X for t in range(TIME_INTERVALS)]

            # Tours in this chain
            chain_tours = [j for j in range(n) if tour_in_chain[i, j].X > 0.5]

            active_slots.append({
                'slot': i,
                'type': slot_type,
                'tours': chain_tours,
                'soc': soc_profile,
                'power': power_profile,
                'cap': truck_data[slot_type]['soc_max_kWh']  # From the truck data, not from a variable
            })

            tour_names = [routes[j]['route_id'] for j in chain_tours]
            print(f"    Slot {i}: {slot_type} - Tours: {tour_names}")
            print(f"            SOC range (raw): {min(soc_profile_raw):.2f} - {max(soc_profile_raw):.2f} kWh")
            print(f"            SOC range (normalized): {min(soc_profile):.2f} - {max(soc_profile):.2f} kWh")
            print(f"            Max charging power: {max(power_profile):.2f} kW")

    # =============================================================================
    # GRID LOAD PROFILE
    # =============================================================================

    grid_profile = [grid_load[t].X for t in range(TIME_INTERVALS)]

    # =============================================================================
    # BATTERY STORAGE AND GRID UPGRADE - EXTRACT THE RESULTS
    # =============================================================================

    # Grid upgrade
    grid_upgrade_active = grid_upgrade.X > 0.5
    grid_max_power_value = GRID_MAX_POWER_BASE + (GRID_UPGRADE_POWER if grid_upgrade_active else 0)

    # Battery storage
    storage_power_value = storage_power.X
    storage_capacity_value = storage_capacity.X

    # Extract the profiles
    storage_soc_profile = [storage_soc[t].X for t in range(TIME_INTERVALS)]
    storage_charge_profile = [storage_charge[t].X for t in range(TIME_INTERVALS)]
    storage_discharge_profile = [storage_discharge[t].X for t in range(TIME_INTERVALS)]
    grid_import_profile = [grid_import[t].X for t in range(TIME_INTERVALS)]
    peak_grid_import_value = peak_grid_import.X

    # =========================================================================
    # CACHED STATISTICS (computed once, reused everywhere)
    # =========================================================================
    GRID_MAX = max(grid_profile) if grid_profile else 0
    GRID_MEAN = np.mean(grid_profile) if grid_profile else 0
    GRID_ENERGY = sum(grid_profile) * INTERVAL_HOURS

    GRID_IMPORT_MAX = max(grid_import_profile) if grid_import_profile else 0
    GRID_IMPORT_MEAN = np.mean(grid_import_profile) if grid_import_profile else 0

    STORAGE_SOC_MAX = max(storage_soc_profile) if storage_soc_profile else 0
    STORAGE_CHARGE_MAX = max(storage_charge_profile) if storage_charge_profile else 0

    # Print the grid load profile (after the statistics are computed)
    print(f"\n>>> GRID LOAD PROFILE (charging load of the electric trucks):")
    print(f"    Max: {GRID_MAX:.2f} kW")
    print(f"    Average: {GRID_MEAN:.2f} kW")
    print(f"    Total (energy/day): {GRID_ENERGY:.2f} kWh")
    STORAGE_DISCHARGE_MAX = max(storage_discharge_profile) if storage_discharge_profile else 0

    # Time labels for the CSV exports (created once)
    time_labels = [interval_to_time(t) for t in range(TIME_INTERVALS)]

    # Variable diesel cost (computed once, used several times), split into fuel and toll
    DIESEL_VAR_OPTIMIZED = sum(var_costs[j]['Diesel'] for j in range(n) if w[j, 'Diesel'].X > 0.5)
    DIESEL_VAR_ALL = sum(var_costs[j]['Diesel'] for j in range(n))
    # Separate fuel and toll cost
    DIESEL_FUEL_OPTIMIZED = sum(fuel_costs[j] for j in range(n) if w[j, 'Diesel'].X > 0.5)
    DIESEL_TOLL_OPTIMIZED = sum(toll_costs[j] for j in range(n) if w[j, 'Diesel'].X > 0.5)
    DIESEL_FUEL_ALL = sum(fuel_costs[j] for j in range(n))
    DIESEL_TOLL_ALL = sum(toll_costs[j] for j in range(n))

    # Charger and spot values (computed from the decision variables)
    total_chargers_val = sum(int(z[ct].X) for ct in CHARGER_TYPES)
    total_spots_val = total_chargers_val * CHARGING_SPOTS_PER_CHARGER
    max_installed_power_val = sum(int(z[ct].X) * charger_data[ct]['max_power'] for ct in CHARGER_TYPES)

    print(f"\n>>> GRID UPGRADE:")
    print(f"    Upgrade active:        {'YES' if grid_upgrade_active else 'NO'}")
    print(f"    Base connection:       {GRID_MAX_POWER_BASE:.2f} kW")
    if grid_upgrade_active:
        print(f"    + Upgrade:             {GRID_UPGRADE_POWER:.2f} kW")
        print(f"    Upgrade cost:          {GRID_UPGRADE_COST:,.2f} EUR/year")
    print(f"    Max. grid power:       {grid_max_power_value:.2f} kW")

    # Was battery storage purchased?
    storage_active = storage_capacity_value > 0

    if storage_active:
        print(f"\n>>> BATTERY STORAGE: *** ACTIVE ***")
        print(f"    Storage power:         {storage_power_value:.2f} kW")
        print(f"    Storage capacity:      {storage_capacity_value:.2f} kWh")
    else:
        print(f"\n>>> BATTERY STORAGE: NOT PURCHASED")
        print(f"    --> The solver decided that battery storage is not economical.")
        print(f"    --> Peak shaving comes only from the smart charging schedule.")

    if storage_active:
        storage_capex = (STORAGE_CAPEX_POWER * storage_power_value +
                         STORAGE_CAPEX_CAPACITY * storage_capacity_value)
        storage_opex = storage_capex * STORAGE_OPEX_RATE
        storage_total = storage_capex + storage_opex
        print(f"    Storage CAPEX:         {storage_capex:,.2f} EUR/year")
        print(f"    Storage OPEX (2%):     {storage_opex:,.2f} EUR/year")
        print(f"    Storage total:         {storage_total:,.2f} EUR/year")
        print(f"    Max. SOC:              {STORAGE_SOC_MAX:.2f} kWh")
        print(f"    Max. charge:           {STORAGE_CHARGE_MAX:.2f} kW")
        print(f"    Max. discharge:        {STORAGE_DISCHARGE_MAX:.2f} kW")
    else:
        storage_capex = 0
        storage_opex = 0
        storage_total = 0

    # The heading depends on the storage status
    if storage_active:
        print(f"\n>>> GRID IMPORT (after storage):")
        print(f"    Peak grid import:      {peak_grid_import_value:.2f} kW")
        print(f"    Peak charging load:    {GRID_MAX:.2f} kW")
    else:
        print(f"\n>>> GRID IMPORT:")
        print(f"    Peak grid import:      {peak_grid_import_value:.2f} kW")
        print(f"    (= peak charging load, as there is no storage)")
    peak_reduction = GRID_MAX - peak_grid_import_value if GRID_MAX > 0 else 0

    # Compute the demand charge including the effect of the storage
    peak_cost_final = ELECTRICITY_DEMAND_CHARGE * peak_grid_import_value

    if storage_active:
        print(f"\n>>> COST BREAKDOWN (with storage):")
    else:
        print(f"\n>>> COST BREAKDOWN:")
    print(f"    Truck fixed cost:      {fix_total:,.2f} EUR/year")
    print(f"    Charger cost:          {charger_total:,.2f} EUR/year")
    print(f"    Electricity base fee:  {ELECTRICITY_BASE_FEE:,.2f} EUR/year")
    print(f"    Demand charge (grid):  {peak_cost_final:,.2f} EUR/year (based on grid import)")
    print(f"    Storage cost:          {storage_total:,.2f} EUR/year")
    grid_upgrade_cost_print = GRID_UPGRADE_COST if grid_upgrade_active else 0
    print(f"    Grid upgrade:          {grid_upgrade_cost_print:,.2f} EUR/year")
    if peak_reduction > 0:
        print(f"    Peak reduction:        {peak_reduction:.2f} kW ({peak_reduction/GRID_MAX*100:.2f}%)")
    print(f"    Avg. grid import:      {GRID_IMPORT_MEAN:.2f} kW")

    # =============================================================================
    # GLOBAL COST VARIABLES FOR THE DASHBOARDS
    # =============================================================================
    # These variables are used in several dashboards

    # Electricity cost (energy price) of the electric trucks, consistent with the objective function
    # Uses var_costs (based on km) instead of the energy charged
    energy_cost_total = sum(var_costs[i][et] * w[i, et].X for i in range(n) for et in ETRUCK_TYPES)
    # For the energy statistics: energy actually charged (information only, not used for the cost)
    total_energy_day_global = sum(sum(slot_data['power']) * INTERVAL_HOURS for slot_data in active_slots)
    total_energy_year_global = total_energy_day_global * OPERATING_DAYS

    # Charger cost (charger_total is already computed above)

    # Demand charge (based on the grid import)
    peak_cost_total = peak_cost_final

    # Fixed cost of the electric trucks (CAPEX + OPEX - GHG quota credit)
    etruck_cost_total = sum(fix_costs[et] * truck_counts.get(et, 0) for et in ETRUCK_TYPES)

    # Grid upgrade cost
    grid_upgrade_cost = GRID_UPGRADE_COST if grid_upgrade_active else 0

    # =============================================================================
    # VISUALIZATION
    # =============================================================================

    print(f"\n{'='*80}")
    print("CREATING VISUALIZATION")
    print(f"{'='*80}")

    fig, axes = plt.subplots(3, 1, figsize=(20, 14))

    # Plot 1: SOC profiles (electric trucks numbered from 1)
    ax1 = axes[0]
    colors = plt.cm.tab10(np.linspace(0, 1, len(active_slots)))
    for idx, slot_data in enumerate(active_slots):
        # Electric trucks are numbered from 1
        label = f"E-Truck {idx+1} ({slot_data['type']})"
        ax1.plot(range(TIME_INTERVALS), slot_data['soc'], color=colors[idx],
                label=label, linewidth=2)
        # Mark the tour times as shaded areas
        for j_idx, j in enumerate(slot_data['tours']):
            start_t = routes[j]['start_interval']
            end_t = routes[j]['end_interval']
            ax1.axvspan(start_t, end_t, alpha=0.15, color=colors[idx])

    ax1.set_xlabel('Time (15-min intervals)')
    ax1.set_ylabel('SOC (kWh)')
    ax1.set_title('State of charge - integrated optimization')
    # Legend to the right of the chart
    ax1.legend(bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=9)
    ax1.grid(True, alpha=0.3)
    ax1.set_xlim(0, TIME_INTERVALS)
    # Info text for the shaded areas
    ax1.text(1.02, 0.3, 'Shaded areas =\ntour times\n(truck on tour)',
             transform=ax1.transAxes, fontsize=8, verticalalignment='top',
             bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

    # X-axis labels (use the global constants)
    set_time_axis(ax1)

    # Plot 2: charging power per truck (numbered from 1)
    ax2 = axes[1]
    bottom = np.zeros(TIME_INTERVALS)
    for idx, slot_data in enumerate(active_slots):
        ax2.bar(range(TIME_INTERVALS), slot_data['power'], bottom=bottom,
               color=colors[idx], label=f"E-Truck {idx+1}", alpha=0.8, width=1.0)
        bottom += np.array(slot_data['power'])

    ax2.set_xlabel('Time (15-min intervals)')
    ax2.set_ylabel('Charging power (kW)')
    ax2.set_title('Charging power per E-Truck - integrated optimization')
    # Legend to the right of the chart
    ax2.legend(bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=9)
    ax2.grid(True, alpha=0.3, axis='y')
    ax2.set_xlim(0, TIME_INTERVALS)
    set_time_axis(ax2)

    # Plot 3: grid load vs. grid import (the label depends on the storage status)
    ax3 = axes[2]
    ax3.fill_between(range(TIME_INTERVALS), grid_profile, alpha=0.3, color='blue', label='Charging load (E-Trucks)')
    # The label depends on the storage status
    grid_import_label = 'Grid import (after storage)' if storage_active else 'Grid import'
    ax3.fill_between(range(TIME_INTERVALS), grid_import_profile, alpha=0.5, color='green', label=grid_import_label)
    ax3.plot(range(TIME_INTERVALS), grid_profile, color='blue', linewidth=1, alpha=0.5)
    ax3.plot(range(TIME_INTERVALS), grid_import_profile, color='green', linewidth=2)
    ax3.axhline(y=peak_actual, color='blue', linestyle='--', linewidth=1.5, alpha=0.7, label=f'Peak charging load: {peak_actual:.2f} kW')
    ax3.axhline(y=peak_grid_import_value, color='green', linestyle='--', linewidth=2, label=f'Peak grid import: {peak_grid_import_value:.2f} kW')
    ax3.axhline(y=grid_max_power_value, color='red', linestyle=':', linewidth=2, label=f'Grid limit: {grid_max_power_value:.2f} kW')

    ax3.set_xlabel('Time (15-min intervals)')
    ax3.set_ylabel('Power (kW)')
    # The title depends on the storage status
    if storage_active:
        ax3.set_title(f'Grid load vs. grid import (peak reduction through storage: {peak_reduction:.2f} kW)')
    else:
        ax3.set_title(f'Grid load (peak: {peak_grid_import_value:.2f} kW)')
    # Legend to the right of the chart
    ax3.legend(bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=9)
    ax3.grid(True, alpha=0.3)
    ax3.set_xlim(0, TIME_INTERVALS)
    ax3.set_ylim(0, max(max_inst, grid_max_power_value) * 1.1 if max_inst > 0 else 100)
    set_time_axis(ax3)

    plt.tight_layout()
    plt.subplots_adjust(right=0.85)  # Space for the legends on the right
    plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_35_integrated.png'), dpi=150, bbox_inches='tight')
    plt.close()

    print("Dashboard saved: dashboard_35_integrated.png")

    # =============================================================================
    # FINAL SUMMARY
    # =============================================================================

    print(f"\n{'='*80}")
    print("INTEGRATED OPTIMIZATION COMPLETED")
    print(f"{'='*80}")

    print(f"\n>>> SUMMARY:")
    print(f"    Model type: INTEGRATED (charging schedule in the MIP) WITH STORAGE & GRID UPGRADE")
    print(f"    Variables: {model.NumVars}")
    print(f"    Constraints: {model.NumConstrs}")
    print(f"    Total cost: {model.objVal:,.2f} EUR/year")
    print(f"    MIP Gap: {model.MIPGap*100:.2f}%")
    print(f"    Peak charging load: {peak_actual:.2f} kW")
    print(f"    Peak grid import: {peak_grid_import_value:.2f} kW (the cost is based on this value)")
    print(f"    Peak reduction: {peak_reduction:.2f} kW through storage")

    print(f"\n>>> COMPARISON WITH THE TWO-STAGE MODEL:")
    print(f"    + The charging schedule is guaranteed to be feasible")
    print(f"    + The demand charge is optimized directly")
    print(f"    + No simulation is needed afterwards")
    print(f"    - Longer computing time")
    print(f"    - More variables and constraints")

    # =============================================================================
    # DETAILED DASHBOARDS (30+ dashboards)
    # =============================================================================

    print(f"\n{'='*80}")
    print("CREATING DETAILED DASHBOARDS (30+)")
    print(f"{'='*80}")

    # List of failed dashboards (errors are collected, the run continues)
    dashboard_errors = []

    num_slots = len(active_slots)

    # -------------------------------------------------------------------------
    # DASHBOARD 1: SOC profile per electric truck (one chart each), numbered from 1
    # -------------------------------------------------------------------------
    try:
        for idx, slot_data in enumerate(active_slots):
            fig, ax = plt.subplots(figsize=(14, 6))
            soc_values = slot_data['soc']
            battery_capacity = slot_data['cap']
            etruck_model = slot_data['type']
            tours_per_truck = len(slot_data['tours'])

            # Compute the SOC minimum and maximum (after normalization: min=0)
            soc_min = min(soc_values)  # Should be 0 after normalization
            soc_max = max(soc_values)  # Used range

            # Mark the tour times in the background (the first tour gets the legend label)
            for tour_idx, j in enumerate(slot_data['tours']):
                start_t = routes[j]['start_interval']
                end_t = routes[j]['end_interval']
                if tour_idx == 0:
                    ax.axvspan(start_t, end_t, alpha=0.15, color='orange', label=f'On tour ({tours_per_truck}x)')
                else:
                    ax.axvspan(start_t, end_t, alpha=0.15, color='orange', label='_nolegend_')

            # Draw the SOC profile
            ax.fill_between(range(TIME_INTERVALS), soc_values, alpha=0.4, color='green')
            ax.plot(range(TIME_INTERVALS), soc_values, 'g-', linewidth=2.5,
                   label=f'State of charge (SOC)')

            # Reference lines for the normalized SOC values
            # Used range (maximum after normalization)
            ax.axhline(y=soc_max, color='red', linestyle='--', linewidth=2,
                      label=f'Max. used SOC: {soc_max:.2f} kWh ({soc_max/battery_capacity*100:.2f}% of the battery)')
            # Note: after normalization the minimum is always 0
            ax.axhline(y=0, color='orange', linestyle=':', linewidth=1.5,
                      label=f'Minimum SOC: 0 kWh (normalized)')

            ax.set_xlabel('Time of day', fontsize=11)
            ax.set_ylabel('State of charge (SOC) in kWh - normalized', fontsize=11)
            ax.set_title(f'Dashboard 1.{idx+1}: State of charge (SOC) - E-Truck {idx+1} ({etruck_model})',
                        fontsize=13, fontweight='bold')
            ax.grid(True, alpha=0.3)
            ax.set_xlim(0, TIME_INTERVALS)
            ax.set_ylim(0, soc_max * 1.15)  # Fit the y-axis to the used range
            set_time_axis(ax)

            # Legend with a title below the chart
            # Show the used range as a percentage of the battery capacity
            leg = ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.18),
                           ncol=3, fontsize=10, framealpha=0.95,
                           title=f'LEGEND - {etruck_model} | {tours_per_truck} tours | Used range: {soc_max:.2f} kWh ({soc_max/battery_capacity*100:.2f}% of the {battery_capacity:.2f} kWh battery)',
                           title_fontsize=10)
            leg.get_title().set_fontweight('bold')

            plt.tight_layout()
            plt.subplots_adjust(bottom=0.22)
            plt.savefig(os.path.join(DASHBOARDS_DIR, f'dashboard_01_{idx+1}_soc_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
            plt.close()
        print(f"  Dashboard 1: SOC profiles for {num_slots} electric trucks created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 1', str(e)))
        print(f"  Dashboard 1: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 2: Charging power per electric truck (one chart each), numbered from 1
    # -------------------------------------------------------------------------
    try:
        for idx, slot_data in enumerate(active_slots):
            fig, ax = plt.subplots(figsize=(14, 5))
            power_values = slot_data['power']
            ax.bar(range(TIME_INTERVALS), power_values, color='blue', alpha=0.7, width=1.0)
            ax.set_xlabel('Time (15-min intervals)')
            ax.set_ylabel('Charging power (kW)')
            ax.set_title(f'Dashboard 2.{idx+1}: Charging power - E-Truck {idx+1} ({slot_data["type"]})')
            ax.grid(True, alpha=0.3, axis='y')
            ax.set_xlim(0, TIME_INTERVALS)
            set_time_axis(ax)
            plt.tight_layout()
            plt.savefig(os.path.join(DASHBOARDS_DIR, f'dashboard_02_{idx+1}_power_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
            plt.close()
        print(f"  Dashboard 2: Charging power for {num_slots} electric trucks created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 2', str(e)))
        print(f"  Dashboard 2: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 3: Spot occupancy per electric truck (one chart each), as timeline bars
    # Shows the spot number (from 1), the charger type and its maximum power
    # Colors and y-axis scale are the same for all trucks
    # -------------------------------------------------------------------------
    try:
        from matplotlib.patches import Patch
        # SPOT_COLORS is defined globally (visualization constants)

        for idx, slot_data in enumerate(active_slots):
            i = slot_data['slot']
            fig, ax = plt.subplots(figsize=(14, 6))

            # Collect the spots used by this truck
            spots_used = []
            for s in range(total_spots_val):
                spot_usage = [at_spot[i, s, t].X for t in range(TIME_INTERVALS)]
                if max(spot_usage) > 0.5:
                    spots_used.append(s)
                    # Draw the bars with a fixed color per spot
                    spot_color = SPOT_COLORS.get(s, '#333333')
                    for t in range(TIME_INTERVALS):
                        if spot_usage[t] > 0.5:
                            ax.barh(s, 1, left=t, height=0.8, color=spot_color, alpha=0.7)

            # Legend built from Patch objects so that the colors match
            legend_handles = []
            for s in spots_used:
                si = spot_info.get(s, {'charger_type': 'N/A', 'max_power': 0})
                ct_name = si['charger_type'] if si['charger_type'] else 'N/A'
                spot_color = SPOT_COLORS.get(s, '#333333')
                legend_handles.append(Patch(facecolor=spot_color, alpha=0.7, label=f'Spot {s+1} ({ct_name})'))

            ax.set_xlabel('Time (15-min intervals)')
            ax.set_ylabel('Charging spot')
            ax.set_title(f'Dashboard 3.{idx+1}: Spot occupancy - E-Truck {idx+1} ({slot_data["type"]})')
            if legend_handles:
                ax.legend(handles=legend_handles, bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=9,
                         title='Used spots', title_fontsize=9)
            ax.grid(True, alpha=0.3)
            ax.set_xlim(0, TIME_INTERVALS)

            # Y-axis: show all active spots in the system (same scale in every chart)
            ax.set_ylim(-0.5, total_spots_val - 0.5)
            ax.set_yticks(range(total_spots_val))
            # Y-axis labels with spot info
            y_labels = []
            for s in range(total_spots_val):
                si = spot_info.get(s, {'charger_type': 'N/A', 'max_power': 0})
                ct_name = si['charger_type'] if si['charger_type'] else 'N/A'
                ct_power = si['max_power']
                y_labels.append(f"Spot {s+1}\n({ct_name}, {ct_power} kW)")
            ax.set_yticklabels(y_labels, fontsize=8)

            set_time_axis(ax)
            plt.tight_layout()
            plt.subplots_adjust(right=0.82)  # Space for the legend on the right
            plt.savefig(os.path.join(DASHBOARDS_DIR, f'dashboard_03_{idx+1}_spots_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
            plt.close()
        print(f"  Dashboard 3: Spot occupancy for {num_slots} electric trucks created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 3', str(e)))
        print(f"  Dashboard 3: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 4: Tour activity per electric truck (one chart each), numbered from 1
    # -------------------------------------------------------------------------
    try:
        from matplotlib.patches import Patch
        for idx, slot_data in enumerate(active_slots):
            i = slot_data['slot']
            fig, ax = plt.subplots(figsize=(16, 4))
            on_tour = [on_any_tour[i, t].X if (i, t) in on_any_tour else 0 for t in range(TIME_INTERVALS)]

            # One bar per interval: orange = on tour, green = at the depot
            for t in range(TIME_INTERVALS):
                if on_tour[t] > 0.5:
                    ax.barh(0, 1, left=t, height=0.6, color='orange', alpha=0.8)
                else:
                    ax.barh(0, 1, left=t, height=0.6, color='green', alpha=0.5)

            ax.set_xlabel('Time of day', fontsize=11)
            ax.set_ylabel('')  # No y-axis label needed
            ax.set_title(f'Dashboard 4.{idx+1}: Tour activity - E-Truck {idx+1} ({slot_data["type"]})',
                        fontsize=13, fontweight='bold')
            ax.set_ylim(-0.5, 0.5)
            ax.set_yticks([0])
            ax.set_yticklabels([f'E-Truck {idx+1}'], fontsize=10)
            ax.grid(True, alpha=0.3, axis='x')
            ax.set_xlim(0, TIME_INTERVALS)
            set_time_axis(ax)

            # Legend outside on the right
            legend_elements = [
                Patch(facecolor='orange', alpha=0.8, label='On tour'),
                Patch(facecolor='green', alpha=0.5, label='At the depot (can charge)')
            ]
            ax.legend(handles=legend_elements, bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=10)

            plt.tight_layout()
            plt.subplots_adjust(right=0.80)  # Space for the legend on the right
            plt.savefig(os.path.join(DASHBOARDS_DIR, f'dashboard_04_{idx+1}_tours_slot{i}.png'), dpi=150, bbox_inches='tight')
            plt.close()
        print(f"  Dashboard 4: Tour activity for {num_slots} electric trucks created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 4', str(e)))
        print(f"  Dashboard 4: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 5: SOC and charging power combined per electric truck, numbered from 1
    # Shows tour markers, tour ids and separators between tours
    # -------------------------------------------------------------------------
    try:
        for idx, slot_data in enumerate(active_slots):
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 8), sharex=True)
            soc_values = slot_data['soc']
            power_values = slot_data['power']
            battery_capacity = slot_data['cap']
            soc_max = max(soc_values)
            slot_tours = slot_data['tours']

            # Mark the tour times in the background (both subplots)
            # Sort the tours by start time
            tours_sorted = sorted(slot_tours, key=lambda j: routes[j]['start_interval'])
            prev_end = None
            for j in tours_sorted:
                start_t = routes[j]['start_interval']
                end_t = routes[j]['end_interval']
                tour_id = routes[j]['route_id']

                # Orange background for the tour time
                ax1.axvspan(start_t, end_t, alpha=0.15, color='orange')
                ax2.axvspan(start_t, end_t, alpha=0.15, color='orange')

                # Tour id as text in the middle of the area (at the top of the SOC chart)
                mid_t = (start_t + end_t) / 2
                ax1.text(mid_t, soc_max * 0.95, tour_id, ha='center', va='top',
                        fontsize=9, fontweight='bold', color='darkorange',
                        bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.7))

                # Separator only if tours are driven back to back (without time at the depot)
                # This means the next tour starts exactly when the previous one ends (at most 1 interval = 15 min buffer)
                if prev_end is not None and start_t <= prev_end:  # Tour starts before or when the previous one ends
                    ax1.axvline(x=start_t, color='darkorange', linestyle='--', linewidth=1.5, alpha=0.8)
                    ax2.axvline(x=start_t, color='darkorange', linestyle='--', linewidth=1.5, alpha=0.8)
                prev_end = end_t

            # SOC profile with reference lines
            ax1.fill_between(range(TIME_INTERVALS), soc_values, alpha=0.4, color='green', label='SOC profile')
            ax1.plot(range(TIME_INTERVALS), soc_values, 'g-', linewidth=2)
            ax1.axhline(y=soc_max, color='red', linestyle='--', linewidth=1.5,
                       label=f'Max. SOC: {soc_max:.2f} kWh ({soc_max/battery_capacity*100:.1f}%)')
            ax1.set_ylabel('SOC (kWh)', fontsize=11)
            ax1.set_title(f'Dashboard 5.{idx+1}: SOC + charging power - E-Truck {idx+1} ({slot_data["type"]}) - {len(slot_tours)} tours',
                         fontsize=13, fontweight='bold')
            ax1.grid(True, alpha=0.3)
            ax1.set_ylim(0, soc_max * 1.15)
            # Legend with a note on the tours
            from matplotlib.patches import Patch
            legend_elements_1 = [
                Patch(facecolor='green', alpha=0.4, label='SOC profile'),
                Patch(facecolor='orange', alpha=0.15, label='On tour'),
                plt.Line2D([0], [0], color='red', linestyle='--', linewidth=1.5, label=f'Max. SOC: {soc_max:.2f} kWh'),
            ]
            ax1.legend(handles=legend_elements_1, bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=9)

            # Charging power
            max_power = max(power_values) if power_values else 0
            ax2.bar(range(TIME_INTERVALS), power_values, color='blue', alpha=0.7, width=1.0, label='Charging power')
            if max_power > 0:
                ax2.axhline(y=max_power, color='red', linestyle='--', linewidth=1.5,
                           label=f'Max. power: {max_power:.2f} kW')
            ax2.set_xlabel('Time of day', fontsize=11)
            ax2.set_ylabel('Charging power (kW)', fontsize=11)
            ax2.grid(True, alpha=0.3, axis='y')
            ax2.set_xlim(0, TIME_INTERVALS)
            # Legend
            legend_elements_2 = [
                Patch(facecolor='blue', alpha=0.7, label='Charging power'),
                Patch(facecolor='orange', alpha=0.15, label='On tour (no charging)'),
            ]
            if max_power > 0:
                legend_elements_2.append(plt.Line2D([0], [0], color='red', linestyle='--', linewidth=1.5,
                                                    label=f'Max: {max_power:.2f} kW'))
            ax2.legend(handles=legend_elements_2, bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=9)
            set_time_axis(ax2)

            plt.tight_layout()
            plt.subplots_adjust(right=0.82)  # Space for the legends on the right
            plt.savefig(os.path.join(DASHBOARDS_DIR, f'dashboard_05_{idx+1}_combined_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
            plt.close()
        print(f"  Dashboard 5: SOC and charging power for {num_slots} electric trucks created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 5', str(e)))
        print(f"  Dashboard 5: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 6: Depot overview - all SOC profiles, numbered from 1
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(16, 8))
        colors_truck = [plt.cm.tab10(i) for i in range(num_slots)]  # Discrete colors
        for idx, slot_data in enumerate(active_slots):
            ax.plot(range(TIME_INTERVALS), slot_data['soc'], linewidth=2,
                    color=colors_truck[idx], label=f'E-Truck {idx+1} ({slot_data["type"]})')
        ax.set_xlabel('Time (15-min intervals)')
        ax.set_ylabel('SOC (kWh) - normalized to baseline 0')
        ax.set_title('Dashboard 6: Depot overview - all SOC profiles (normalized)')
        ax.legend(loc='upper right', ncol=2)
        ax.grid(True, alpha=0.3)
        ax.set_xlim(0, TIME_INTERVALS)
        set_time_axis(ax)
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_06_depot_all_soc.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 6: Depot overview of all SOC profiles created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 6', str(e)))
        print(f"  Dashboard 6: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 7: Depot overview - stacked charging power of all trucks, numbered from 1
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(16, 8))
        colors_truck = [plt.cm.tab10(i) for i in range(num_slots)]  # Discrete colors
        bottom = np.zeros(TIME_INTERVALS)
        for idx, slot_data in enumerate(active_slots):
            power_values = np.array(slot_data['power'])
            ax.bar(range(TIME_INTERVALS), power_values, bottom=bottom,
                   color=colors_truck[idx], label=f'E-Truck {idx+1}', alpha=0.8, width=1.0)
            bottom += power_values
        ax.set_xlabel('Time (15-min intervals)')
        ax.set_ylabel('Charging power (kW)')
        ax.set_title('Dashboard 7: Depot overview - stacked charging power')
        ax.legend(loc='upper right', ncol=2)
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_xlim(0, TIME_INTERVALS)
        set_time_axis(ax)
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_07_depot_stacked_power.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 7: Stacked charging power of the depot created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 7', str(e)))
        print(f"  Dashboard 7: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 8: Depot overview - spot occupancy timeline
    # Shows the spot number (from 1), the charger type and its maximum power
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(16, 10))
        colors_truck = [plt.cm.tab10(i) for i in range(num_slots)]  # Discrete colors
        # Create the legend for the truck colors (electric trucks numbered from 1)
        legend_handles = []
        for idx, slot_data in enumerate(active_slots):
            legend_handles.append(plt.Rectangle((0,0), 1, 1, color=colors_truck[idx],
                                                label=f'E-Truck {idx+1} ({slot_data["type"]})'))
        for s in range(total_spots_val):
            for idx, slot_data in enumerate(active_slots):
                i = slot_data['slot']
                spot_usage = [at_spot[i, s, t].X for t in range(TIME_INTERVALS)]
                for t in range(TIME_INTERVALS):
                    if spot_usage[t] > 0.5:
                        ax.barh(s, 1, left=t, height=0.8, color=colors_truck[idx], alpha=0.8)
        ax.set_xlabel('Time (15-min intervals)')
        ax.set_ylabel('Charging spot (no., charger, max. power)')
        ax.set_title('Dashboard 8: Depot overview - spot occupancy timeline (with charger info)')
        ax.set_xlim(0, TIME_INTERVALS)
        # Y-axis: spots numbered from 1, with charger info
        ax.set_ylim(-0.5, total_spots_val - 0.5)
        ax.set_yticks(range(total_spots_val))
        # Create the y-axis labels with spot number (from 1), charger type and maximum power
        y_labels = []
        for s in range(total_spots_val):
            si = spot_info.get(s, {'charger_type': 'N/A', 'max_power': 0})
            ct_name = si['charger_type'] if si['charger_type'] else 'N/A'
            ct_power = si['max_power']
            y_labels.append(f"Spot {s+1} ({ct_name}, {ct_power} kW)")
        ax.set_yticklabels(y_labels, fontsize=9)
        set_time_axis(ax)
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        # Legend below the chart, spread over the full width
        plt.subplots_adjust(bottom=0.18)
        ncols = min(len(legend_handles), 6)  # At most 6 columns to use the full width
        fig.legend(handles=legend_handles, loc='upper center', bbox_to_anchor=(0.5, 0.08),
                  ncol=ncols, fontsize=9, frameon=True, fancybox=True,
                  columnspacing=2.0, handletextpad=0.5)
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_08_depot_spots_timeline.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 8: Spot occupancy timeline of the depot created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 8', str(e)))
        print(f"  Dashboard 8: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 9: Charger usage per position
    # Shows the number (from 1), the charger type and its maximum power
    # -------------------------------------------------------------------------
    try:
        for k in range(num_chargers_purchased):
            fig, ax = plt.subplots(figsize=(14, 6))
            start_spot = k * 2
            end_spot = min(start_spot + 2, total_spots_val)

            # Get the charger info for this position
            si = spot_info.get(start_spot, {'charger_type': 'N/A', 'max_power': 0})
            ct_name = si['charger_type'] if si['charger_type'] else 'N/A'
            ct_power = si['max_power']

            # Colors for the two spots
            spot_colors = ['#1976D2', '#FF9800']  # Blue, orange

            for idx_s, s in enumerate(range(start_spot, end_spot)):
                total_power = []
                for t in range(TIME_INTERVALS):
                    p = sum(at_spot[slot_data['slot'], s, t].X * slot_data['power'][t] for slot_data in active_slots)
                    total_power.append(p)
                # Step plot instead of a line plot, because the time intervals are discrete
                # where='post' means: the value applies from this point in time (until the next one)
                ax.step(range(TIME_INTERVALS), total_power, where='post', linewidth=2,
                       color=spot_colors[idx_s % 2], label=f'Spot {s+1}')
                # Optional: fill the area under the curve so that it is easier to see
                ax.fill_between(range(TIME_INTERVALS), total_power, step='post',
                               alpha=0.3, color=spot_colors[idx_s % 2])

            # Maximum power as a horizontal line
            ax.axhline(y=ct_power, color='red', linestyle='--', linewidth=1.5,
                      label=f'Max. power: {ct_power} kW')

            ax.set_xlabel('Time of day', fontsize=11)
            ax.set_ylabel('Charging power (kW)', fontsize=11)
            # Title with the number (from 1) and the charger type
            ax.set_title(f'Dashboard 9.{k+1}: Charger {k+1} ({ct_name}, max. {ct_power} kW) - Spots {start_spot+1} & {start_spot+2}',
                        fontsize=13, fontweight='bold')
            ax.grid(True, alpha=0.3)
            ax.set_xlim(0, TIME_INTERVALS)
            ax.set_ylim(0, ct_power * 1.1 if ct_power > 0 else 100)
            set_time_axis(ax)

            # Legend below the x-axis
            ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.25), ncol=3, fontsize=10, framealpha=0.9)

            # Info box that explains the dynamic power sharing
            info_text = f"""DYNAMIC POWER SHARING:
Each charger has 2 spots. The max. power ({ct_power} kW)
can be split flexibly between both spots.
Examples: {ct_power}+0 | {ct_power//2}+{ct_power//2} | {int(ct_power*0.8)}+{int(ct_power*0.2)} kW"""

            # Info box well below the legend
            fig.text(0.5, -0.55, info_text, fontsize=9,
                    ha='center', va='top', fontfamily='monospace',
                    transform=ax.transAxes,
                    bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.9))

            plt.tight_layout()
            plt.subplots_adjust(bottom=0.42)  # More space for the legend and the info box at the bottom
            plt.savefig(os.path.join(DASHBOARDS_DIR, f'dashboard_09_charger_{k+1}.png'), dpi=150, bbox_inches='tight')
            plt.close()
        print(f"  Dashboard 9: Charger usage for {num_chargers_purchased} charger positions created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 9', str(e)))
        print(f"  Dashboard 9: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 10: Electricity demand of the electric truck fleet over the day
    # Shows the charging power of all electric trucks over the day
    # -------------------------------------------------------------------------
    try:
        if storage_active:
            # With storage: two subplots (grid load + storage activity)
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 12), sharex=True)
        else:
            # Without storage: only one plot for the grid load
            fig, ax1 = plt.subplots(figsize=(16, 8))

        # Upper or only subplot: charging power over the day
        ax1.fill_between(range(TIME_INTERVALS), grid_profile, alpha=0.4, color='#2196F3',
                        label=f'E-Truck charging power ({len(active_slots)} vehicles)')
        ax1.plot(range(TIME_INTERVALS), grid_profile, '#1565C0', linewidth=2)

        # Only with storage: show a separate line for the grid import
        if storage_active:
            ax1.fill_between(range(TIME_INTERVALS), grid_import_profile, alpha=0.3, color='#4CAF50',
                            label='Actual grid import (after storage)')
            ax1.plot(range(TIME_INTERVALS), grid_import_profile, '#2E7D32', linewidth=2)
            ax1.axhline(y=GRID_MAX, color='#1565C0', linestyle='--', linewidth=1.5, alpha=0.7,
                       label=f'Max. charging power: {GRID_MAX:.2f} kW')
            ax1.axhline(y=peak_grid_import_value, color='#2E7D32', linestyle='--', linewidth=2,
                       label=f'Max. grid import (for the demand charge): {peak_grid_import_value:.2f} kW')
        else:
            # Without storage: charging power = grid import
            ax1.axhline(y=peak_grid_import_value, color='#1565C0', linestyle='--', linewidth=2,
                       label=f'Max. power (peak): {peak_grid_import_value:.2f} kW')

        # Grid connection limit (upper bound)
        if grid_upgrade_active:
            grid_label = f'Grid connection limit (upgraded): {grid_max_power_value:.2f} kW'
            ax1.axhline(y=GRID_MAX_POWER_BASE, color='#FF9800', linestyle=':', linewidth=1.5, alpha=0.7,
                       label=f'Base grid connection: {GRID_MAX_POWER_BASE:.2f} kW')
        else:
            grid_label = f'Grid connection limit: {grid_max_power_value:.2f} kW'
        ax1.axhline(y=grid_max_power_value, color='#D32F2F', linestyle=':', linewidth=2, label=grid_label)

        # Mark the peak: find its first occurrence
        peak_indices = np.where(np.array(grid_import_profile) >= peak_grid_import_value - 0.01)[0]
        if len(peak_indices) > 0:
            peak_time_grid = peak_indices[0]
            peak_time_hour = (peak_time_grid * 15) // 60
            peak_minute = (peak_time_grid * 15) % 60
            peak_time_str = f'{peak_time_hour:02d}:{peak_minute:02d}'

            # Mark it only if the peak is not 0
            if peak_grid_import_value > 0:
                ax1.axvline(x=peak_time_grid, color='#757575', linestyle=':', alpha=0.5)
                ax1.annotate(f'Peak: {peak_time_str}',
                            xy=(peak_time_grid, peak_grid_import_value),
                            xytext=(peak_time_grid + 8, peak_grid_import_value * 0.85),
                            fontsize=9, color='#424242',
                            arrowprops=dict(arrowstyle='->', color='#757575', lw=1))

        ax1.set_ylabel('Power (kW)', fontsize=11)
        title_suffix = " - GRID UPGRADED" if grid_upgrade_active else ""
        if storage_active:
            main_title = f'Dashboard 10: E-Truck fleet electricity demand (with storage){title_suffix}'
        else:
            main_title = f'Dashboard 10: E-Truck fleet electricity demand over the day{title_suffix}'
        ax1.set_title(main_title, fontsize=13, fontweight='bold')
        ax1.grid(True, alpha=0.3)
        ax1.set_xlim(0, TIME_INTERVALS)
        set_time_axis(ax1)

        # Info box with explanations
        if storage_active:
            info_text = f"""WHAT DOES THIS CHART SHOW?
Blue area: charging power of all E-Trucks → electricity the trucks need for charging
Green area: actual grid import → after subtracting the storage discharge
Dashed lines: maximum values → determine the demand charge (EUR/kW/year)
Storage savings: {GRID_MAX - peak_grid_import_value:.2f} kW peak reduction"""
        else:
            # Compute the utilization
            utilization = (peak_grid_import_value / grid_max_power_value * 100) if grid_max_power_value > 0 else 0
            info_text = f"""WHAT DOES THIS CHART SHOW?
Blue area: total charging power → all E-Trucks that are charging at that time
Peak load: {peak_grid_import_value:.2f} kW → determines the demand charge ({ELECTRICITY_DEMAND_CHARGE:.0f} EUR/kW/year) → cost: {peak_grid_import_value * ELECTRICITY_DEMAND_CHARGE:,.0f} EUR/year
Grid utilization: {utilization:.1f}% → peak / grid connection limit"""

        # Lower subplot: storage activity (only with storage)
        if storage_active:
            ax2.fill_between(range(TIME_INTERVALS), storage_charge_profile, alpha=0.5, color='orange', label='Storage charge')
            ax2.fill_between(range(TIME_INTERVALS), [-x for x in storage_discharge_profile], alpha=0.5, color='purple', label='Storage discharge')
            ax2.plot(range(TIME_INTERVALS), storage_charge_profile, 'orange', linewidth=1.5)
            ax2.plot(range(TIME_INTERVALS), [-x for x in storage_discharge_profile], 'purple', linewidth=1.5)
            ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5)

            ax2.text(0.02, 0.95, f'Storage: {storage_power_value:.2f} kW / {storage_capacity_value:.2f} kWh',
                    transform=ax2.transAxes, fontsize=10, verticalalignment='top',
                    bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

            ax2.set_xlabel('Time', fontsize=11)
            ax2.set_ylabel('Storage power (kW)', fontsize=11)
            ax2.set_title('Battery storage: charge (+) and discharge (-)', fontsize=12, fontweight='bold')
            ax2.grid(True, alpha=0.3)
            set_time_axis(ax2)

        # Legend below the x-axis (for ax1)
        ax1.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=9)

        # Info box far below the legend
        fig.text(0.5, -0.08, info_text, ha='center', va='top', fontsize=9,
                family='monospace', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.95))

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.28)  # Space for the legend and the info box at the bottom
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_10_peak_analysis.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print(f"  Dashboard 10: Electricity demand of the electric truck fleet created {'(with storage)' if storage_active else '(without storage)'}")
    except Exception as e:
        dashboard_errors.append(('Dashboard 10', str(e)))
        print(f"  Dashboard 10: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 11: Peak load distribution as a histogram (charging load and grid import)
    # The titles depend on the storage status
    # -------------------------------------------------------------------------
    try:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

        # Left: histogram of the charging load
        ax1.hist(grid_profile, bins=20, color='blue', alpha=0.7, edgecolor='black')
        ax1.axvline(x=peak_actual, color='red', linestyle='--', linewidth=2, label=f'Peak: {peak_actual:.1f} kW')
        ax1.axvline(x=np.mean(grid_profile), color='orange', linestyle='--', linewidth=2,
                   label=f'Mean: {np.mean(grid_profile):.1f} kW')
        ax1.set_xlabel('Charging load (kW)')
        ax1.set_ylabel('Frequency (intervals)')
        ax1.set_title('Charging load of the E-Trucks')
        ax1.legend()
        ax1.grid(True, alpha=0.3)

        # Right: histogram of the grid import (the title depends on the storage)
        ax2.hist(grid_import_profile, bins=20, color='green', alpha=0.7, edgecolor='black')
        ax2.axvline(x=peak_grid_import_value, color='red', linestyle='--', linewidth=2, label=f'Peak: {peak_grid_import_value:.1f} kW')
        ax2.axvline(x=GRID_IMPORT_MEAN, color='orange', linestyle='--', linewidth=2,
                   label=f'Mean: {GRID_IMPORT_MEAN:.1f} kW')
        ax2.set_xlabel('Grid import (kW)')
        ax2.set_ylabel('Frequency (intervals)')
        # The title depends on the storage status
        if storage_active:
            ax2.set_title('Grid import (after storage)')
        else:
            ax2.set_title('Grid import (= charging load)')
        ax2.legend()
        ax2.grid(True, alpha=0.3)

        plt.suptitle('Dashboard 11: Peak load distribution - charging load vs. grid import', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_11_peak_histogram.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 11: Peak load histogram created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 11', str(e)))
        print(f"  Dashboard 11: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DATA for DASHBOARDS 12 & 13: complete cost breakdown
    # -------------------------------------------------------------------------
    # Important: use truck_counts to stay consistent with the objective function
    # truck_counts comes from num_trucks_type (= the same variable as in the objective function)

    # Fixed cost of the electric trucks, consistent with the objective function
    etruck_capex = sum(truck_counts.get(et, 0) * truck_data[et]['capex_yearly'] for et in ETRUCK_TYPES)
    etruck_opex = sum(truck_counts.get(et, 0) * truck_data[et]['opex_yearly'] for et in ETRUCK_TYPES)
    etruck_ghg_credit = sum(truck_counts.get(et, 0) * truck_data[et].get('ghg_credit_yearly', 0) for et in ETRUCK_TYPES)  # GHG quota credit: 1,000 EUR per electric truck

    # Fixed cost of the diesel trucks
    diesel_capex = truck_counts.get('Diesel', 0) * truck_data['Diesel']['capex_yearly']
    diesel_opex = truck_counts.get('Diesel', 0) * truck_data['Diesel']['opex_yearly']
    diesel_vehicle_tax = truck_counts.get('Diesel', 0) * truck_data['Diesel']['vehicle_tax_yearly']  # Vehicle tax of the diesel trucks

    # Check that truck_counts and active_slots are consistent
    num_etrucks_from_counts = sum(truck_counts.get(et, 0) for et in ETRUCK_TYPES)
    num_etrucks_from_slots = len(active_slots)
    if num_etrucks_from_counts != num_etrucks_from_slots:
        print(f"  *** WARNING: inconsistent values, truck_counts={num_etrucks_from_counts}, active_slots={num_etrucks_from_slots} ***")

    # Charger cost
    charger_capex = sum(int(z[ct].X) * charger_data[ct]["capex_yearly"] for ct in CHARGER_TYPES)
    charger_opex = sum(int(z[ct].X) * charger_data[ct]["opex_yearly"] for ct in CHARGER_TYPES)

    # Energy cost of the electric trucks (energy price of electricity), uses the value computed above
    energy_cost_etruck = energy_cost_total

    # Energy cost of the diesel trucks, split into fuel and toll
    diesel_fuel_total = 0
    diesel_toll_total = 0
    for i in range(n):
        if w[i, 'Diesel'].X > 0.5:
            diesel_fuel_total += fuel_costs[i]
            diesel_toll_total += toll_costs[i]
    energy_cost_diesel = diesel_fuel_total + diesel_toll_total  # For compatibility

    # Other electricity cost (demand charge and base fee)
    electricity_demand_charge = peak_grid_import_value * ELECTRICITY_DEMAND_CHARGE
    electricity_base_fee = ELECTRICITY_BASE_FEE

    # Grid upgrade cost
    grid_upgrade_cost = GRID_UPGRADE_COST if grid_upgrade_active else 0

    # Text with the active options for the titles
    config_parts = []
    if storage_active:
        config_parts.append("Storage")
    if grid_upgrade_active:
        config_parts.append("Grid upgrade")
    config_string = f" ({', '.join(config_parts)})" if config_parts else ""

    # -------------------------------------------------------------------------
    # DASHBOARD 12: Cost breakdown - pie chart (cost only, no credits)
    # -------------------------------------------------------------------------
    try:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 9))

        # All cost items for the pie chart (positive values only)
        pie_data = []
        if etruck_capex > 0:
            pie_data.append(('E-Truck CAPEX', etruck_capex, '#2196F3'))
        if etruck_opex > 0:
            pie_data.append(('E-Truck OPEX', etruck_opex, '#64B5F6'))
        if diesel_capex > 0:
            pie_data.append(('Diesel CAPEX', diesel_capex, '#795548'))
        if diesel_opex > 0:
            pie_data.append(('Diesel OPEX', diesel_opex, '#A1887F'))
        if diesel_vehicle_tax > 0:
            pie_data.append(('Diesel vehicle tax', diesel_vehicle_tax, '#8D6E63'))
        if charger_capex > 0:
            pie_data.append(('Charger CAPEX', charger_capex, '#9C27B0'))
        if charger_opex > 0:
            pie_data.append(('Charger OPEX', charger_opex, '#BA68C8'))
        if energy_cost_etruck > 0:
            pie_data.append(('Electricity (energy price)', energy_cost_etruck, '#FFEB3B'))
        if electricity_demand_charge > 0:
            pie_data.append(('Electricity (demand charge)', electricity_demand_charge, '#FFC107'))
        if electricity_base_fee > 0:
            pie_data.append(('Electricity (base fee)', electricity_base_fee, '#FF9800'))
        if diesel_fuel_total > 0:
            pie_data.append(('Diesel fuel', diesel_fuel_total, '#607D8B'))
        if diesel_toll_total > 0:
            pie_data.append(('Diesel toll', diesel_toll_total, '#455A64'))
        if storage_total > 0:
            pie_data.append(('Battery storage', storage_total, '#00BCD4'))
        if grid_upgrade_cost > 0:
            pie_data.append(('Grid upgrade', grid_upgrade_cost, '#E91E63'))

        if pie_data:
            pie_labels = [d[0] for d in pie_data]
            pie_values = [d[1] for d in pie_data]
            pie_colors = [d[2] for d in pie_data]

            wedges, texts, autotexts = ax1.pie(pie_values, labels=pie_labels, autopct='%1.1f%%',
                                                colors=pie_colors, startangle=90, pctdistance=0.75)
            for autotext in autotexts:
                autotext.set_fontsize(8)
            gross_cost = sum(pie_values)
            ax1.set_title(f'Gross cost: {gross_cost:,.2f} EUR/year\n(without GHG quota credit)', fontsize=11)
        else:
            ax1.text(0.5, 0.5, 'No cost', ha='center', va='center', fontsize=14)

        # Right: net cost after the GHG quota credit, as a text summary
        ax2.axis('off')
        net_cost = model.objVal

        summary = f"""
COMPLETE COST OVERVIEW
{'='*50}

VEHICLES - ELECTRIC TRUCKS:
  CAPEX (purchase):           {etruck_capex:>12,.2f} EUR/year
  OPEX (operation):           {etruck_opex:>12,.2f} EUR/year
  GHG quota credit:           {-etruck_ghg_credit:>12,.2f} EUR/year
  ─────────────────────────────────────────────
  Total electric trucks:      {etruck_capex + etruck_opex - etruck_ghg_credit:>12,.2f} EUR/year

VEHICLES - DIESEL TRUCKS:
  CAPEX (purchase):           {diesel_capex:>12,.2f} EUR/year
  OPEX (operation):           {diesel_opex:>12,.2f} EUR/year
  Vehicle tax:                {diesel_vehicle_tax:>12,.2f} EUR/year
  Fuel cost:                  {diesel_fuel_total:>12,.2f} EUR/year
  Toll cost:                  {diesel_toll_total:>12,.2f} EUR/year
  ─────────────────────────────────────────────
  Total diesel trucks:        {diesel_capex + diesel_opex + diesel_vehicle_tax + diesel_fuel_total + diesel_toll_total:>12,.2f} EUR/year

CHARGING INFRASTRUCTURE:
  Charger CAPEX:              {charger_capex:>12,.2f} EUR/year
  Charger OPEX:               {charger_opex:>12,.2f} EUR/year
  ─────────────────────────────────────────────
  Total chargers:             {charger_capex + charger_opex:>12,.2f} EUR/year

ELECTRICITY COST:
  Energy price (kWh):         {energy_cost_etruck:>12,.2f} EUR/year
  Demand charge (peak):       {electricity_demand_charge:>12,.2f} EUR/year
  Base fee:                   {electricity_base_fee:>12,.2f} EUR/year
  ─────────────────────────────────────────────
  Total electricity:          {energy_cost_etruck + electricity_demand_charge + electricity_base_fee:>12,.2f} EUR/year

OPTIONAL COMPONENTS:
  Battery storage:            {storage_total:>12,.2f} EUR/year
  Grid upgrade:               {grid_upgrade_cost:>12,.2f} EUR/year

{'='*50}
NET TOTAL COST:               {net_cost:>12,.2f} EUR/year
(= optimal solution from Gurobi)
{'='*50}
"""
        ax2.text(0.05, 0.95, summary, transform=ax2.transAxes, fontsize=9,
                verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle='round', facecolor='#F5F5F5', alpha=0.9))

        plt.suptitle(f'Dashboard 12: Cost breakdown{config_string}', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_12_cost_breakdown.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 12: Cost breakdown created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 12', str(e)))
        print(f"  Dashboard 12: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 13: Cost breakdown - bar chart with credits
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(18, 10))

        # All items one by one (including the negative GHG quota credit)
        all_items = []
        if etruck_capex > 0:
            all_items.append(('E-Truck\nCAPEX', etruck_capex, '#2196F3'))
        if etruck_opex > 0:
            all_items.append(('E-Truck\nOPEX', etruck_opex, '#64B5F6'))
        if etruck_ghg_credit > 0:
            all_items.append(('GHG quota\ncredit', -etruck_ghg_credit, '#4CAF50'))  # Negative = credit
        if diesel_capex > 0:
            all_items.append(('Diesel\nCAPEX', diesel_capex, '#795548'))
        if diesel_opex > 0:
            all_items.append(('Diesel\nOPEX', diesel_opex, '#A1887F'))
        if diesel_vehicle_tax > 0:
            all_items.append(('Diesel\nvehicle tax', diesel_vehicle_tax, '#8D6E63'))
        if diesel_fuel_total > 0:
            all_items.append(('Diesel\nfuel', diesel_fuel_total, '#607D8B'))
        if diesel_toll_total > 0:
            all_items.append(('Diesel\ntoll', diesel_toll_total, '#455A64'))
        if charger_capex > 0:
            all_items.append(('Charger\nCAPEX', charger_capex, '#9C27B0'))
        if charger_opex > 0:
            all_items.append(('Charger\nOPEX', charger_opex, '#BA68C8'))
        if energy_cost_etruck > 0:
            all_items.append(('Electricity\n(energy)', energy_cost_etruck, '#FFEB3B'))
        if electricity_demand_charge > 0:
            all_items.append(('Electricity\n(demand)', electricity_demand_charge, '#FFC107'))
        if electricity_base_fee > 0:
            all_items.append(('Electricity\n(base fee)', electricity_base_fee, '#FF9800'))
        if storage_total > 0:
            all_items.append(('Battery\nstorage', storage_total, '#00BCD4'))
        if grid_upgrade_cost > 0:
            all_items.append(('Grid\nupgrade', grid_upgrade_cost, '#E91E63'))

        if all_items:
            labels = [item[0] for item in all_items]
            values = [item[1] for item in all_items]
            colors = [item[2] if item[1] > 0 else '#4CAF50' for item in all_items]  # Green for negative values

            # Create the bars
            x_pos = np.arange(len(labels))
            bars = ax.bar(x_pos, values, color=colors, edgecolor='black', alpha=0.85)

            ax.set_xticks(x_pos)
            ax.set_xticklabels(labels, rotation=0, ha='center', fontsize=9)
            ax.set_ylabel('EUR/year', fontsize=11)
            ax.axhline(y=0, color='black', linewidth=0.8)
            ax.grid(True, alpha=0.3, axis='y')

            # Values on the bars
            for bar, val in zip(bars, values):
                height = bar.get_height()
                if val >= 0:
                    ax.text(bar.get_x() + bar.get_width()/2, height + max(values)*0.01,
                            f'{val:,.0f}', ha='center', va='bottom', fontsize=8, fontweight='bold')
                else:
                    ax.text(bar.get_x() + bar.get_width()/2, height - max(values)*0.03,
                            f'{val:,.0f}', ha='center', va='top', fontsize=8, fontweight='bold', color='darkgreen')

            # Total bar at the end
            net_total = model.objVal
            total_bar = ax.bar(len(labels), net_total, color='#1976D2', edgecolor='black', linewidth=2, alpha=0.9)
            ax.text(len(labels), net_total + max(values)*0.01,
                    f'TOTAL\n{net_total:,.0f}', ha='center', va='bottom', fontsize=10, fontweight='bold', color='#1976D2')

            # Space for the label of the total
            ax.set_ylim(top=max(max(values), net_total) * 1.08)

            # Extend the x-axis for the total
            all_labels = labels + ['TOTAL']
            ax.set_xticks(range(len(all_labels)))
            ax.set_xticklabels(all_labels, rotation=0, ha='center', fontsize=9)

            # Legend (outside, below the chart) with every category
            from matplotlib.patches import Patch
            legend_elements = []

            # Add every item of all_items to the legend
            for item_label, item_value, item_color in all_items:
                # Label without line breaks for the legend
                clean_label = item_label.replace('\n', ' ')
                legend_elements.append(
                    Patch(facecolor=item_color if item_value > 0 else '#4CAF50',
                          edgecolor='black', label=clean_label)
                )

            # Total bar at the end of the legend
            legend_elements.append(
                Patch(facecolor='#1976D2', edgecolor='black', label='TOTAL (net)')
            )

            # Legend in several columns below the chart
            ncols = min(5, len(legend_elements))  # At most 5 columns
            ax.legend(handles=legend_elements, loc='upper center', bbox_to_anchor=(0.5, -0.08),
                     ncol=ncols, fontsize=9, frameon=True, fancybox=True)

        else:
            ax.text(0.5, 0.5, 'No cost', ha='center', va='center', fontsize=14)

        # Info box with an explanation
        info_text = f"""Optimal total cost: {model.objVal:,.2f} EUR/year
Green bars = credits (subtracted)"""

        ax.text(0.02, 0.98, info_text, transform=ax.transAxes, fontsize=9,
                verticalalignment='top', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.9))

        plt.title(f'Dashboard 13: Complete cost breakdown{config_string}', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.subplots_adjust(bottom=0.18)  # More space for the large legend at the bottom
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_13_cost_bars.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 13: Cost bars created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 13', str(e)))
        print(f"  Dashboard 13: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 14: KPI overview (diesel + electric truck fleet)
    # -------------------------------------------------------------------------
    try:
        fig, axes = plt.subplots(2, 3, figsize=(20, 14))
        fig.suptitle('Dashboard 14: Fleet and cost overview (Diesel + E-Truck)',
                     fontsize=16, fontweight='bold', y=0.98)

        # === COLLECT DATA ===
        # Electric truck data
        num_etrucks = len(active_slots)
        etruck_type_counts = {}
        for slot_data in active_slots:
            et = slot_data['type']
            etruck_type_counts[et] = etruck_type_counts.get(et, 0) + 1

        # Diesel truck data
        num_diesel_trucks = int(num_trucks_type['Diesel'].X)
        diesel_tours = [j for j in range(n) if w[j, 'Diesel'].X > 0.5]
        etruck_tours = [j for j in range(n) if any(w[j, et].X > 0.5 for et in ETRUCK_TYPES)]

        # Energy data
        total_energy_day = sum(sum(slot_data['power']) * INTERVAL_HOURS for slot_data in active_slots)
        total_energy_year = total_energy_day * OPERATING_DAYS

        # Diesel consumption from truck_data
        diesel_consumption_per_100km = truck_data['Diesel']['avg_diesel_per_100km']
        diesel_km_total = sum(routes[j]['distance_total'] for j in diesel_tours)
        diesel_consumption_per_day = (diesel_km_total / 100) * diesel_consumption_per_100km
        diesel_consumption_year = diesel_consumption_per_day * OPERATING_DAYS
        diesel_cost_year = diesel_consumption_year * DIESEL_PRICE

        # CO2 calculation with the defined constants
        co2_diesel_year = diesel_consumption_year * CO2_DIESEL_PER_LITER / 1000  # in metric tons
        co2_etruck_year = total_energy_year * CO2_ELECTRICITY_PER_KWH / 1000  # in metric tons
        co2_saved = co2_diesel_year - co2_etruck_year if num_diesel_trucks > 0 else 0

        # === SUBPLOT 1: Fleet overview (bar chart) ===
        ax1 = axes[0, 0]
        fleet_labels = []
        fleet_counts = []
        fleet_colors = []

        # Diesel first
        if num_diesel_trucks > 0:
            fleet_labels.append(f'Diesel\n(Diesel-40t)')
            fleet_counts.append(num_diesel_trucks)
            fleet_colors.append('#8B4513')  # Brown for diesel

        # Then the electric trucks by type
        for et, cnt in etruck_type_counts.items():
            fleet_labels.append(f'E-Truck\n({et})')
            fleet_counts.append(cnt)
            fleet_colors.append('#2E8B57')  # Green for electric trucks

        if fleet_counts:
            bars = ax1.bar(fleet_labels, fleet_counts, color=fleet_colors, edgecolor='black', linewidth=1.5)
            for bar, cnt in zip(bars, fleet_counts):
                ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                        str(cnt), ha='center', va='bottom', fontsize=14, fontweight='bold')
        ax1.set_ylabel('Number of vehicles', fontsize=12)
        ax1.set_title('Fleet overview', fontsize=14, fontweight='bold')
        ax1.set_ylim(0, max(fleet_counts) * 1.2 if fleet_counts else 1)
        ax1.grid(axis='y', alpha=0.3)

        # === SUBPLOT 2: Tour distribution (pie chart) ===
        ax2 = axes[0, 1]
        tour_sizes = []
        tour_labels = []
        tour_colors = []

        if len(etruck_tours) > 0:
            tour_sizes.append(len(etruck_tours))
            tour_labels.append(f'E-Truck\n({len(etruck_tours)} tours)')
            tour_colors.append('#2E8B57')
        if len(diesel_tours) > 0:
            tour_sizes.append(len(diesel_tours))
            tour_labels.append(f'Diesel\n({len(diesel_tours)} tours)')
            tour_colors.append('#8B4513')

        if tour_sizes:
            wedges, texts, autotexts = ax2.pie(tour_sizes, labels=tour_labels, colors=tour_colors,
                                               autopct='%1.1f%%', startangle=90,
                                               explode=[0.02]*len(tour_sizes),
                                               textprops={'fontsize': 11})
            for autotext in autotexts:
                autotext.set_fontweight('bold')
        ax2.set_title('Tour distribution by powertrain', fontsize=14, fontweight='bold')

        # === SUBPLOT 3: Charging infrastructure (text info) ===
        ax3 = axes[0, 2]
        ax3.axis('off')

        charger_type_counts = {}
        for ct in CHARGER_TYPES:
            cnt = int(z[ct].X)
            if cnt > 0:
                charger_type_counts[ct] = cnt

        infra_text = "CHARGING INFRASTRUCTURE\n" + "="*35 + "\n\n"
        infra_text += f"Total chargers:        {num_chargers_purchased}\n"
        infra_text += f"Charging spots:        {total_spots_val}\n\n"
        infra_text += "Charger types:\n"
        for ct, cnt in charger_type_counts.items():
            infra_text += f"  • {cnt}x {ct} ({charger_data[ct]['max_power']} kW)\n"

        infra_text += f"\n{'─'*35}\n"
        infra_text += f"Grid connection:       {grid_max_power_value:.2f} kW\n"
        if grid_upgrade_active:
            infra_text += f"  (incl. upgrade +{GRID_UPGRADE_POWER:.2f} kW)\n"
        if storage_active:
            infra_text += f"\nBattery storage:\n"
            infra_text += f"  • Power: {storage_power_value:.2f} kW\n"
            infra_text += f"  • Capacity: {storage_capacity_value:.2f} kWh\n"

        ax3.text(0.1, 0.9, infra_text, transform=ax3.transAxes, fontsize=11,
                verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.3))
        ax3.set_title('Infrastructure', fontsize=14, fontweight='bold')

        # === SUBPLOT 4: Cost breakdown (bar chart) ===
        ax4 = axes[1, 0]

        # Compute the cost components
        cost_labels = []
        cost_values = []
        cost_colors = []

        # Energy cost of the electric trucks
        cost_labels.append('Electricity\n(E-Truck)')
        cost_values.append(energy_cost_total)
        cost_colors.append('#4169E1')

        # Diesel cost
        if diesel_cost_year > 0:
            cost_labels.append('Diesel fuel\n(Diesel-40t)')
            cost_values.append(diesel_cost_year)
            cost_colors.append('#8B4513')

        # Demand charge
        cost_labels.append('Demand\ncharge')
        cost_values.append(peak_cost_total)
        cost_colors.append('#FF6347')

        # Chargers
        cost_labels.append('Charger\ncost')
        cost_values.append(charger_total)
        cost_colors.append('#32CD32')

        # Electric truck fleet (fixed cost)
        cost_labels.append('E-Truck\nfleet')
        cost_values.append(etruck_cost_total)
        cost_colors.append('#9370DB')

        # Storage (if active)
        if storage_active and storage_total > 0:
            cost_labels.append('Battery\nstorage')
            cost_values.append(storage_total)
            cost_colors.append('#FFD700')

        bars = ax4.bar(cost_labels, [v/1000 for v in cost_values], color=cost_colors,
                       edgecolor='black', linewidth=1)
        for bar, val in zip(bars, cost_values):
            ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                    f'{val/1000:.0f}k', ha='center', va='bottom', fontsize=10, fontweight='bold')
        ax4.set_ylabel('Cost (thousand EUR/year)', fontsize=12)
        ax4.set_title('Cost breakdown', fontsize=14, fontweight='bold')
        ax4.grid(axis='y', alpha=0.3)

        # === SUBPLOT 5: Energy & CO2 comparison (text info) ===
        ax5 = axes[1, 1]
        ax5.axis('off')

        energy_text = "ENERGY & ENVIRONMENT\n" + "="*35 + "\n\n"
        energy_text += "E-Truck fleet:\n"
        energy_text += f"  • Energy/day:     {total_energy_day:,.2f} kWh\n"
        energy_text += f"  • Energy/year:    {total_energy_year:,.2f} kWh\n"
        energy_text += f"  • CO₂/year:       {co2_etruck_year:,.1f} t\n\n"

        if num_diesel_trucks > 0:
            energy_text += "Diesel fleet (Diesel-40t):\n"
            energy_text += f"  • Distance/day:   {diesel_km_total:,.0f} km\n"
            energy_text += f"  • Diesel/day:     {diesel_consumption_per_day:,.0f} L\n"
            energy_text += f"  • Diesel/year:    {diesel_consumption_year:,.0f} L\n"
            energy_text += f"  • CO₂/year:       {co2_diesel_year:,.1f} t\n"

        energy_text += f"\n{'─'*35}\n"
        energy_text += f"Peak grid import:   {peak_grid_import_value:,.1f} kW\n"
        if storage_active:
            peak_without_storage = GRID_MAX
            reduction = peak_without_storage - peak_grid_import_value
            energy_text += f"Peak reduction:     {reduction:,.1f} kW\n"

        ax5.text(0.1, 0.9, energy_text, transform=ax5.transAxes, fontsize=11,
                verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.3))
        ax5.set_title('Energy & CO₂', fontsize=14, fontweight='bold')

        # === SUBPLOT 6: Summary / key metrics ===
        ax6 = axes[1, 2]
        ax6.axis('off')

        total_trucks = num_etrucks + num_diesel_trucks
        total_tours = len(etruck_tours) + len(diesel_tours)
        cost_per_tour = model.objVal / total_tours if total_tours > 0 else 0
        cost_per_truck = model.objVal / total_trucks if total_trucks > 0 else 0

        summary_text = "KEY METRICS\n" + "="*35 + "\n\n"
        summary_text += f"Total fleet:        {total_trucks} trucks\n"
        summary_text += f"  • E-Trucks:       {num_etrucks}\n"
        summary_text += f"  • Diesel-40t:     {num_diesel_trucks}\n\n"
        summary_text += f"Total tours:        {total_tours}\n"
        summary_text += f"  • by E-Truck:     {len(etruck_tours)}\n"
        summary_text += f"  • by diesel:      {len(diesel_tours)}\n\n"
        summary_text += f"{'─'*35}\n"
        summary_text += f"TOTAL COST:\n"
        summary_text += f"  {model.objVal:,.2f} EUR/year\n\n"
        summary_text += f"Cost per truck:     {cost_per_truck:,.2f} EUR/year\n"
        summary_text += f"Cost per tour:      {cost_per_tour:,.2f} EUR/year\n"
        if total_energy_year > 0:
            cost_per_kwh = model.objVal / total_energy_year
            summary_text += f"Cost per kWh:       {cost_per_kwh:.3f} EUR\n"

        ax6.text(0.1, 0.9, summary_text, transform=ax6.transAxes, fontsize=11,
                verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.5))
        ax6.set_title('Summary', fontsize=14, fontweight='bold')

        plt.tight_layout(rect=[0, 0, 1, 0.96])
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_14_kpis.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 14: KPI overview (diesel + electric trucks) created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 14', str(e)))
        print(f"  Dashboard 14: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 15: Tour assignment matrix (electric + diesel trucks)
    # Shows every truck on its own (electric and diesel trucks separately)
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(16, 10))

        # Get the diesel tours and the number of diesel trucks
        diesel_tours = [j for j in range(n) if w[j, 'Diesel'].X > 0.5]
        num_diesel_trucks = int(num_trucks_type['Diesel'].X)
        has_diesel = num_diesel_trucks > 0

        # Matrix: electric trucks + diesel trucks (one row per truck)
        total_rows = num_slots + num_diesel_trucks
        tour_matrix = np.zeros((total_rows, n))

        # Find the electric truck types in use and assign color ids
        etruck_types_used = list(set(s['type'] for s in active_slots))
        etruck_type_to_id = {t: i+1 for i, t in enumerate(etruck_types_used)}  # Ids start at 1

        # Electric truck assignments (value = type id for different shades of green)
        for idx_i, slot_data in enumerate(active_slots):
            type_id = etruck_type_to_id[slot_data['type']]
            for j in slot_data['tours']:
                tour_matrix[idx_i, j] = type_id

        # Distribute the diesel tours among the diesel trucks (heuristic by time window)
        # Sort the diesel tours by start time
        diesel_tours_sorted = sorted(diesel_tours, key=lambda j: routes[j]['start_interval'])

        # Assign the tours to the diesel trucks (simple greedy assignment)
        diesel_truck_tours = [[] for _ in range(num_diesel_trucks)]
        diesel_truck_end_times = [0] * num_diesel_trucks  # When is each diesel truck free again?

        for j in diesel_tours_sorted:
            tour_start = routes[j]['start_interval']
            tour_end = routes[j]['end_interval']

            # Find the diesel truck that is free first and can drive this tour
            best_truck = 0
            for d in range(num_diesel_trucks):
                if diesel_truck_end_times[d] <= tour_start:
                    best_truck = d
                    break
                elif diesel_truck_end_times[d] < diesel_truck_end_times[best_truck]:
                    best_truck = d

            diesel_truck_tours[best_truck].append(j)
            diesel_truck_end_times[best_truck] = tour_end

        # Id of the diesel type (after the electric truck types)
        diesel_type_id = len(etruck_types_used) + 1

        # Diesel assignments in the matrix
        for d in range(num_diesel_trucks):
            for j in diesel_truck_tours[d]:
                tour_matrix[num_slots + d, j] = diesel_type_id

        # Discrete colormap: white (0), shades of green for the electric truck types, orange for diesel
        from matplotlib.colors import ListedColormap
        # Shades of green for the electric truck types (light to dark)
        green_shades = ['#81C784', '#4CAF50', '#2E7D32', '#1B5E20']  # Light to dark green
        # Shades of orange for diesel
        orange_shades = ['#FFB74D', '#FF9800', '#F57C00', '#E65100']  # Light to dark orange

        colors = ['white']  # 0 = no assignment
        for i, et in enumerate(etruck_types_used):
            colors.append(green_shades[i % len(green_shades)])
        colors.append(orange_shades[0])  # Diesel

        cmap_discrete = ListedColormap(colors)
        max_val = len(colors) - 1

        im = ax.imshow(tour_matrix, cmap=cmap_discrete, aspect='auto', vmin=0, vmax=max_val)

        # X-axis: tour ids
        tour_ids = [routes[j]['route_id'] for j in range(n)]
        ax.set_xticks(range(n))
        ax.set_xticklabels(tour_ids, rotation=45, ha='right', fontsize=9)
        ax.set_xlabel('Tour')

        # Y-axis: labels for the electric trucks and for each diesel truck
        ax.set_ylabel('Truck')
        ax.set_yticks(range(total_rows))
        y_labels = [f'E-Truck {i+1} ({s["type"]})' for i, s in enumerate(active_slots)]
        for d in range(num_diesel_trucks):
            tour_count = len(diesel_truck_tours[d])
            tour_text = "tour" if tour_count == 1 else "tours"
            y_labels.append(f'Diesel {d+1} [{tour_count} {tour_text}]')
        ax.set_yticklabels(y_labels)

        ax.set_title(f'Dashboard 15: Tour assignment matrix ({num_slots} E-Trucks + {num_diesel_trucks} Diesel)')

        # Grid lines for better readability
        ax.set_xticks(np.arange(-0.5, n, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, total_rows, 1), minor=True)
        ax.grid(which='minor', color='gray', linestyle='-', linewidth=0.5)

        # Legend with one entry per type, below the chart
        from matplotlib.patches import Patch
        legend_elements = []

        # Count the electric truck types
        etruck_counts_by_type = {}
        for s in active_slots:
            etruck_counts_by_type[s['type']] = etruck_counts_by_type.get(s['type'], 0) + 1

        for i, et in enumerate(etruck_types_used):
            count = etruck_counts_by_type.get(et, 0)
            legend_elements.append(
                Patch(facecolor=green_shades[i % len(green_shades)], edgecolor='gray',
                      label=f'Tour served by E-Truck ({et}, {count} units)')
            )

        # Diesel
        legend_elements.append(
            Patch(facecolor=orange_shades[0], edgecolor='gray',
                  label=f'Tour served by diesel truck ({num_diesel_trucks} units)')
        )

        ax.legend(handles=legend_elements, loc='upper center', bbox_to_anchor=(0.5, -0.12),
                 ncol=min(len(legend_elements), 3), fontsize=9, frameon=True)

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.18)  # Space for the legend at the bottom
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_15_tour_matrix.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print(f"  Dashboard 15: Tour matrix created ({num_slots} E-Trucks + {num_diesel_trucks} Diesel)")
    except Exception as e:
        dashboard_errors.append(('Dashboard 15', str(e)))
        print(f"  Dashboard 15: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 16: Energy consumption per tour
    # -------------------------------------------------------------------------
    try:
        # Adapt the width to the number of tours (at least 1 inch per tour)
        fig_width = max(16, n * 1.0)
        fig, ax = plt.subplots(figsize=(fig_width, 8))

        # Find the truck type actually assigned to each tour (electric or diesel)
        tour_to_type = {}
        tour_to_etruck_number = {}
        tour_is_diesel = {}

        # Electric truck assignments
        for idx, slot_data in enumerate(active_slots):
            for j in slot_data['tours']:
                tour_to_type[j] = slot_data['type']
                tour_to_etruck_number[j] = idx + 1  # Numbered from 1
                tour_is_diesel[j] = False

        # Check the diesel assignments
        for j in range(n):
            if w[j, 'Diesel'].X > 0.5:
                tour_to_type[j] = 'Diesel'
                tour_is_diesel[j] = True

        # Colors for the electric truck types
        type_colors = {}
        color_palette = plt.cm.tab10(np.linspace(0, 1, len(ETRUCK_TYPES)))
        for i, et in enumerate(ETRUCK_TYPES):
            type_colors[et] = color_palette[i]

        # Collect the data
        tour_ids = [routes[j]['route_id'] for j in range(n)]
        tour_energies = []
        tour_colors = []
        diesel_annotations = []  # For the diesel notes

        for j in range(n):
            if j in tour_is_diesel and tour_is_diesel[j]:
                # Diesel tour: no bar, but a note
                tour_energies.append(0)
                tour_colors.append('white')
                # Compute the diesel consumption
                km = routes[j]['distance_total']
                diesel_per_100km = truck_data['Diesel']['avg_diesel_per_100km']
                diesel_liters = (km / 100) * diesel_per_100km
                diesel_annotations.append((j, diesel_liters, km))
            elif j in tour_to_type:
                assigned_type = tour_to_type[j]
                energy = energy_consumption[j][assigned_type]
                tour_energies.append(energy)
                tour_colors.append(type_colors.get(assigned_type, 'gray'))
                diesel_annotations.append(None)
            else:
                tour_energies.append(0)
                tour_colors.append('lightgray')
                diesel_annotations.append(None)

        # Draw the bars with a larger gap
        x_positions = np.arange(n) * 1.5  # Distance of 1.5 between the bars
        bar_width = 0.8
        bars = ax.bar(x_positions, tour_energies, width=bar_width, color=tour_colors, alpha=0.8, edgecolor='black')

        # Labels
        max_energy = max(tour_energies) if tour_energies else 100
        for j in range(n):
            x = x_positions[j]
            if diesel_annotations[j] is not None:
                # Diesel tour: show "----" and the diesel consumption as a note
                _, diesel_liters, km = diesel_annotations[j]
                ax.text(x, max_energy * 0.05, '----', ha='center', va='bottom',
                       fontsize=10, fontweight='bold', color='gray')
                ax.text(x, max_energy * 0.15, f'DIESEL\n{diesel_liters:.2f} L\n({km:.2f} km)',
                       ha='center', va='bottom', fontsize=7, color='gray', style='italic')
            elif tour_energies[j] > 0:
                # Electric truck tour: show the kWh value
                ax.text(x, tour_energies[j] + max_energy * 0.02,
                       f'{tour_energies[j]:.2f} kWh', ha='center', va='bottom',
                       fontsize=9, fontweight='bold')

        ax.set_xticks(x_positions)
        ax.set_xticklabels(tour_ids, rotation=45, ha='right')
        ax.set_xlabel('Tour')
        ax.set_ylabel('E-Truck electricity use (kWh)')
        ax.set_title('Dashboard 16: Energy consumption per tour (E-Truck) / diesel consumption (Diesel)')
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_ylim(0, max_energy * 1.3)

        # Legend
        from matplotlib.patches import Patch
        legend_elements = [Patch(facecolor=type_colors[et], edgecolor='black', label=f'E-Truck: {et}')
                         for et in ETRUCK_TYPES if et in tour_to_type.values()]
        # Diesel entry in the legend
        if any(tour_is_diesel.values()):
            legend_elements.append(Patch(facecolor='white', edgecolor='gray',
                                        hatch='///', label='Diesel (no electricity)'))
        if legend_elements:
            ax.legend(handles=legend_elements, loc='upper right', title='Truck type')

        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_16_tour_energy.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 16: Energy consumption per tour created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 16', str(e)))
        print(f"  Dashboard 16: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 17: Day/night analysis of the charging
    # Day = 06:00-18:00 (intervals 24-71), night = 18:00-06:00 (intervals 72-95 + 0-23)
    # -------------------------------------------------------------------------
    try:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))

        # Total charging profile
        total_power_profile = [sum(slot_data['power'][t] for slot_data in active_slots) for t in range(TIME_INTERVALS)]

        # Compute the energy (power * time = kWh)
        # Day: 06:00-18:00 (intervals 24-71)
        day_energy_kwh = sum(total_power_profile[t] * INTERVAL_HOURS for t in range(DAY_START, NIGHT_START))
        # Night: 18:00-24:00 (72-95) + 00:00-06:00 (0-23)
        night_energy_kwh = sum(total_power_profile[t] * INTERVAL_HOURS for t in range(NIGHT_START, TIME_INTERVALS))
        night_energy_kwh += sum(total_power_profile[t] * INTERVAL_HOURS for t in range(0, DAY_START))

        total_energy = day_energy_kwh + night_energy_kwh

        # LEFT CHART: bar chart (clearer than a pie chart)
        categories = ['Day\n(06:00-18:00)', 'Night\n(18:00-06:00)']
        energies = [day_energy_kwh, night_energy_kwh]
        colors = ['#FFD700', '#1E3A5F']  # Gold and dark blue

        bars = ax1.bar(categories, energies, color=colors, edgecolor='black', alpha=0.8)

        # Values and percentages on the bars
        for bar, energy in zip(bars, energies):
            pct = (energy / total_energy * 100) if total_energy > 0 else 0
            ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + total_energy * 0.02,
                    f'{energy:.2f} kWh\n({pct:.2f}%)', ha='center', va='bottom',
                    fontsize=11, fontweight='bold')

        ax1.set_ylabel('Energy charged (kWh/day)')
        ax1.set_title('Energy charged: day vs. night')
        ax1.grid(True, alpha=0.3, axis='y')
        # The y-axis starts exactly at 0 (no margin at the bottom)
        max_y = max(energies) * 1.25 if energies else 100
        ax1.set_ylim(0, max_y)
        ax1.spines['bottom'].set_position(('data', 0))  # X-axis exactly at y=0

        # RIGHT CHART: charging profile with a shaded background
        ax2.set_xlim(0, TIME_INTERVALS)

        # Background for day/night (vertical areas) with labels for the legend
        ax2.axvspan(0, DAY_START, alpha=0.2, color='#1E3A5F', label='Night (18:00-06:00)')  # Night 00:00-06:00
        ax2.axvspan(DAY_START, NIGHT_START, alpha=0.2, color='#FFD700', label='Day (06:00-18:00)')  # Day 06:00-18:00
        ax2.axvspan(NIGHT_START, TIME_INTERVALS, alpha=0.2, color='#1E3A5F', label='_nolegend_')  # Night 18:00-24:00

        # Charging profile as a continuous line
        ax2.fill_between(range(TIME_INTERVALS), total_power_profile, alpha=0.6, color='green', label='Charging power')
        ax2.plot(range(TIME_INTERVALS), total_power_profile, color='darkgreen', linewidth=2)

        # Vertical lines at the day/night boundaries
        ax2.axvline(x=DAY_START, color='black', linestyle='--', linewidth=1.5, label='06:00 (day starts)')
        ax2.axvline(x=NIGHT_START, color='black', linestyle='--', linewidth=1.5, label='18:00 (night starts)')

        ax2.set_xlabel('Time of day')
        ax2.set_ylabel('Charging power (kW)')
        ax2.set_title('Charging profile over the day')
        ax2.legend(loc='upper center', bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=9)
        ax2.grid(True, alpha=0.3)
        # The y-axis starts exactly at 0
        ax2.set_ylim(bottom=0)

        # X-axis with times of day
        set_time_axis(ax2)

        plt.suptitle('Dashboard 17: When do the trucks charge? Day vs. night', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.subplots_adjust(bottom=0.25)  # Space for the legend at the bottom
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_17_day_night.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 17: Day/night analysis created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 17', str(e)))
        print(f"  Dashboard 17: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 18: Charger utilization analysis (detailed, with an explanation)
    # -------------------------------------------------------------------------
    try:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))

        # Collect the data per charger position
        charger_positions = []  # List of {position, type, max_power, spots, active time, energy charged}

        for k in range(MAX_CHARGERS):
            # Check whether a charger is installed at this position
            charger_type_here = None
            for ct in CHARGER_TYPES:
                if charger_type_at_pos[k, ct].X > 0.5:
                    charger_type_here = ct
                    break

            if charger_type_here is None:
                continue

            max_power = charger_data[charger_type_here]['max_power']
            spot1 = k * 2
            spot2 = k * 2 + 1

            # Compute the usage time and the energy for this position
            active_time_intervals = 0  # Time intervals with charging
            energy_charged = 0
            power_per_interval = []

            for t in range(TIME_INTERVALS):
                # Add up the charging power at both spots of this position
                power_at_pos = 0
                for slot_data in active_slots:
                    i = slot_data['slot']
                    # Check whether this electric truck is at one of the two spots of this position
                    if at_spot[i, spot1, t].X > 0.5 or at_spot[i, spot2, t].X > 0.5:
                        power_at_pos += slot_data['power'][t]

                power_per_interval.append(power_at_pos)
                if power_at_pos > 0.1:  # Active if power > 0.1 kW
                    active_time_intervals += 1
                energy_charged += power_at_pos * INTERVAL_HOURS

            charger_positions.append({
                'position': k + 1,  # Numbered from 1
                'type': charger_type_here,
                'max_power': max_power,
                'spots': (spot1 + 1, spot2 + 1),  # Numbered from 1
                'active_time_h': active_time_intervals * INTERVAL_HOURS,
                'energy_charged': energy_charged,
                'power_profile': power_per_interval,
                'avg_power_when_active': np.mean([p for p in power_per_interval if p > 0.1]) if any(p > 0.1 for p in power_per_interval) else 0
            })

        if not charger_positions:
            ax1.text(0.5, 0.5, 'No chargers installed', ha='center', va='center', fontsize=14)
            ax2.text(0.5, 0.5, 'No data', ha='center', va='center', fontsize=14)
        else:
            # LEFT CHART: two metrics per charger
            num_chargers = len(charger_positions)
            x = np.arange(num_chargers)
            bar_width = 0.35

            # Time utilization: % of the 24 h with charging
            time_utilization = [(cp['active_time_h'] / 24) * 100 for cp in charger_positions]

            # Power utilization: average power when active / maximum power
            power_utilization = [(cp['avg_power_when_active'] / cp['max_power']) * 100
                                    if cp['max_power'] > 0 else 0 for cp in charger_positions]

            bars1 = ax1.bar(x - bar_width/2, time_utilization, bar_width,
                           label='Time utilization', color='#2196F3', alpha=0.8, edgecolor='black')
            bars2 = ax1.bar(x + bar_width/2, power_utilization, bar_width,
                           label='Power utilization', color='#FF9800', alpha=0.8, edgecolor='black')

            labels = [f'Position {cp["position"]}\n{cp["type"]}\n({cp["max_power"]} kW)' for cp in charger_positions]
            ax1.set_xticks(x)
            ax1.set_xticklabels(labels, fontsize=9)
            ax1.set_ylabel('Utilization (%)', fontsize=11)
            ax1.set_title('Utilization per charger position', fontsize=12, fontweight='bold')
            ax1.set_ylim(0, 125)  # Space for the labels and the legend
            ax1.set_yticks(range(0, 101, 20))
            ax1.grid(True, alpha=0.3, axis='y')
            ax1.legend(loc='upper right', fontsize=9)

            # Values on the bars
            for bar, val in zip(bars1, time_utilization):
                ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                        f'{val:.2f}%', ha='center', va='bottom', fontsize=8, color='#1565C0')
            for bar, val in zip(bars2, power_utilization):
                ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                        f'{val:.2f}%', ha='center', va='bottom', fontsize=8, color='#E65100')

            # RIGHT CHART: energy charged per charger
            energy_values = [cp['energy_charged'] for cp in charger_positions]
            colors = plt.cm.Greens(np.linspace(0.4, 0.8, num_chargers))

            bars3 = ax2.bar(x, energy_values, color=colors, alpha=0.8, edgecolor='black')
            ax2.set_xticks(x)
            ax2.set_xticklabels(labels, fontsize=9)
            ax2.set_ylabel('Energy charged (kWh/day)', fontsize=11)
            ax2.set_title('Energy charged per charger position', fontsize=12, fontweight='bold')
            ax2.grid(True, alpha=0.3, axis='y')

            for bar, val in zip(bars3, energy_values):
                ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(energy_values)*0.02,
                        f'{val:.1f}\nkWh', ha='center', va='bottom', fontsize=9)
            if max(energy_values) > 0:
                ax2.set_ylim(0, max(energy_values) * 1.12)  # Space for the labels

        # Explanation box
        explanation = """EXPLANATION OF THE UTILIZATION METRICS

TIME UTILIZATION (blue):
  = share of the time in which the charger is charging
  = (hours with charging > 0) / 24h x 100%
  -> shows how often the charger is used

POWER UTILIZATION (orange):
  = average power used when active
  = avg. charging power (if > 0) / max. power x 100%
  -> shows how well the max. power is used

EXAMPLE: 50% time + 80% power means:
  The charger is active for 12h per day and uses
  80% of its maximum power on average."""

        fig.text(0.5, -0.08, explanation, ha='center', va='top', multialignment='left', fontsize=8,
                family='monospace', bbox=dict(boxstyle='round', facecolor='#E8F5E9', alpha=0.9))

        plt.suptitle('Dashboard 18: Charger utilization analysis', fontsize=14, fontweight='bold', y=1.02)

        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_18_charger_utilization.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 18: Charger utilization created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 18', str(e)))
        print(f"  Dashboard 18: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 19: Used SOC range per electric truck (after normalization)
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(12, 6))
        soc_ranges = []  # Used range (= max after normalization)
        battery_caps = []
        truck_labels = []

        for idx, slot_data in enumerate(active_slots):
            soc_values = slot_data['soc']
            soc_ranges.append(max(soc_values))  # After normalization: range=max
            battery_caps.append(slot_data['cap'])
            truck_labels.append(f'E-Truck {idx+1} ({slot_data["type"]})')

        x_pos = np.arange(num_slots)
        width = 0.35

        ax.bar(x_pos - width/2, soc_ranges, width, label='Used range', color='green', alpha=0.7)
        ax.bar(x_pos + width/2, battery_caps, width, label='Battery capacity (100%)', color='blue', alpha=0.5)

        for i, (used, cap) in enumerate(zip(soc_ranges, battery_caps)):
            pct = used / cap * 100 if cap > 0 else 0
            # Green bar: percentage label on top
            ax.text(x_pos[i] - width/2, used + 5, f'{pct:.2f}%', ha='center', fontsize=9)
            # Blue bar: capacity as text on the bar, rotated by 90°
            ax.text(x_pos[i] + width/2, cap/2, f'{cap:.2f} kWh',
                   ha='center', va='center', fontsize=8, fontweight='bold',
                   rotation=90, color='white')

        ax.set_xticks(x_pos)
        ax.set_xticklabels(truck_labels, rotation=45, ha='right')
        ax.set_ylabel('SOC (kWh)')
        ax.set_title('Dashboard 19: Used SOC range vs. battery capacity')
        ax.grid(True, alpha=0.3, axis='y')
        plt.tight_layout()
        plt.subplots_adjust(bottom=0.30)  # More space for the x-axis labels and the legend
        # Legend far below the x-axis labels, drawn with fig.legend
        fig.legend(loc='upper center', bbox_to_anchor=(0.5, 0.05), ncol=2, fontsize=10, frameon=True)
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_19_soc_minmax.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 19: SOC range created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 19', str(e)))
        print(f"  Dashboard 19: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 20: SOC heatmap over all trucks and time
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(16, 8))
        soc_matrix = np.zeros((num_slots, TIME_INTERVALS))
        for idx, slot_data in enumerate(active_slots):
            for t in range(TIME_INTERVALS):
                soc_matrix[idx, t] = slot_data['soc'][t]

        im = ax.imshow(soc_matrix, aspect='auto', cmap='RdYlGn')
        ax.set_xlabel('Time (15-min intervals)')
        ax.set_ylabel('E-Truck')
        ax.set_yticks(range(num_slots))
        ax.set_yticklabels([f'E-Truck {i+1} ({s["type"]})' for i, s in enumerate(active_slots)])
        set_time_axis(ax)
        ax.set_title('Dashboard 20: SOC heatmap (all E-Trucks)')
        plt.colorbar(im, ax=ax, label='SOC (kWh)')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_20_soc_heatmap.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 20: SOC heatmap created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 20', str(e)))
        print(f"  Dashboard 20: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 21: Charging power heatmap over all trucks and time
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(16, 8))
        power_matrix = np.zeros((num_slots, TIME_INTERVALS))
        for idx, slot_data in enumerate(active_slots):
            for t in range(TIME_INTERVALS):
                power_matrix[idx, t] = slot_data['power'][t]

        im = ax.imshow(power_matrix, aspect='auto', cmap='Blues')
        ax.set_xlabel('Time (15-min intervals)')
        ax.set_ylabel('E-Truck')
        ax.set_yticks(range(num_slots))
        ax.set_yticklabels([f'E-Truck {i+1} ({s["type"]})' for i, s in enumerate(active_slots)])
        set_time_axis(ax)
        ax.set_title('Dashboard 21: Charging power heatmap (all E-Trucks)')
        plt.colorbar(im, ax=ax, label='Power (kW)')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_21_power_heatmap.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 21: Charging power heatmap created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 21', str(e)))
        print(f"  Dashboard 21: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 22: Charging and tour activity per electric truck
    # Distinguishes between tour departures and spot switches
    # -------------------------------------------------------------------------
    try:
        fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 7))

        # Collect the data
        etruck_labels = []
        tours_per_truck = []
        tour_departures = []     # Real tour departures (truck leaves the depot)
        tour_arrivals = []       # Real tour arrivals (truck comes back)
        spot_switch_count = []   # Spot switches (re-plugging at the depot)

        total_spots_val = total_spots_val

        for idx, slot_data in enumerate(active_slots):
            i = slot_data['slot']
            etruck_type_name = slot_data['type']
            etruck_labels.append(f'E-Truck {idx+1}\n({etruck_type_name})')

            # Number of tours of this electric truck
            num_tours = len(slot_data['tours'])
            tours_per_truck.append(num_tours)

            # A truck is on tour while one of its tours is active
            # (at_spot is not used here: a truck can be at the depot without being at a spot)
            on_tour_flags = []
            for t in range(TIME_INTERVALS):
                # Check whether any of the assigned tours is active at time t
                is_on_tour = any(tour_active[j][t] == 1 for j in slot_data['tours'])
                on_tour_flags.append(is_on_tour)

            # Tour departures: was at the depot (not on tour), is now on tour
            # Tour arrivals: was on tour, is now at the depot (not on tour)
            departures = 0
            arrivals = 0
            for t in range(TIME_INTERVALS - 1):
                if not on_tour_flags[t] and on_tour_flags[t+1]:  # Departure: depot -> tour
                    departures += 1
                if on_tour_flags[t] and not on_tour_flags[t+1]:  # Arrival: tour -> depot
                    arrivals += 1

            tour_departures.append(departures)
            tour_arrivals.append(arrivals)

            # Compute the time at the depot: a truck is at the depot when it is not on tour
            at_depot_list = [not on_tour_flags[t] for t in range(TIME_INTERVALS)]

            # SPOT SWITCH: was at spot A, is at spot B afterwards (at the depot both times)
            switches = 0
            for t in range(TIME_INTERVALS - 1):
                if at_depot_list[t] and at_depot_list[t+1]:
                    # Check whether the spot was switched
                    spot_before = None
                    spot_after = None
                    for s in range(total_spots_val):
                        if at_spot[i, s, t].X > 0.5:
                            spot_before = s
                        if at_spot[i, s, t+1].X > 0.5:
                            spot_after = s
                    if spot_before is not None and spot_after is not None and spot_before != spot_after:
                        switches += 1

            spot_switch_count.append(switches)

        etruck_count = len(active_slots)
        x = np.arange(etruck_count)
        bar_width = 0.35

        # LEFT CHART: tours per electric truck
        bars1 = ax1.bar(x, tours_per_truck, color='#2196F3', alpha=0.8, edgecolor='black')
        ax1.set_xticks(x)
        ax1.set_xticklabels(etruck_labels, rotation=45, ha='right', fontsize=9)
        ax1.set_ylabel('Number of tours', fontsize=11)
        ax1.set_title('Tours per E-Truck', fontsize=12, fontweight='bold', pad=20)
        ax1.grid(True, alpha=0.3, axis='y')
        # Raise the y-axis limit a little to leave space above the bars
        max_tours = max(tours_per_truck) if tours_per_truck else 1
        ax1.set_ylim(0, max_tours * 1.25)
        # Whole numbers on the y-axis (no half tours)
        ax1.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
        for bar, val in zip(bars1, tours_per_truck):
            ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max_tours * 0.03,
                    f'{val}', ha='center', va='bottom', fontsize=10, fontweight='bold')

        # MIDDLE CHART: tour departures and arrivals (real tours)
        bars2 = ax2.bar(x - bar_width/2, tour_departures, bar_width,
                        label='Tour departures', color='#F44336', alpha=0.8, edgecolor='black')
        bars3 = ax2.bar(x + bar_width/2, tour_arrivals, bar_width,
                        label='Tour arrivals', color='#4CAF50', alpha=0.8, edgecolor='black')
        ax2.set_xticks(x)
        ax2.set_xticklabels(etruck_labels, rotation=45, ha='right', fontsize=9)
        ax2.set_ylabel('Count', fontsize=11)
        ax2.set_title('Depot departures & arrivals\n(back-to-back tours = 1 departure)', fontsize=11, fontweight='bold', pad=15)
        ax2.grid(True, alpha=0.3, axis='y')
        # Raise the y-axis limit a little to leave space above the bars
        max_departures_arrivals = max(max(tour_departures) if tour_departures else 1, max(tour_arrivals) if tour_arrivals else 1)
        ax2.set_ylim(0, max_departures_arrivals * 1.25)
        # Whole numbers on the y-axis (no half departures or arrivals)
        ax2.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
        for bar, val in zip(bars2, tour_departures):
            if val > 0:
                ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max_departures_arrivals * 0.03,
                        f'{val}', ha='center', va='bottom', fontsize=9, color='#B71C1C')
        for bar, val in zip(bars3, tour_arrivals):
            if val > 0:
                ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max_departures_arrivals * 0.03,
                        f'{val}', ha='center', va='bottom', fontsize=9, color='#1B5E20')

        # RIGHT CHART: spot switches (re-plugging between charging spots)
        bars4 = ax3.bar(x, spot_switch_count, color='#FF9800', alpha=0.8, edgecolor='black')
        ax3.set_xticks(x)
        ax3.set_xticklabels(etruck_labels, rotation=45, ha='right', fontsize=9)
        ax3.set_ylabel('Number of switches', fontsize=11)
        ax3.set_title('Spot switches (re-plugging)', fontsize=12, fontweight='bold', pad=20)
        ax3.grid(True, alpha=0.3, axis='y')
        # Raise the y-axis limit a little to leave space above the bars
        max_switches = max(spot_switch_count) if spot_switch_count and max(spot_switch_count) > 0 else 1
        ax3.set_ylim(0, max_switches * 1.25)
        # Whole numbers on the y-axis (no half spot switches)
        ax3.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
        for bar, val in zip(bars4, spot_switch_count):
            ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max_switches * 0.03,
                    f'{val}', ha='center', va='bottom', fontsize=10, fontweight='bold')

        # Legend of the middle chart below all charts (centered)
        handles, labels = ax2.get_legend_handles_labels()
        fig.legend(handles, labels, loc='upper center', bbox_to_anchor=(0.5, 0.22), ncol=2, fontsize=10)

        # Overall statistics as an info box
        total_tour_count = sum(tours_per_truck)
        total_departures = sum(tour_departures)
        total_arrivals = sum(tour_arrivals)
        total_switches = sum(spot_switch_count)

        info_text = f"""SUMMARY
{'─'*50}
Total tours:              {total_tour_count:>5}
Tour departures:          {total_departures:>5}  (≤ tours)
Tour arrivals:            {total_arrivals:>5}  (≤ tours)
Spot switches:            {total_switches:>5}
{'─'*50}
NOTE ON THE COUNTING:
• Tour departure = truck leaves the depot for a tour or chain
• Tour arrival = truck returns to the depot
• IMPORTANT: If an E-Truck drives several tours
  back to back (without charging at the depot),
  this counts as ONE departure and ONE arrival.
  → So there can be fewer departures than tours.
• Spot switch = re-plugging between charging spots"""

        # Info box below the legend (far down)
        fig.text(0.5, -0.15, info_text, ha='center', va='top', multialignment='left', fontsize=9,
                family='monospace', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.9))

        plt.suptitle('Dashboard 22: Tour and charging activity per E-Truck', fontsize=14, fontweight='bold', y=1.02)

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.35)  # More space for the legend and the info box
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_22_spot_departures.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print(f"  Dashboard 22: Tour and charging activity created (tours: {total_tour_count}, spot switches: {total_switches})")
    except Exception as e:
        dashboard_errors.append(('Dashboard 22', str(e)))
        print(f"  Dashboard 22: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 23: Charging time per electric truck (with clear definitions)
    # Distinguishes between time at the depot, active charging time and time on tour
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(14, 8))

        depot_times = []      # Time at the depot (not on tour)
        charging_times = []   # Active charging time (power > 0 kW)
        tour_times = []       # Time on tour

        for slot_data in active_slots:
            i = slot_data['slot']
            # Time on tour
            tour_intervals = sum(1 for t in range(TIME_INTERVALS)
                                if (i, t) in on_any_tour and on_any_tour[i, t].X > 0.5)
            # Time at the depot = total time - time on tour
            depot_intervals = TIME_INTERVALS - tour_intervals
            # Active charging time (actually charging, power > 0)
            charging_intervals = sum(1 for t in range(TIME_INTERVALS) if slot_data['power'][t] > 0)

            depot_times.append(depot_intervals * INTERVAL_HOURS)
            charging_times.append(charging_intervals * INTERVAL_HOURS)
            tour_times.append(tour_intervals * INTERVAL_HOURS)

        x_pos = np.arange(num_slots)
        width = 0.35

        # Stacked bars: time at the depot split into "actively charging" and "at the depot, not charging"
        idle_times = [d - c for d, c in zip(depot_times, charging_times)]  # At the depot but not charging

        bars1 = ax.bar(x_pos - width/2, charging_times, width, label='Actively charging', color='#4CAF50', alpha=0.8)
        bars2 = ax.bar(x_pos - width/2, idle_times, width, bottom=charging_times,
                      label='At the depot (not charging)', color='#FFC107', alpha=0.7)
        bars3 = ax.bar(x_pos + width/2, tour_times, width, label='On tour', color='#FF5722', alpha=0.8)

        # Labels on the bars
        for i, (ct, dt, tt) in enumerate(zip(charging_times, depot_times, tour_times)):
            # Charging utilization (% of the time at the depot)
            utilization = (ct / dt * 100) if dt > 0 else 0
            ax.text(x_pos[i] - width/2, dt + 0.3, f'{ct:.1f}h\n({utilization:.1f}%)',
                   ha='center', va='bottom', fontsize=9, fontweight='bold')
            ax.text(x_pos[i] + width/2, tt + 0.3, f'{tt:.1f}h',
                   ha='center', va='bottom', fontsize=9, fontweight='bold')

        ax.set_xticks(x_pos)
        ax.set_xticklabels([f'E-Truck {i+1}\n({s["type"]})' for i, s in enumerate(active_slots)],
                         rotation=0, ha='center', fontsize=9)
        ax.set_ylabel('Time (hours per day)', fontsize=11)
        ax.set_title('Dashboard 23: Time breakdown per E-Truck', fontsize=13, fontweight='bold')
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_ylim(bottom=0)

        # Legend below the chart
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.10), ncol=3, fontsize=10, frameon=True)

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.28)

        # Info box with definitions below the legend (with a large gap)
        info_text = """DEFINITIONS:  Actively charging = charging power > 0 kW  |  At the depot (not charging) = parked without charging  |  On tour = truck on the road  |  Percent = share of depot time with charging"""

        fig.text(0.5, 0.02, info_text, ha='center', va='bottom', fontsize=8,
                fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.9))

        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_23_charging_time.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 23: Charging times created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 23', str(e)))
        print(f"  Dashboard 23: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 24: Energy charged per electric truck
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(12, 6))
        charged_energy = []
        for slot_data in active_slots:
            energy = sum(slot_data['power'][t] * INTERVAL_HOURS for t in range(TIME_INTERVALS))
            charged_energy.append(energy)

        bars = ax.bar(range(num_slots), charged_energy, color='green', alpha=0.7, edgecolor='black')

        # Text inside the bars (rotated by 90°, from bottom to top)
        for i, (bar, energy) in enumerate(zip(bars, charged_energy)):
            if energy > 0:
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height()/2,
                       f'{energy:.1f} kWh', ha='center', va='center',
                       fontsize=10, fontweight='bold', color='white',
                       rotation=90)

        ax.set_xticks(range(num_slots))
        ax.set_xticklabels([f'E-Truck {i+1} ({s["type"]})' for i, s in enumerate(active_slots)], rotation=45, ha='right')
        ax.set_ylabel('Energy charged (kWh)')
        ax.set_title('Dashboard 24: Energy charged per E-Truck')
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_ylim(bottom=0)
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_24_charged_energy.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 24: Energy charged per electric truck created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 24', str(e)))
        print(f"  Dashboard 24: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 25: Average charging power per electric truck
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(12, 6))
        avg_power_db26 = []
        for slot_data in active_slots:
            # Count only the intervals with actual charging (power > 0)
            charging_intervals = [slot_data['power'][t] for t in range(TIME_INTERVALS) if slot_data['power'][t] > 0]
            avg_p = np.mean(charging_intervals) if charging_intervals else 0
            avg_power_db26.append(avg_p)

        ax.bar(range(num_slots), avg_power_db26, color='orange', alpha=0.7, edgecolor='black')
        ax.set_xticks(range(num_slots))
        ax.set_xticklabels([f'E-Truck {i+1} ({s["type"]})' for i, s in enumerate(active_slots)], rotation=45, ha='right')
        ax.set_ylabel('Avg. charging power (kW)')
        ax.set_title('Dashboard 25: Average charging power per E-Truck')
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_ylim(bottom=0)

        # Info box with an explanation below the chart
        explanation_text = """EXPLANATION: Average charging power (only during active charging intervals)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Calculation:  Average power = sum of the charging power values (if > 0 kW) / number of active charging intervals

INTERPRETATION:
  • Higher bar = truck charged at a higher average power (faster charging)
  • Lower bar = truck charged at a lower average power (slower charging)

EXAMPLE: 2 trucks charge 200 kWh each:
  • Truck A charges for 2 hours at 100 kW → average 100 kW (higher bar)
  • Truck B charges for 4 hours at 50 kW → average 50 kW (lower bar)
"""
        fig.text(0.5, -0.02, explanation_text, ha='center', va='top', multialignment='left', fontsize=9,
                family='monospace', bbox=dict(boxstyle='round', facecolor='#FFF3E0', edgecolor='orange', alpha=0.95))

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.35)
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_25_avg_power.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 25: Average charging power created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 25', str(e)))
        print(f"  Dashboard 25: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 26: Cost per electric truck (detailed breakdown)
    # -------------------------------------------------------------------------
    try:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))

        # Collect the data
        capex_list = []
        opex_list = []
        energy_list = []
        ghg_credit_list = []
        labels = []

        for idx, slot_data in enumerate(active_slots):
            et = slot_data['type']
            capex = truck_data[et]["capex_yearly"]
            opex = truck_data[et]["opex_yearly"]
            ghg_credit = truck_data[et].get("ghg_credit_yearly", 0)  # GHG quota credit (revenue, negative)
            # Electricity cost consistent with the objective function (var_costs instead of the energy charged)
            energy_cost = sum(var_costs[t][et] for t in slot_data['tours'])

            capex_list.append(capex)
            opex_list.append(opex)
            energy_list.append(energy_cost)
            ghg_credit_list.append(ghg_credit)
            labels.append(f'E-Truck {idx+1}\n({et})')

        x = np.arange(num_slots)
        bar_width = 0.6

        # LEFT CHART: stacked cost breakdown
        bars1 = ax1.bar(x, capex_list, bar_width, label='CAPEX (purchase/year)', color='#1976D2', alpha=0.85)
        bars2 = ax1.bar(x, opex_list, bar_width, bottom=capex_list, label='OPEX (maintenance/insurance)', color='#388E3C', alpha=0.85)
        bottom2 = [c + o for c, o in zip(capex_list, opex_list)]
        bars3 = ax1.bar(x, energy_list, bar_width, bottom=bottom2, label='Electricity cost (charging)', color='#FFA000', alpha=0.85)

        ax1.set_xticks(x)
        # Rotate the labels if there are many electric trucks, so that they do not overlap
        if num_slots > 4:
            ax1.set_xticklabels(labels, fontsize=8, rotation=45, ha='right')
        else:
            ax1.set_xticklabels(labels, fontsize=9)
        ax1.set_ylabel('Cost (EUR/year)', fontsize=11)
        ax1.set_title('Cost breakdown per E-Truck', fontsize=12, fontweight='bold')
        ax1.grid(True, alpha=0.3, axis='y')

        # Totals on the bars (total cost = CAPEX + OPEX + electricity - GHG quota credit)
        max_total = 0
        for i in range(num_slots):
            total = capex_list[i] + opex_list[i] + energy_list[i]
            total_after_credit = total - ghg_credit_list[i]  # Subtract the GHG quota credit as revenue
            max_total = max(max_total, total)
            ax1.text(i, total + max_total * 0.02, f'{total_after_credit:,.0f} EUR',
                    ha='center', va='bottom', fontsize=8, fontweight='bold', color='#1565C0')
        ax1.set_ylim(0, max_total * 1.15)

        # RIGHT CHART: average values (no distinction between gross and net)
        avg_capex = np.mean(capex_list)
        avg_opex = np.mean(opex_list)
        avg_energy = np.mean(energy_list)
        avg_ghg_credit = np.mean(ghg_credit_list)
        avg_total = avg_capex + avg_opex + avg_energy - avg_ghg_credit  # Total cost after the GHG quota credit

        categories = ['CAPEX\n(purchase)', 'OPEX\n(maintenance etc.)', 'Electricity\n(charging)', 'GHG quota credit\n(revenue)', 'TOTAL']
        values = [avg_capex, avg_opex, avg_energy, -avg_ghg_credit, avg_total]
        colors = ['#1976D2', '#388E3C', '#FFA000', '#4CAF50', '#7B1FA2']

        bars = ax2.bar(categories, values, color=colors, alpha=0.85, edgecolor='black')
        ax2.set_ylabel('Average (EUR/year)', fontsize=11)
        ax2.set_title(f'Average cost per E-Truck (n={num_slots})', fontsize=12, fontweight='bold')
        ax2.grid(True, alpha=0.3, axis='y')
        ax2.axhline(y=0, color='black', linewidth=0.5)
        ax2.set_ylim(top=max(values) * 1.12)  # Space for the labels

        # Values on the bars
        for bar, val in zip(bars, values):
            if val >= 0:
                # Positive values: label above the bar
                y_pos = bar.get_height() + max(values) * 0.02
                va = 'bottom'
            else:
                # Negative values: label slightly above the start of the bar (at y=0)
                y_pos = max(values) * 0.03
                va = 'bottom'
            ax2.text(bar.get_x() + bar.get_width()/2, y_pos,
                    f'{val:,.0f} EUR', ha='center', va=va,
                    fontsize=9, fontweight='bold')

        # Legend below the charts (centered, for the left chart)
        handles, labels_leg = ax1.get_legend_handles_labels()
        fig.legend(handles, labels_leg, loc='upper center', bbox_to_anchor=(0.5, 0.02), ncol=3, fontsize=9)

        # Info box with short explanations
        info_text = f"""COST COMPONENTS: CAPEX = purchase/year | OPEX = maintenance etc. | Electricity = {ELECTRICITY_ENERGY_PRICE:.2f} EUR/kWh | GHG quota credit = revenue (subtracted)
NOTE: Chargers, grid connection and demand charge are NOT included (they are allocated to the whole fleet)"""

        fig.text(0.5, -0.08, info_text, ha='center', va='top', fontsize=9,
                family='monospace', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.95))

        plt.suptitle('Dashboard 26: Detailed cost analysis per E-Truck', fontsize=14, fontweight='bold', y=1.02)
        plt.tight_layout()
        plt.subplots_adjust(bottom=0.12)
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_26_cost_per_truck.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 26: Cost per truck created (with breakdown)")
    except Exception as e:
        dashboard_errors.append(('Dashboard 26', str(e)))
        print(f"  Dashboard 26: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 27: Charging power per hour (aggregated hourly from the 15-min values)
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(14, 7))

        # Hourly aggregation: average of the 4 x 15-min intervals per hour
        hourly_charging_load = []  # Charging power of the electric trucks (what the trucks need)
        hourly_grid_import = []  # Actual grid import (after storage)
        for h in range(24):
            start_t = h * 4
            end_t = start_t + 4
            hourly_charging_load.append(np.mean([grid_profile[t] for t in range(start_t, end_t)]))
            hourly_grid_import.append(np.mean([grid_import_profile[t] for t in range(start_t, end_t)]))

        x = np.arange(24)
        width = 0.35

        # Bars: charging load (what the electric trucks need)
        bars1 = ax.bar(x - width/2, hourly_charging_load, width, color='#2196F3', alpha=0.8,
                       edgecolor='black', label='E-Truck charging power (demand)')

        # If the storage is active: show the grid import as well
        if storage_active:
            bars2 = ax.bar(x + width/2, hourly_grid_import, width, color='#4CAF50', alpha=0.8,
                           edgecolor='black', label='Grid import (after storage)')

        ax.set_xticks(x)
        ax.set_xticklabels([f'{h:02d}:00' for h in range(24)], rotation=45, ha='right')
        ax.set_xlabel('Time of day (hourly average)', fontsize=11)
        ax.set_ylabel('Average power (kW)', fontsize=11)
        ax.set_title('Dashboard 27: Charging power of the E-Truck fleet per hour', fontsize=13, fontweight='bold')
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_ylim(bottom=0)

        # Compute the peak
        peak_hour = np.argmax(hourly_charging_load)
        peak_load = max(hourly_charging_load)
        avg_load = np.mean([l for l in hourly_charging_load if l > 0]) if any(l > 0 for l in hourly_charging_load) else 0

        # Legend below the chart
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.18), ncol=2, fontsize=10, frameon=True)

        # Info box with an explanation
        if storage_active:
            info_text = f"""WHAT DOES THIS CHART SHOW?

Blue bars = charging power of the E-Trucks
  → electricity the E-Trucks need for charging
  → average per hour (from 4 × 15-min values)

Green bars = actual grid import
  → what is really drawn from the grid
  → after subtracting the storage discharge

Peak hour: {peak_hour:02d}:00 ({peak_load:.1f} kW)
Avg. while charging: {avg_load:.1f} kW"""
        else:
            info_text = f"""WHAT DOES THIS CHART SHOW?

Blue bars = charging power of the E-Trucks
  → electricity the E-Trucks need for charging
  → average per hour (from 4 × 15-min values)
  → without storage: charging power = grid import

Peak hour: {peak_hour:02d}:00 ({peak_load:.1f} kW)
Avg. while charging: {avg_load:.1f} kW

Gaps = trucks are on tour (no charging)"""

        fig.text(0.5, -0.42, info_text, ha='center', va='top', multialignment='left', fontsize=9,
                family='monospace', transform=ax.transAxes,
                bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.95))

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.45)  # Space for the legend and the info box at the bottom
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_27_hourly_load.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 27: Hourly charging power created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 27', str(e)))
        print(f"  Dashboard 27: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 28: Charger configuration
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(10, 8))
        ax.axis('off')

        config_text = "CHARGER CONFIGURATION\n" + "="*40 + "\n\n"
        total_capex = 0
        total_opex = 0
        total_power_inst = 0

        for ct in CHARGER_TYPES:
            ct_count = int(z[ct].X)
            if ct_count > 0:
                capex = ct_count * charger_data[ct]["capex_yearly"]
                opex = ct_count * charger_data[ct]["opex_yearly"]
                power_ct = ct_count * charger_data[ct]["max_power"]
                spots = ct_count * charger_data[ct]["charging_spots"]

                total_capex += capex
                total_opex += opex
                total_power_inst += power_ct

                config_text += f"{ct}:\n"
                config_text += f"  Count: {ct_count}\n"
                config_text += f"  Maximum power: {charger_data[ct]['max_power']} kW\n"
                config_text += f"  Charging spots: {spots}\n"
                config_text += f"  CAPEX: {capex:,.2f} EUR/year\n"
                config_text += f"  OPEX: {opex:,.2f} EUR/year\n\n"

        config_text += "="*40 + "\n"
        config_text += f"TOTAL:\n"
        config_text += f"  Installed power: {total_power_inst} kW\n"
        config_text += f"  Total charging spots: {total_spots_val}\n"
        config_text += f"  Total CAPEX: {total_capex:,.2f} EUR/year\n"
        config_text += f"  Total OPEX: {total_opex:,.2f} EUR/year\n"

        ax.text(0.5, 0.5, config_text, transform=ax.transAxes, multialignment='left', fontsize=12,
                verticalalignment='center', horizontalalignment='center',
                fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.8))
        ax.set_title('Dashboard 28: Charger configuration', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_28_charger_config.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 28: Charger configuration created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 28', str(e)))
        print(f"  Dashboard 28: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 29: Fleet overview (with details on electric trucks and chargers)
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(14, 14))
        ax.axis('off')

        fleet_text = "="*60 + "\n"
        fleet_text += "              FLEET AND INFRASTRUCTURE OVERVIEW\n"
        fleet_text += "="*60 + "\n\n"

        # ELECTRIC TRUCK FLEET
        fleet_text += "ELECTRIC TRUCK FLEET\n"
        fleet_text += "-"*60 + "\n"

        for idx, slot_data in enumerate(active_slots):
            et = slot_data['type']
            soc_values = slot_data['soc']
            charged = sum(slot_data['power'][t] * INTERVAL_HOURS for t in range(TIME_INTERVALS))
            slot_tours = [routes[j]['route_id'] for j in slot_data['tours']]

            fleet_text += f"\nE-Truck {idx+1}: {et}\n"
            fleet_text += f"  Battery:       {slot_data['cap']:.2f} kWh\n"
            fleet_text += f"  SOC range:     {min(soc_values):.2f} - {max(soc_values):.2f} kWh\n"
            fleet_text += f"  Charged:       {charged:.1f} kWh/day\n"
            fleet_text += f"  Tours:         {', '.join(slot_tours)}\n"

        # CHARGERS
        fleet_text += "\n\n" + "CHARGING INFRASTRUCTURE\n"
        fleet_text += "-"*60 + "\n"

        total_charger_power = 0
        charger_idx = 1
        for ct in CHARGER_TYPES:
            cnt = int(z[ct].X)
            if cnt > 0:
                power = charger_data[ct]['max_power']
                spots_per = charger_data[ct]['charging_spots']
                total_charger_power += cnt * power
                for _ in range(cnt):
                    fleet_text += f"\nCharger {charger_idx}: {ct}\n"
                    fleet_text += f"  Maximum power: {power} kW\n"
                    fleet_text += f"  Spots:         {spots_per}\n"
                    charger_idx += 1

        # SUMMARY
        fleet_text += "\n\n" + "SUMMARY\n"
        fleet_text += "-"*60 + "\n"
        fleet_text += f"Number of E-Trucks:   {len(active_slots)}\n"
        fleet_text += f"Number of chargers:   {num_chargers_purchased}\n"
        fleet_text += f"Number of spots:      {total_spots_val}\n"
        fleet_text += f"Installed power:      {total_charger_power} kW\n"

        ax.text(0.5, 0.5, fleet_text, transform=ax.transAxes, multialignment='left', fontsize=10,
                verticalalignment='center', horizontalalignment='center',
                fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
        ax.set_title('Dashboard 29: Fleet overview', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_29_fleet_overview.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 29: Fleet overview created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 29', str(e)))
        print(f"  Dashboard 29: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 30: Comparison of the optimized fleet with a diesel-only fleet
    # -------------------------------------------------------------------------
    # COMPARISON:
    #   1. OPTIMIZED FLEET = result of the Gurobi optimization (model.objVal)
    #      - Can be a mix of electric and diesel trucks
    #      - Includes all cost (vehicles, infrastructure, electricity, etc.)
    #
    #   2. DIESEL-ONLY FLEET = all tours are driven by diesel trucks
    #      - Same number of trucks as the optimized fleet (tours are chained here too)
    #      - Diesel cost only: CAPEX, OPEX, vehicle tax, fuel, toll
    #      - No cost for electricity, chargers, storage or grid
    # -------------------------------------------------------------------------
    try:
        fig = plt.figure(figsize=(20, 12))
        # Layout: upper row for the charts, lower row for the info boxes
        gs = fig.add_gridspec(2, 2, height_ratios=[3, 1], hspace=0.25, wspace=0.35)
        ax1 = fig.add_subplot(gs[0, 0])
        ax2 = fig.add_subplot(gs[0, 1])

        # ================================================================
        # OPTIMIZED FLEET (result of the optimization)
        # ================================================================
        optimized_total_cost = model.objVal

        # Breakdown of the optimized fleet, consistent with the objective function
        # Use truck_counts (from num_trucks_type) for all calculations
        num_etrucks_opt = sum(truck_counts.get(et, 0) for et in ETRUCK_TYPES)
        num_diesel_opt = truck_counts.get('Diesel', 0)
        num_trucks_opt = num_etrucks_opt + num_diesel_opt

        # Electric truck cost in the optimized fleet, consistent with the objective function
        opt_etruck_capex = sum(truck_counts.get(et, 0) * truck_data[et]['capex_yearly'] for et in ETRUCK_TYPES)
        opt_etruck_opex = sum(truck_counts.get(et, 0) * truck_data[et]['opex_yearly'] for et in ETRUCK_TYPES)
        opt_etruck_ghg_credit = sum(truck_counts.get(et, 0) * truck_data[et].get('ghg_credit_yearly', 0) for et in ETRUCK_TYPES)

        # Diesel truck cost in the optimized fleet
        opt_diesel_capex = num_diesel_opt * truck_data['Diesel']['capex_yearly']
        opt_diesel_opex = num_diesel_opt * truck_data['Diesel']['opex_yearly']
        opt_diesel_vehicle_tax = num_diesel_opt * truck_data['Diesel']['vehicle_tax_yearly']
        opt_diesel_var = DIESEL_VAR_OPTIMIZED
        opt_diesel_fuel = DIESEL_FUEL_OPTIMIZED
        opt_diesel_toll = DIESEL_TOLL_OPTIMIZED

        # Electricity cost (electric trucks)
        opt_electricity_energy = energy_cost_etruck
        opt_electricity_demand_charge = electricity_demand_charge
        opt_electricity_base_fee = electricity_base_fee

        # Infrastructure
        opt_charger = charger_capex + charger_opex
        opt_storage = storage_total
        opt_grid = grid_upgrade_cost

        # ================================================================
        # DIESEL-ONLY FLEET (alternative scenario)
        # ================================================================
        # Fair assumption: tour chaining makes the same number of trucks possible
        num_diesel_alt = num_trucks_opt  # Same number as in the optimized fleet

        # Fixed cost of the diesel trucks
        diesel_alt_capex = num_diesel_alt * truck_data['Diesel']['capex_yearly']
        diesel_alt_opex = num_diesel_alt * truck_data['Diesel']['opex_yearly']
        diesel_alt_vehicle_tax = num_diesel_alt * truck_data['Diesel']['vehicle_tax_yearly']

        # Variable cost: all tours with diesel trucks, split into fuel and toll
        diesel_alt_var = DIESEL_VAR_ALL
        diesel_alt_fuel = DIESEL_FUEL_ALL
        diesel_alt_toll = DIESEL_TOLL_ALL

        # No cost for electricity, chargers, storage or grid
        diesel_alt_electricity = 0
        diesel_alt_charger = 0
        diesel_alt_storage = 0
        diesel_alt_grid = 0

        # Total cost of the diesel alternative
        diesel_alt_total = (diesel_alt_capex + diesel_alt_opex + diesel_alt_vehicle_tax + diesel_alt_var)

        # ================================================================
        # LEFT CHART: main comparison
        # ================================================================
        # Label based on the fleet composition
        if num_diesel_opt == 0:
            opt_label = f'Optimized fleet\n(100% E-Truck)\n{num_etrucks_opt} vehicles'
        elif num_etrucks_opt == 0:
            opt_label = f'Optimized fleet\n(100% Diesel)\n{num_diesel_opt} vehicles'
        else:
            opt_label = f'Optimized fleet\n(Mix: {num_etrucks_opt} E-Trucks + {num_diesel_opt} Diesel)\n{num_trucks_opt} vehicles'

        diesel_label = f'Diesel-only fleet\n(100% Diesel)\n{num_diesel_alt} vehicles'

        labels = [opt_label, diesel_label]
        values = [optimized_total_cost, diesel_alt_total]
        # Convert to thousands for the y-axis (more precise than millions)
        values_k = [v / 1_000 for v in values]
        colors = ['#2196F3', '#795548']

        bars = ax1.bar(labels, values_k, color=colors, alpha=0.85, edgecolor='black', linewidth=2)
        ax1.set_ylabel('Total cost (thousand EUR/year)', fontsize=12, fontweight='bold')
        ax1.set_title('Total cost comparison', fontsize=13, fontweight='bold')
        ax1.set_ylim(0, max(values_k) * 1.1)  # Space for the labels
        ax1.grid(True, alpha=0.3, axis='y')

        # Values on the bars (exact EUR values)
        for bar, val, val_k in zip(bars, values, values_k):
            ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(values_k)*0.02,
                    f'{val:,.0f} EUR', ha='center', va='bottom', fontsize=11, fontweight='bold')

        # Show the difference above the chart
        difference = diesel_alt_total - optimized_total_cost
        if diesel_alt_total > 0:
            difference_pct = difference / diesel_alt_total * 100
            if difference > 0:
                diff_text = f'Savings through optimization: {difference:,.0f} EUR/year ({difference_pct:.2f}%)'
                diff_color = 'green'
            else:
                diff_text = f'Extra cost through optimization: {-difference:,.0f} EUR/year ({-difference_pct:.2f}%)'
                diff_color = 'red'
            # Place the text above the chart
            ax1.text(0.5, 1.08, diff_text, transform=ax1.transAxes,
                    fontsize=12, ha='center', color=diff_color, fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.5', facecolor='white', edgecolor=diff_color, alpha=0.95))

        # ================================================================
        # RIGHT CHART: detailed cost breakdown
        # ================================================================
        # Cost components for the stacked bars
        components = [
            ('Vehicle CAPEX', opt_etruck_capex + opt_diesel_capex, diesel_alt_capex, '#1976D2'),
            ('Vehicle OPEX', opt_etruck_opex + opt_diesel_opex, diesel_alt_opex, '#42A5F5'),
            ('Vehicle tax (Diesel)', opt_diesel_vehicle_tax, diesel_alt_vehicle_tax, '#8D6E63'),
            ('GHG quota credit', -opt_etruck_ghg_credit, 0, '#4CAF50'),
            ('Fuel', opt_diesel_fuel, diesel_alt_fuel, '#607D8B'),
            ('Toll', opt_diesel_toll, diesel_alt_toll, '#455A64'),
            ('Electricity (energy)', opt_electricity_energy, 0, '#FFEB3B'),
            ('Electricity (demand)', opt_electricity_demand_charge, 0, '#FFC107'),
            ('Electricity (base fee)', opt_electricity_base_fee, 0, '#FF9800'),
            ('Chargers', opt_charger, 0, '#9C27B0'),
            ('Storage', opt_storage, 0, '#00BCD4'),
            ('Grid upgrade', opt_grid, 0, '#E91E63'),
        ]

        # Only relevant components (not zero), values converted to thousands
        relevant = [(name, opt/1_000, diesel/1_000, color) for name, opt, diesel, color in components
                     if abs(opt) > 10 or abs(diesel) > 10]

        x_pos = np.arange(2)
        width = 0.6

        bottom_opt = 0
        bottom_diesel = 0

        for i, (name, opt_val_k, diesel_val_k, color) in enumerate(relevant):
            if opt_val_k < 0:  # Show a credit (negative value) differently
                ax2.bar(x_pos[0], opt_val_k, width, bottom=bottom_opt, color=color, alpha=0.85,
                       edgecolor='black', label=name, hatch='///')
            else:
                ax2.bar(x_pos[0], opt_val_k, width, bottom=bottom_opt, color=color, alpha=0.85,
                       edgecolor='black', label=name)
            ax2.bar(x_pos[1], diesel_val_k, width, bottom=bottom_diesel, color=color, alpha=0.85,
                   edgecolor='black')

            bottom_opt += opt_val_k
            bottom_diesel += diesel_val_k

        ax2.set_xticks(x_pos)
        ax2.set_xticklabels(['Optimized', 'Diesel only'], fontsize=11)
        ax2.set_ylabel('Cost (thousand EUR/year)', fontsize=12, fontweight='bold')
        ax2.set_title('Cost breakdown', fontsize=13, fontweight='bold')
        ax2.legend(loc='upper left', fontsize=9, bbox_to_anchor=(1.02, 1))
        ax2.set_ylim(0, max(values_k) * 1.1)  # Same scale as the left chart
        ax2.grid(True, alpha=0.3, axis='y')
        ax2.axhline(y=0, color='black', linewidth=0.8)

        # ================================================================
        # Info boxes as tables below the charts
        # ================================================================
        # Left info box: optimized fleet
        ax_info1 = fig.add_subplot(gs[1, 0])
        ax_info1.axis('off')

        opt_info = f"""OPTIMIZED FLEET ({num_trucks_opt} vehicles)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
E-Truck CAPEX:      {opt_etruck_capex:>12,.0f} EUR
E-Truck OPEX:       {opt_etruck_opex:>12,.0f} EUR
GHG quota credit:   {-opt_etruck_ghg_credit:>12,.0f} EUR
Diesel CAPEX:       {opt_diesel_capex:>12,.0f} EUR
Diesel OPEX:        {opt_diesel_opex:>12,.0f} EUR
Diesel vehicle tax: {opt_diesel_vehicle_tax:>12,.0f} EUR
Diesel fuel:        {opt_diesel_fuel:>12,.0f} EUR
Diesel toll:        {opt_diesel_toll:>12,.0f} EUR
Elec. (energy):     {opt_electricity_energy:>12,.0f} EUR
Elec. (demand):     {opt_electricity_demand_charge:>12,.0f} EUR
Elec. (base fee):   {opt_electricity_base_fee:>12,.0f} EUR
Chargers:           {opt_charger:>12,.0f} EUR
Storage:            {opt_storage:>12,.0f} EUR
Grid upgrade:       {opt_grid:>12,.0f} EUR
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TOTAL:              {optimized_total_cost:>12,.0f} EUR"""

        ax_info1.text(0.5, 0.95, opt_info, transform=ax_info1.transAxes,
                     fontsize=9, verticalalignment='top', ha='center',
                     fontfamily='monospace', bbox=dict(boxstyle='round,pad=0.5',
                     facecolor='#E3F2FD', edgecolor='#2196F3', alpha=0.95, linewidth=2))

        # Right info box: diesel-only fleet
        ax_info2 = fig.add_subplot(gs[1, 1])
        ax_info2.axis('off')

        diesel_info = f"""DIESEL-ONLY FLEET ({num_diesel_alt} vehicles)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Diesel CAPEX:       {diesel_alt_capex:>12,.0f} EUR
Diesel OPEX:        {diesel_alt_opex:>12,.0f} EUR
Diesel vehicle tax: {diesel_alt_vehicle_tax:>12,.0f} EUR
Diesel fuel:        {diesel_alt_fuel:>12,.0f} EUR
Diesel toll:        {diesel_alt_toll:>12,.0f} EUR
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TOTAL:              {diesel_alt_total:>12,.0f} EUR"""

        ax_info2.text(0.5, 0.95, diesel_info, transform=ax_info2.transAxes,
                     fontsize=9, verticalalignment='top', ha='center',
                     fontfamily='monospace', bbox=dict(boxstyle='round,pad=0.5',
                     facecolor='#EFEBE9', edgecolor='#795548', alpha=0.95, linewidth=2))

        plt.suptitle('Dashboard 30: Optimized fleet vs. diesel-only fleet', fontsize=14, fontweight='bold', y=0.98)
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_30_diesel_vs_electric.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 30: Comparison of optimized and diesel-only fleet created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 30', str(e)))
        print(f"  Dashboard 30: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 31: CO2 emissions - optimized fleet vs. diesel-only fleet
    # -------------------------------------------------------------------------
    # COMPARISON:
    #   1. OPTIMIZED FLEET = actual CO2 from the optimization result
    #      - CO2 from electric trucks (electricity)
    #      - CO2 from diesel trucks (if there are any in the mix)
    #   2. DIESEL-ONLY FLEET = all tours are driven by diesel trucks
    # -------------------------------------------------------------------------
    try:
        fig = plt.figure(figsize=(18, 12))
        gs = fig.add_gridspec(2, 2, height_ratios=[2, 1.2], hspace=0.30, wspace=0.25)
        ax1 = fig.add_subplot(gs[0, 0])
        ax2 = fig.add_subplot(gs[0, 1])

        diesel_consumption_per_100km = truck_data['Diesel']['avg_diesel_per_100km']

        # ================================================================
        # OPTIMIZED FLEET - actual CO2 emissions
        # ================================================================

        # CO2 from electric trucks (electricity consumption × CO2 factor of electricity)
        etruck_energy_year = sum(
            sum(slot_data['power'][t] * INTERVAL_HOURS for t in range(TIME_INTERVALS))
            for slot_data in active_slots if slot_data['type'] != 'Diesel'
        ) * OPERATING_DAYS
        co2_etruck_optimized = etruck_energy_year * CO2_ELECTRICITY_PER_KWH / 1000  # metric tons

        # CO2 from diesel trucks in the optimized fleet
        diesel_km_optimized = 0
        for j in range(n):
            if w[j, 'Diesel'].X > 0.5:
                diesel_km_optimized += routes[j]['distance_total']
        diesel_km_optimized_year = diesel_km_optimized * OPERATING_DAYS
        diesel_liters_optimized = (diesel_km_optimized_year / 100) * diesel_consumption_per_100km
        co2_diesel_optimized = diesel_liters_optimized * CO2_DIESEL_PER_LITER / 1000  # metric tons

        # Total CO2 of the optimized fleet
        co2_optimized_total = co2_etruck_optimized + co2_diesel_optimized

        # ================================================================
        # DIESEL-ONLY FLEET - alternative scenario
        # ================================================================
        # All tours with diesel trucks
        total_km_year = sum(routes[j]['distance_total'] for j in range(n)) * OPERATING_DAYS
        diesel_liters_alternative = (total_km_year / 100) * diesel_consumption_per_100km
        co2_diesel_alternative = diesel_liters_alternative * CO2_DIESEL_PER_LITER / 1000  # metric tons

        # ================================================================
        # LEFT CHART: main comparison
        # ================================================================

        # The label depends on the fleet composition
        if num_diesel_opt == 0:
            opt_label = f'Optimized fleet\n(100% E-Truck)'
        elif num_etrucks_opt == 0:
            opt_label = f'Optimized fleet\n(100% Diesel)'
        else:
            opt_label = f'Optimized fleet\n(Mix: {num_etrucks_opt} E-Trucks + {num_diesel_opt} Diesel)'

        labels = [opt_label, 'Diesel-only fleet\n(100% Diesel)']
        values = [co2_optimized_total, co2_diesel_alternative]
        colors = ['#2196F3', '#795548']

        bars = ax1.bar(labels, values, color=colors, alpha=0.85, edgecolor='black', linewidth=2)
        ax1.set_ylabel('CO2 emissions (metric tons/year)', fontsize=12)
        ax1.set_title('CO2 emissions comparison', fontsize=13, fontweight='bold')
        ax1.grid(True, alpha=0.3, axis='y')

        # Values on the bars
        for bar, val in zip(bars, values):
            ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(values)*0.02,
                    f'{val:.1f} t', ha='center', va='bottom', fontsize=12, fontweight='bold')

        if max(values) > 0:
            ax1.set_ylim(0, max(values) * 1.1)  # Space for the labels

        # Compute the CO2 savings (shown later below the title)
        co2_savings = co2_diesel_alternative - co2_optimized_total
        savings_pct = co2_savings / co2_diesel_alternative * 100 if co2_diesel_alternative > 0 else 0

        # ================================================================
        # RIGHT CHART: breakdown of the optimized fleet
        # ================================================================

        if co2_etruck_optimized > 0 or co2_diesel_optimized > 0:
            # Stacked bar for the optimized fleet
            bar_width = 0.5

            # Breakdown of the optimized fleet
            ax2.bar(0, co2_etruck_optimized, bar_width, label=f'E-Truck (electricity): {co2_etruck_optimized:.1f} t',
                   color='#4CAF50', alpha=0.85, edgecolor='black')
            ax2.bar(0, co2_diesel_optimized, bar_width, bottom=co2_etruck_optimized,
                   label=f'Diesel (fuel): {co2_diesel_optimized:.1f} t',
                   color='#795548', alpha=0.85, edgecolor='black')

            # Diesel alternative
            ax2.bar(1, co2_diesel_alternative, bar_width,
                   label=f'Diesel only: {co2_diesel_alternative:.1f} t',
                   color='#A1887F', alpha=0.85, edgecolor='black')

            ax2.set_xticks([0, 1])
            ax2.set_xticklabels(['Optimized', 'Diesel only'], fontsize=11)
            ax2.set_ylabel('CO2 emissions (metric tons/year)', fontsize=12)
            ax2.set_title('CO2 breakdown', fontsize=13, fontweight='bold')
            ax2.set_ylim(0, max(values) * 1.1)  # Same scale as the left chart
            # Legend below the chart
            ax2.legend(loc='upper center', fontsize=10, bbox_to_anchor=(0.5, -0.12), ncol=3,
                      framealpha=0.95, edgecolor='black')
            ax2.grid(True, alpha=0.3, axis='y')

            # Totals on the bars
            ax2.text(0, co2_optimized_total + max(values)*0.02,
                    f'Σ {co2_optimized_total:.1f} t', ha='center', va='bottom', fontsize=10, fontweight='bold')
            ax2.text(1, co2_diesel_alternative + max(values)*0.02,
                    f'Σ {co2_diesel_alternative:.1f} t', ha='center', va='bottom', fontsize=10, fontweight='bold')

        else:
            ax2.text(0.5, 0.5, 'No emission data', ha='center', va='center', fontsize=14)

        # ================================================================
        # Info boxes with calculation details (lower row)
        # ================================================================
        # Convert the CO2 factors for display
        co2_electricity_g_kwh = CO2_ELECTRICITY_PER_KWH * 1000  # kg -> g
        co2_diesel_kg_liter = CO2_DIESEL_PER_LITER              # in kg

        # Left info box: parameters and factors
        ax_info1 = fig.add_subplot(gs[1, 0])
        ax_info1.axis('off')

        param_text = f"""CO2 CALCULATION PARAMETERS (input values)
{'━'*50}

ELECTRICITY (E-TRUCK):
  CO2 factor:          {CO2_ELECTRICITY_PER_KWH:>8.2f} kg CO2/kWh
                       ({co2_electricity_g_kwh:.0f} g CO2/kWh)
  Source:              German electricity mix

DIESEL:
  CO2 factor:          {co2_diesel_kg_liter:>8.2f} kg CO2/liter
                       ({co2_diesel_kg_liter*1000:,.0f} g CO2/liter)
  Consumption:         {diesel_consumption_per_100km:>8.1f} liters/100 km
  Source:              Diesel combustion

OPERATING DAYS:        {OPERATING_DAYS:>8} days/year
{'━'*50}"""

        ax_info1.text(0.5, 0.95, param_text, transform=ax_info1.transAxes, multialignment='left',
                     fontsize=9, verticalalignment='top', ha='center',
                     fontfamily='monospace', bbox=dict(boxstyle='round,pad=0.5',
                     facecolor='#FFF3E0', edgecolor='#FF9800', alpha=0.95, linewidth=2))

        # Right info box: calculation results
        ax_info2 = fig.add_subplot(gs[1, 1])
        ax_info2.axis('off')

        result_text = f"""CO2 CALCULATION RESULTS (per year)
{'━'*50}

OPTIMIZED FLEET:
  E-Truck electricity use: {etruck_energy_year:>12,.0f} kWh
  → CO2 from E-Trucks:     {co2_etruck_optimized:>12.1f} t

  Diesel km (in the mix):  {diesel_km_optimized_year:>12,.0f} km
  Diesel consumption:      {diesel_liters_optimized:>12,.0f} liters
  → CO2 from diesel:       {co2_diesel_optimized:>12.1f} t
  ────────────────────────────────────────────────
  TOTAL OPTIMIZED:         {co2_optimized_total:>12.1f} t

DIESEL-ONLY FLEET:
  Distance of all tours:   {total_km_year:>12,.0f} km
  Diesel consumption:      {diesel_liters_alternative:>12,.0f} liters
  → CO2 of diesel fleet:   {co2_diesel_alternative:>12.1f} t

{'━'*50}
CO2 SAVINGS:               {co2_savings:>12.1f} t/year
                           {f'({savings_pct:.2f}':>12}%)
{'━'*50}"""

        ax_info2.text(0.5, 0.95, result_text, transform=ax_info2.transAxes, multialignment='left',
                     fontsize=9, verticalalignment='top', ha='center',
                     fontfamily='monospace', bbox=dict(boxstyle='round,pad=0.5',
                     facecolor='#E8F5E9', edgecolor='#4CAF50', alpha=0.95, linewidth=2))

        # Show the CO2 savings as a highlight below the title
        if co2_savings > 0:
            savings_text = f'CO2 savings: {co2_savings:.1f} t/year ({savings_pct:.1f}%)'
            savings_color = 'green'
        else:
            savings_text = f'Extra CO2 emissions: {-co2_savings:.1f} t/year ({-savings_pct:.1f}%)'
            savings_color = 'red'

        fig.text(0.5, 0.92, savings_text, ha='center', va='bottom', fontsize=12,
                fontweight='bold', color=savings_color,
                bbox=dict(boxstyle='round,pad=0.4', facecolor='white', edgecolor=savings_color, alpha=0.95))

        plt.suptitle('Dashboard 31: CO2 emissions - optimized fleet vs. diesel-only fleet',
                    fontsize=14, fontweight='bold', y=0.98)
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_31_co2_savings.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 31: CO2 emission chart created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 31', str(e)))
        print(f"  Dashboard 31: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 36: Detailed battery storage analysis
    # Charts only if battery storage is installed; otherwise the picture shows a note
    # -------------------------------------------------------------------------
    storage_active = storage_capacity_value > 0 or storage_power_value > 0

    if storage_active:
        try:
            fig, axes = plt.subplots(3, 1, figsize=(16, 14), sharex=True)

            # Subplot 1: storage SOC profile
            ax1 = axes[0]
            ax1.fill_between(range(TIME_INTERVALS), storage_soc_profile, alpha=0.4, color='purple')
            ax1.plot(range(TIME_INTERVALS), storage_soc_profile, 'purple', linewidth=2, label='Storage SOC')
            if storage_capacity_value > 0:
                ax1.axhline(y=storage_capacity_value * STORAGE_DOD, color='red', linestyle='--',
                            linewidth=1.5, label=f'Max. usable ({STORAGE_DOD*100:.2f}% DoD): {storage_capacity_value * STORAGE_DOD:.2f} kWh')
            ax1.set_ylabel('SOC (kWh)')
            ax1.set_title('Dashboard 36: Detailed battery storage analysis')
            ax1.legend(loc='upper right')
            ax1.grid(True, alpha=0.3)
            ax1.set_xlim(0, TIME_INTERVALS)

            # Subplot 2: charge and discharge
            ax2 = axes[1]
            ax2.bar(range(TIME_INTERVALS), storage_charge_profile, color='orange', alpha=0.7, label='Charge', width=1.0)
            ax2.bar(range(TIME_INTERVALS), [-x for x in storage_discharge_profile], color='blue', alpha=0.7, label='Discharge', width=1.0)
            ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
            if storage_power_value > 0:
                ax2.axhline(y=storage_power_value, color='red', linestyle=':', linewidth=1.5, label=f'Max. power: ±{storage_power_value:.2f} kW')
                ax2.axhline(y=-storage_power_value, color='red', linestyle=':', linewidth=1.5)
            ax2.set_ylabel('Power (kW)')
            ax2.set_title('Storage activity: charge (+) and discharge (-)')
            ax2.legend(loc='upper right')
            ax2.grid(True, alpha=0.3)

            # Subplot 3: charging load vs. grid import (only useful with storage)
            ax3 = axes[2]
            ax3.fill_between(range(TIME_INTERVALS), grid_profile, alpha=0.3, color='blue', label='Charging load (E-Trucks)')
            ax3.fill_between(range(TIME_INTERVALS), grid_import_profile, alpha=0.5, color='green', label='Grid import (after storage)')
            ax3.plot(range(TIME_INTERVALS), grid_profile, 'b-', linewidth=1, alpha=0.5)
            ax3.plot(range(TIME_INTERVALS), grid_import_profile, 'g-', linewidth=2)
            ax3.axhline(y=grid_max_power_value, color='red', linestyle='--', linewidth=2,
                        label=f'Grid limit: {grid_max_power_value:.2f} kW')
            ax3.set_xlabel('Time')
            ax3.set_ylabel('Power (kW)')
            peak_reduction_db36 = GRID_MAX - peak_grid_import_value
            ax3.set_title(f'Peak shaving: {GRID_MAX:.2f} kW → {peak_grid_import_value:.2f} kW (reduction: {peak_reduction_db36:.2f} kW)')
            ax3.legend(loc='upper right')
            ax3.grid(True, alpha=0.3)
            set_time_axis(ax3)

            # Info box
            info_text = (f"Storage: {storage_power_value:.2f} kW / {storage_capacity_value:.2f} kWh\n"
                         f"Grid upgrade: {'YES' if grid_upgrade_active else 'NO'}\n"
                         f"Storage cost: {storage_total:,.2f} EUR/year")
            fig.text(0.02, 0.02, info_text, fontsize=10, verticalalignment='bottom',
                     bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

            plt.tight_layout()
            plt.subplots_adjust(bottom=0.12)
            plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_36_battery_storage.png'), dpi=150, bbox_inches='tight')
            plt.close()
            print("  Dashboard 36: Detailed battery storage analysis created")
        except Exception as e:
            dashboard_errors.append(('Dashboard 36', str(e)))
            print(f"  Dashboard 36: ERROR - {e}")
            plt.close('all')
    else:
        # No storage installed: create a dashboard with a note instead
        try:
            fig, ax = plt.subplots(figsize=(12, 8))
            ax.axis('off')
            note_text = """
╔══════════════════════════════════════════════════════════════════════╗
║                    DASHBOARD 36: BATTERY STORAGE                     ║
╠══════════════════════════════════════════════════════════════════════╣
║                                                                      ║
║   NO STORAGE INSTALLED                                               ║
║                                                                      ║
║   The optimizer decided that battery storage is                      ║
║   NOT economical for this configuration.                             ║
║                                                                      ║
║   Possible reasons:                                                  ║
║   • The charging load has no large peaks                             ║
║   • The demand charge is lower than the storage cost                 ║
║   • The grid connection is large enough                              ║
║                                                                      ║
║   Storage parameters (if needed):                                    ║
║   • CAPEX power: """ + f"{STORAGE_CAPEX_POWER} EUR/kW/year".ljust(52) + """║
║   • CAPEX capacity: """ + f"{STORAGE_CAPEX_CAPACITY} EUR/kWh/year".ljust(49) + """║
║   • OPEX: """ + f"{STORAGE_OPEX_RATE*100:.2f}% of the investment".ljust(59) + """║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝
            """
            ax.text(0.5, 0.5, note_text, transform=ax.transAxes, fontsize=11,
                    verticalalignment='center', horizontalalignment='center',
                    fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9))
            ax.set_title('Dashboard 36: Battery storage analysis', fontsize=14, fontweight='bold')
            plt.tight_layout()
            plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_36_battery_storage.png'), dpi=150, bbox_inches='tight')
            plt.close()
            print("  Dashboard 36: NO STORAGE - dashboard with a note created")
        except Exception as e:
            dashboard_errors.append(('Dashboard 36', str(e)))
            print(f"  Dashboard 36: ERROR - {e}")
            plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 37: Overview of all trucks (electric + diesel)
    # Combines the most important information from dashboards 1-5 for all vehicles
    # -------------------------------------------------------------------------
    try:
        # Get the number of diesel trucks
        num_diesel_trucks = int(num_trucks_type['Diesel'].X)
        has_diesel = num_diesel_trucks > 0

        # Layout: 5 rows (SOC, charging power, spot occupancy, tour activity of electric trucks, tours of diesel trucks)
        num_rows = 5 if has_diesel else 4
        fig, axes = plt.subplots(num_rows, 1, figsize=(20, 4 * num_rows), sharex=True)

        colors_etruck = plt.cm.tab10(np.linspace(0, 1, max(len(active_slots), 1)))

        # ================================================================
        # ROW 1: SOC profiles of all electric trucks
        # ================================================================
        ax1 = axes[0]
        for idx, slot_data in enumerate(active_slots):
            ax1.plot(range(TIME_INTERVALS), slot_data['soc'], color=colors_etruck[idx],
                    label=f"E-Truck {idx+1} ({slot_data['type']})", linewidth=2)
        ax1.set_ylabel('SOC (kWh)', fontsize=11)
        ax1.set_title('SOC profiles of all E-Trucks (normalized)', fontsize=12, fontweight='bold')
        ax1.legend(bbox_to_anchor=(1.01, 1), loc='upper left', fontsize=9)
        ax1.grid(True, alpha=0.3)
        ax1.set_xlim(0, TIME_INTERVALS)

        # ================================================================
        # ROW 2: charging power of all electric trucks (stacked)
        # ================================================================
        ax2 = axes[1]
        bottom = np.zeros(TIME_INTERVALS)
        for idx, slot_data in enumerate(active_slots):
            ax2.bar(range(TIME_INTERVALS), slot_data['power'], bottom=bottom,
                   color=colors_etruck[idx], label=f"E-Truck {idx+1}", alpha=0.8, width=1.0)
            bottom += np.array(slot_data['power'])
        ax2.set_ylabel('Charging power (kW)', fontsize=11)
        ax2.set_title('Charging power of all E-Trucks (stacked)', fontsize=12, fontweight='bold')
        ax2.legend(bbox_to_anchor=(1.01, 1), loc='upper left', fontsize=9)
        ax2.grid(True, alpha=0.3, axis='y')

        # ================================================================
        # ROW 3: spot occupancy of all electric trucks (as a heatmap)
        # ================================================================
        ax3 = axes[2]
        # Matrix: rows = electric trucks, columns = time, value = spot number (0 = no spot)
        spot_matrix = np.zeros((len(active_slots), TIME_INTERVALS))
        for idx, slot_data in enumerate(active_slots):
            slot_idx = slot_data['slot']
            for t in range(TIME_INTERVALS):
                for s in range(total_spots_val):
                    if at_spot[slot_idx, s, t].X > 0.5:
                        spot_matrix[idx, t] = s + 1  # Numbered from 1

        im = ax3.imshow(spot_matrix, aspect='auto', cmap='tab20', vmin=0, vmax=total_spots_val+1,
                       extent=[0, TIME_INTERVALS, len(active_slots)-0.5, -0.5])
        ax3.set_ylabel('E-Truck', fontsize=11)
        ax3.set_yticks(range(len(active_slots)))
        ax3.set_yticklabels([f'E-Truck {i+1}' for i in range(len(active_slots))], fontsize=9)
        ax3.set_title(f'Spot occupancy of all E-Trucks ({total_spots_val} charging spots available)', fontsize=12, fontweight='bold')
        # Color bar for the spots, with a label
        cbar = plt.colorbar(im, cax=ax3.inset_axes([1.01, 0.1, 0.01, 0.8]))
        cbar.set_label('Spot no. (0 = no spot)', fontsize=9)

        # ================================================================
        # ROW 4: tour activity of all electric trucks (when they are on tour)
        # ================================================================
        ax4 = axes[3]
        for idx, slot_data in enumerate(active_slots):
            slot_idx = slot_data['slot']
            # One bar per tour
            for j in slot_data['tours']:
                start_t = routes[j]['start_interval']
                end_t = routes[j]['end_interval']
                ax4.barh(idx, end_t - start_t, left=start_t, height=0.7,
                        color=colors_etruck[idx], alpha=0.8, edgecolor='black', linewidth=0.5)
                # Tour id in the middle
                mid_t = (start_t + end_t) / 2
                ax4.text(mid_t, idx, routes[j]['route_id'], ha='center', va='center',
                        fontsize=7, fontweight='bold', color='white')
        ax4.set_ylabel('E-Truck', fontsize=11)
        ax4.set_yticks(range(len(active_slots)))
        ax4.set_yticklabels([f'E-Truck {i+1}' for i in range(len(active_slots))], fontsize=9)
        ax4.set_title('Tour activity of E-Trucks (colored bars = on tour, gaps = at the depot/can charge)', fontsize=12, fontweight='bold')
        ax4.set_xlim(0, TIME_INTERVALS)
        ax4.grid(True, alpha=0.3, axis='x')
        # Legend for the tour activity of the electric trucks
        from matplotlib.patches import Patch
        legend_etruck = [Patch(facecolor=colors_etruck[i], edgecolor='black', alpha=0.8,
                            label=f'E-Truck {i+1}') for i in range(len(active_slots))]
        ax4.legend(handles=legend_etruck, bbox_to_anchor=(1.01, 1), loc='upper left', fontsize=9)

        # ================================================================
        # ROW 5: tours of the diesel trucks (if there are any)
        # ================================================================
        if has_diesel:
            ax5 = axes[4]

            # Get the diesel tours and distribute them among the trucks (as in dashboard 15)
            diesel_tours = [j for j in range(n) if w[j, 'Diesel'].X > 0.5]
            diesel_tours_sorted = sorted(diesel_tours, key=lambda j: routes[j]['start_interval'])

            diesel_truck_tours = [[] for _ in range(num_diesel_trucks)]
            diesel_truck_end_times = [0] * num_diesel_trucks

            for j in diesel_tours_sorted:
                tour_start = routes[j]['start_interval']
                tour_end = routes[j]['end_interval']
                best_truck = 0
                for d in range(num_diesel_trucks):
                    if diesel_truck_end_times[d] <= tour_start:
                        best_truck = d
                        break
                    elif diesel_truck_end_times[d] < diesel_truck_end_times[best_truck]:
                        best_truck = d
                diesel_truck_tours[best_truck].append(j)
                diesel_truck_end_times[best_truck] = tour_end

            # Colors for the diesel trucks (orange-brown shades)
            colors_diesel = plt.cm.Oranges(np.linspace(0.4, 0.9, max(num_diesel_trucks, 1)))

            for d in range(num_diesel_trucks):
                for j in diesel_truck_tours[d]:
                    start_t = routes[j]['start_interval']
                    end_t = routes[j]['end_interval']
                    ax5.barh(d, end_t - start_t, left=start_t, height=0.7,
                            color=colors_diesel[d], alpha=0.9, edgecolor='black', linewidth=0.5)
                    mid_t = (start_t + end_t) / 2
                    ax5.text(mid_t, d, routes[j]['route_id'], ha='center', va='center',
                            fontsize=7, fontweight='bold', color='white')

            ax5.set_ylabel('Diesel truck', fontsize=11)
            ax5.set_yticks(range(num_diesel_trucks))
            ax5.set_yticklabels([f'Diesel {d+1}' for d in range(num_diesel_trucks)], fontsize=9)
            ax5.set_title('Tour activity of diesel trucks (orange bars = on tour, gaps = at the depot)', fontsize=12, fontweight='bold')
            ax5.set_xlim(0, TIME_INTERVALS)
            ax5.grid(True, alpha=0.3, axis='x')
            ax5.set_xlabel('Time of day', fontsize=11)
            # Legend for the tour activity of the diesel trucks
            legend_diesel = [Patch(facecolor=colors_diesel[d], edgecolor='black', alpha=0.9,
                                  label=f'Diesel {d+1}') for d in range(num_diesel_trucks)]
            ax5.legend(handles=legend_diesel, bbox_to_anchor=(1.01, 1), loc='upper left', fontsize=9)

            # X-axis with times of day only on the last plot
            set_time_axis(ax5)
        else:
            # No diesel trucks: x-axis on ax4
            ax4.set_xlabel('Time (15-min intervals)', fontsize=11)
            set_time_axis(ax4)

        # X-axis for all other plots
        for ax in axes[:-1]:
            set_time_axis(ax)

        # Title with fleet info
        title_text = f'Dashboard 37: Complete fleet overview ({len(active_slots)} E-Trucks + {num_diesel_trucks} diesel trucks)'
        plt.suptitle(title_text, fontsize=16, fontweight='bold', y=1.01)

        plt.tight_layout()
        plt.subplots_adjust(right=0.88, hspace=0.25, bottom=0.03)

        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_37_fleet_overview.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print(f"  Dashboard 37: Complete fleet overview created ({len(active_slots)} E-Trucks + {num_diesel_trucks} Diesel)")
    except Exception as e:
        dashboard_errors.append(('Dashboard 37', str(e)))
        print(f"  Dashboard 37: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 34: Summary of all dashboards (with storage)
    # -------------------------------------------------------------------------
    try:
        fig, ax = plt.subplots(figsize=(14, 18))
        ax.axis('off')

        summary_text = """
    ╔══════════════════════════════════════════════════════════════════════════════════╗
    ║             DASHBOARD OVERVIEW - WITH BATTERY STORAGE & GRID UPGRADE             ║
    ╠══════════════════════════════════════════════════════════════════════════════════╣
    ║                                                                                  ║
    ║  INDIVIDUAL ELECTRIC TRUCKS (1-5):                                               ║
    ║  ├─ Dashboard 1.x: SOC profile per electric truck (normalized)                   ║
    ║  ├─ Dashboard 2.x: Charging power per electric truck                             ║
    ║  ├─ Dashboard 3.x: Spot occupancy per electric truck                             ║
    ║  ├─ Dashboard 4.x: Tour activity per electric truck                              ║
    ║  └─ Dashboard 5.x: SOC + charging power combined                                 ║
    ║                                                                                  ║
    ║  DEPOT OVERVIEW (6-8):                                                           ║
    ║  ├─ Dashboard 6: All SOC profiles                                                ║
    ║  ├─ Dashboard 7: Stacked charging power                                          ║
    ║  └─ Dashboard 8: Spot occupancy timeline                                         ║
    ║                                                                                  ║
    ║  CHARGERS (9, 18, 28):                                                           ║
    ║  ├─ Dashboard 9.x: Usage per charger                                             ║
    ║  ├─ Dashboard 18: Charger utilization                                            ║
    ║  └─ Dashboard 28: Charger configuration                                          ║
    ║                                                                                  ║
    ║  PEAK LOAD, GRID LOAD & STORAGE (10-11, 17, 27, 36):                             ║
    ║  ├─ Dashboard 10: Peak load analysis (charging load vs. grid import + storage)   ║
    ║  ├─ Dashboard 11: Peak load histogram                                            ║
    ║  ├─ Dashboard 17: Day/night analysis                                             ║
    ║  ├─ Dashboard 27: Hourly charging power                                          ║
    ║  └─ Dashboard 36: Detailed battery storage analysis                              ║
    ║                                                                                  ║
    ║  COST (12-13, 26, 30):                                                           ║
    ║  ├─ Dashboard 12: Cost breakdown (pie)                                           ║
    ║  ├─ Dashboard 13: Cost breakdown (bars)                                          ║
    ║  ├─ Dashboard 26: Cost per electric truck                                        ║
    ║  └─ Dashboard 30: Optimized fleet vs. diesel-only fleet                          ║
    ║                                                                                  ║
    ║  KPIs & ANALYSES (14-16, 19-25, 29, 31):                                         ║
    ║  ├─ Dashboard 14: KPI overview                                                   ║
    ║  ├─ Dashboard 15: Tour assignment matrix                                         ║
    ║  ├─ Dashboard 16: Energy consumption per tour                                    ║
    ║  ├─ Dashboard 19: SOC range vs. battery capacity                                 ║
    ║  ├─ Dashboard 20: SOC heatmap                                                    ║
    ║  ├─ Dashboard 21: Charging power heatmap                                         ║
    ║  ├─ Dashboard 22: Spot switch analysis                                           ║
    ║  ├─ Dashboard 23: Charging times                                                 ║
    ║  ├─ Dashboard 24: Energy charged                                                 ║
    ║  ├─ Dashboard 25: Average charging power                                         ║
    ║  ├─ Dashboard 29: Fleet overview                                                 ║
    ║  └─ Dashboard 31: CO2 emissions comparison                                       ║
    ║                                                                                  ║
    ║  OTHER (34, 35, 37):                                                             ║
    ║  ├─ Dashboard 34: This overview                                                  ║
    ║  ├─ Dashboard 35: Integrated dashboard                                           ║
    ║  └─ Dashboard 37: COMPLETE OVERVIEW OF ALL TRUCKS (electric + diesel)            ║
    ║                                                                                  ║
    ╚══════════════════════════════════════════════════════════════════════════════════╝
        """

        ax.text(0.5, 0.5, summary_text, transform=ax.transAxes, fontsize=10,
                verticalalignment='center', horizontalalignment='center',
                fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='white', alpha=0.9))
        ax.set_title('Dashboard 34: Overview of all dashboards (with storage & grid)', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARDS_DIR, 'dashboard_34_summary.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 34: Summary created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 34', str(e)))
        print(f"  Dashboard 34: ERROR - {e}")
        plt.close('all')

    # Summary of the dashboard creation
    print(f"\n{'='*80}")
    if dashboard_errors:
        print(f"DASHBOARDS CREATED (with {len(dashboard_errors)} errors)")
        print(f"{'='*80}")
        print("These dashboards could not be created:")
        for db_name, error_msg in dashboard_errors:
            print(f"  - {db_name}: {error_msg}")
    else:
        print(f"ALL DASHBOARDS CREATED SUCCESSFULLY")
    print(f"{'='*80}")
    print(f"Files: dashboard_*.png")

    # =============================================================================
    # DETAILED CSV EXPORT - ALL PARAMETERS AND RESULTS
    # =============================================================================
    # This section creates the CSV files with all calculated values
    # for a full analysis in a spreadsheet or BI tool

    print(f"\n{'='*80}")
    print("CREATING DETAILED CSV EXPORTS")
    print(f"{'='*80}")

    # List of CSV export errors
    csv_errors = []

    # Time labels for all exports (defined above as time_labels)

    # -------------------------------------------------------------------------
    # CSV 1: EXECUTIVE SUMMARY - key figures
    # -------------------------------------------------------------------------
    try:
        # Calculate additional KPIs
        total_km_day = sum(routes[j]['distance_total'] for j in range(n))
        total_km_year = total_km_day * OPERATING_DAYS
        total_toll_km_day = sum(routes[j]['distance_toll'] for j in range(n))
        energy_per_km = (sum(grid_profile) * INTERVAL_HOURS / total_km_day) if total_km_day > 0 else 0
        cost_per_km = model.objVal / total_km_year if total_km_year > 0 else 0

        # Charging ratio: share of the depot time in which a truck charges, in %
        total_depot_intervals = sum(sum(1 for t in range(TIME_INTERVALS) if at_depot[slot_data['slot'], t].X > 0.5) for slot_data in active_slots)
        total_charging_intervals = sum(sum(1 for t in range(TIME_INTERVALS) if slot_data['power'][t] > 0.1) for slot_data in active_slots)
        charging_factor = (total_charging_intervals / total_depot_intervals * 100) if total_depot_intervals > 0 else 0

        summary_data = {
            'Category': [
                # OPTIMIZATION
                'Optimization', 'Optimization', 'Optimization', 'Optimization',
                # FLEET
                'Fleet', 'Fleet', 'Fleet', 'Fleet', 'Fleet',
                # INFRASTRUCTURE
                'Infrastructure', 'Infrastructure', 'Infrastructure', 'Infrastructure',
                # GRID & STORAGE
                'Grid_and_Storage', 'Grid_and_Storage', 'Grid_and_Storage', 'Grid_and_Storage', 'Grid_and_Storage',
                'Grid_and_Storage', 'Grid_and_Storage', 'Grid_and_Storage', 'Grid_and_Storage',
                # ENERGY
                'Energy', 'Energy', 'Energy', 'Energy', 'Energy', 'Energy', 'Energy',
                # COST
                'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost',
                # KPIs
                'KPI', 'KPI', 'KPI', 'KPI', 'KPI', 'KPI'
            ],
            'Parameter': [
                # OPTIMIZATION
                'Total_Cost_EUR_Year', 'MIP_Gap_Percent', 'Number_of_Variables', 'Number_of_Constraints',
                # FLEET
                'Number_of_E_Trucks', 'Number_of_Diesel_Trucks', 'Number_of_Trucks_Total', 'Number_of_Tours', 'Number_of_Tours_per_Truck_Average',
                # INFRASTRUCTURE
                'Number_of_Chargers', 'Number_of_Charging_Spots', 'Max_Installed_Power_kW', 'Charger_Utilization_Percent',
                # GRID & STORAGE
                'Grid_Upgrade_Active', 'Grid_Base_kW', 'Grid_Upgrade_kW', 'Grid_Max_Power_kW',
                'Storage_Power_kW', 'Storage_Capacity_kWh', 'Storage_Max_SOC_kWh',
                'Storage_Max_Charge_kW', 'Storage_Max_Discharge_kW',
                # ENERGY
                'Peak_Charging_Load_kW', 'Peak_Grid_Import_kW', 'Peak_Reduction_kW', 'Peak_Reduction_Percent',
                'Energy_Day_kWh', 'Energy_Year_kWh', 'Average_Charging_Power_kW',
                # COST
                'Fixed_Cost_Trucks_EUR_Year', 'Variable_Cost_EUR_Year', 'Charger_Cost_EUR_Year',
                'Electricity_Base_Fee_EUR_Year', 'Demand_Charge_EUR_Year', 'Storage_Cost_EUR_Year',
                'Grid_Upgrade_Cost_EUR_Year', 'Energy_Cost_Electricity_EUR_Year', 'Energy_Cost_Diesel_EUR_Year',
                # KPIs
                'Cost_per_E_Truck_EUR_Year', 'Cost_per_kWh_EUR', 'Cost_per_km_EUR',
                'Energy_per_km_kWh', 'Charging_Factor_Percent', 'Average_Grid_Import_kW'
            ],
            'Value': [
                # OPTIMIZATION
                model.objVal, model.MIPGap * 100, model.NumVars, model.NumConstrs,
                # FLEET
                len(active_slots), truck_counts.get('Diesel', 0), len(active_slots) + truck_counts.get('Diesel', 0),
                n, n / (len(active_slots) + truck_counts.get('Diesel', 0)) if (len(active_slots) + truck_counts.get('Diesel', 0)) > 0 else 0,
                # INFRASTRUCTURE
                num_chargers_purchased, total_spots_val, max_inst,
                (peak_actual / max_inst * 100) if max_inst > 0 else 0,
                # GRID & STORAGE
                1 if grid_upgrade_active else 0, GRID_MAX_POWER_BASE,
                GRID_UPGRADE_POWER if grid_upgrade_active else 0, grid_max_power_value,
                storage_power_value, storage_capacity_value, max(storage_soc_profile),
                max(storage_charge_profile), max(storage_discharge_profile),
                # ENERGY
                peak_actual, peak_grid_import_value, peak_reduction,
                (peak_reduction / GRID_MAX * 100) if GRID_MAX > 0 else 0,
                sum(grid_profile) * INTERVAL_HOURS, sum(grid_profile) * INTERVAL_HOURS * OPERATING_DAYS,
                np.mean(grid_profile),
                # COST
                fix_total, sum(var_costs[i][t] * w[i, t].X for i in range(n) for t in TRUCK_TYPES),
                charger_total, ELECTRICITY_BASE_FEE, peak_cost_final, storage_total,
                GRID_UPGRADE_COST if grid_upgrade_active else 0,
                sum(var_costs[i][et] * w[i, et].X for i in range(n) for et in ETRUCK_TYPES),  # Consistent with the objective function
                sum(var_costs[i]['Diesel'] for i in range(n) if w[i, 'Diesel'].X > 0.5),
                # KPIs
                model.objVal / len(active_slots) if len(active_slots) > 0 else 0,
                model.objVal / (sum(grid_profile) * INTERVAL_HOURS * OPERATING_DAYS) if sum(grid_profile) > 0 else 0,
                cost_per_km, energy_per_km, charging_factor, GRID_IMPORT_MEAN
            ],
            'Unit': [
                # OPTIMIZATION
                'EUR/year', '%', 'units', 'units',
                # FLEET
                'units', 'units', 'units', 'units', 'tours/truck',
                # INFRASTRUCTURE
                'units', 'units', 'kW', '%',
                # GRID & STORAGE
                'yes/no', 'kW', 'kW', 'kW', 'kW', 'kWh', 'kWh', 'kW', 'kW',
                # ENERGY
                'kW', 'kW', 'kW', '%', 'kWh/day', 'kWh/year', 'kW',
                # COST
                'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year',
                # KPIs
                'EUR/year', 'EUR/kWh', 'EUR/km', 'kWh/km', '%', 'kW'
            ]
        }
        df_summary = pd.DataFrame(summary_data)
        df_summary.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_01_executive_summary.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 1: export_01_executive_summary.csv created")
    except Exception as e:
        csv_errors.append(('Export 1', str(e)))
        print(f"  Export 1: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 2: FULL TIME SERIES - all 96 intervals with all variables
    # -------------------------------------------------------------------------
    try:
        timeseries_data = {
            'Interval': list(range(TIME_INTERVALS)),
            'Time': time_labels,
            'Hour': [t // 4 for t in range(TIME_INTERVALS)],
            'Minute': [(t % 4) * 15 for t in range(TIME_INTERVALS)],
            'Is_Night': [1 if is_night_interval(t) else 0 for t in range(TIME_INTERVALS)],
            'Is_Day': [0 if is_night_interval(t) else 1 for t in range(TIME_INTERVALS)],
            # Grid load
            'Grid_Load_kW': grid_profile,
            'Grid_Import_kW': grid_import_profile,
            'Peak_Shaving_kW': [grid_profile[t] - grid_import_profile[t] for t in range(TIME_INTERVALS)],
            'Grid_Utilization_Percent': [grid_import_profile[t] / grid_max_power_value * 100 if grid_max_power_value > 0 else 0 for t in range(TIME_INTERVALS)],
            # Storage
            'Storage_SOC_kWh': storage_soc_profile,
            'Storage_SOC_Percent': [s / (storage_capacity_value * STORAGE_DOD) * 100 if storage_capacity_value > 0 else 0 for s in storage_soc_profile],
            'Storage_Charge_kW': storage_charge_profile,
            'Storage_Discharge_kW': storage_discharge_profile,
            'Storage_Net_kW': [storage_charge_profile[t] - storage_discharge_profile[t] for t in range(TIME_INTERVALS)],
            # Aggregated values
            'Number_of_Trucks_Charging': [sum(1 for slot_data in active_slots if slot_data['power'][t] > 0.1) for t in range(TIME_INTERVALS)],
            'Number_of_Trucks_At_Depot': [sum(1 for slot_data in active_slots if at_depot[slot_data['slot'], t].X > 0.5) for t in range(TIME_INTERVALS)],
            'Number_of_Trucks_On_Tour': [sum(1 for slot_data in active_slots if on_any_tour[slot_data['slot'], t].X > 0.5) for t in range(TIME_INTERVALS)],
            # Cumulative energy
            'Energy_Cumulative_kWh': [sum(grid_profile[:t+1]) * INTERVAL_HOURS for t in range(TIME_INTERVALS)],
        }
        # Add SOC, power, depot status and tour status per electric truck
        for idx, slot_data in enumerate(active_slots):
            slot_id = slot_data['slot']
            timeseries_data[f'E_Truck_{slot_id}_SOC_kWh'] = slot_data['soc']
            timeseries_data[f'E_Truck_{slot_id}_SOC_Percent'] = [s / slot_data['cap'] * 100 if slot_data['cap'] > 0 else 0 for s in slot_data['soc']]
            timeseries_data[f'E_Truck_{slot_id}_Power_kW'] = slot_data['power']
            timeseries_data[f'E_Truck_{slot_id}_At_Depot'] = [1 if at_depot[slot_id, t].X > 0.5 else 0 for t in range(TIME_INTERVALS)]
            timeseries_data[f'E_Truck_{slot_id}_On_Tour'] = [1 if on_any_tour[slot_id, t].X > 0.5 else 0 for t in range(TIME_INTERVALS)]
            timeseries_data[f'E_Truck_{slot_id}_Charging'] = [1 if slot_data['power'][t] > 0.1 else 0 for t in range(TIME_INTERVALS)]
        df_timeseries = pd.DataFrame(timeseries_data)
        df_timeseries.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_02_time_series.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 2: export_02_time_series.csv created")
    except Exception as e:
        csv_errors.append(('Export 2', str(e)))
        print(f"  Export 2: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 3: ELECTRIC TRUCK DETAILS - full analysis per electric truck
    # -------------------------------------------------------------------------
    try:
        etruck_details = []
        for idx, slot_data in enumerate(active_slots):
            slot_id = slot_data['slot']
            et = slot_data['type']
            soc_vals = slot_data['soc']
            power_vals = slot_data['power']

            # Calculate detailed statistics
            charging_intervals = [t for t in range(TIME_INTERVALS) if power_vals[t] > 0.1]
            depot_intervals = [t for t in range(TIME_INTERVALS) if at_depot[slot_id, t].X > 0.5]
            tour_intervals = [t for t in range(TIME_INTERVALS) if on_any_tour[slot_id, t].X > 0.5]

            # Energy balance
            energy_charged = sum(power_vals) * INTERVAL_HOURS
            energy_used = sum(energy_consumption[j][et] for j in slot_data['tours'])

            # Time analysis
            time_charging = len(charging_intervals) * INTERVAL_HOURS
            time_at_depot = len(depot_intervals) * INTERVAL_HOURS
            time_on_tour = len(tour_intervals) * INTERVAL_HOURS

            # Distance analysis
            distance_total = sum(routes[j]['distance_total'] for j in slot_data['tours'])
            distance_toll = sum(routes[j]['distance_toll'] for j in slot_data['tours'])

            # Spot analysis
            spots_used = set()
            spot_switches = 0
            for s in range(total_spots_val):
                for t in range(TIME_INTERVALS):
                    if at_spot[slot_id, s, t].X > 0.5:
                        spots_used.add(s)
                        if t > 0 and at_spot[slot_id, s, t-1].X < 0.5:
                            spot_switches += 1

            etruck_details.append({
                'Slot_ID': slot_id,
                'Type': et,
                # Battery
                'Battery_Capacity_kWh': slot_data['cap'],
                'Max_Charging_Power_kW': truck_data[et]['max_power'],
                # SOC statistics
                'SOC_Min_kWh': min(soc_vals),
                'SOC_Max_kWh': max(soc_vals),
                'SOC_Average_kWh': np.mean(soc_vals),
                'SOC_Min_Percent': min(soc_vals) / slot_data['cap'] * 100 if slot_data['cap'] > 0 else 0,
                'SOC_Max_Percent': max(soc_vals) / slot_data['cap'] * 100 if slot_data['cap'] > 0 else 0,
                'SOC_Average_Percent': np.mean(soc_vals) / slot_data['cap'] * 100 if slot_data['cap'] > 0 else 0,
                'SOC_Standard_Deviation_kWh': np.std(soc_vals),
                # Charging power statistics
                'Power_Max_kW': max(power_vals),
                'Power_Average_Overall_kW': np.mean(power_vals),
                'Power_Average_When_Charging_kW': np.mean([p for p in power_vals if p > 0.1]) if charging_intervals else 0,
                'Power_Standard_Deviation_kW': np.std([p for p in power_vals if p > 0.1]) if charging_intervals else 0,
                # Energy
                'Energy_Charged_kWh_Day': energy_charged,
                'Energy_Charged_kWh_Year': energy_charged * OPERATING_DAYS,
                'Energy_Used_kWh_Day': energy_used,
                'Energy_Used_kWh_Year': energy_used * OPERATING_DAYS,
                'Energy_Balance_kWh_Day': energy_charged - energy_used,
                # Time
                'Time_Charging_Hours': time_charging,
                'Time_At_Depot_Hours': time_at_depot,
                'Time_On_Tour_Hours': time_on_tour,
                'Share_of_Time_Charging_Percent': time_charging / 24 * 100,
                'Share_of_Time_At_Depot_Percent': time_at_depot / 24 * 100,
                'Share_of_Time_On_Tour_Percent': time_on_tour / 24 * 100,
                'Charging_Factor_Percent': time_charging / time_at_depot * 100 if time_at_depot > 0 else 0,
                # Tours
                'Number_of_Tours': len(slot_data['tours']),
                'Tour_IDs': ','.join([str(t) for t in slot_data['tours']]),
                'Tour_Names': ','.join([routes[t]['route_id'] for t in slot_data['tours']]),
                # Distance
                'Distance_Total_km_Day': distance_total,
                'Distance_Toll_km_Day': distance_toll,
                'Distance_Total_km_Year': distance_total * OPERATING_DAYS,
                'Consumption_kWh_per_100km': (energy_used / distance_total * 100) if distance_total > 0 else 0,
                # Spot usage
                'Number_of_Spots_Used': len(spots_used),
                'Spots_Used': ','.join([str(s) for s in sorted(spots_used)]),
                'Number_of_Plug_Ins': spot_switches,
                # Cost
                'CAPEX_EUR_Year': truck_data[et]['capex_yearly'],
                'OPEX_EUR_Year': truck_data[et]['opex_yearly'],
                'GHG_Quota_Credit_EUR_Year': truck_data[et].get('ghg_credit_yearly', 0),
                'Fixed_Cost_Net_EUR_Year': fix_costs[et],
                'Electricity_Cost_EUR_Year': sum(var_costs[t][et] for t in slot_data['tours']),  # Consistent with the objective function
                'Total_Cost_Truck_EUR_Year': fix_costs[et] + sum(var_costs[t][et] for t in slot_data['tours'])
            })
        df_etrucks = pd.DataFrame(etruck_details)
        df_etrucks.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_03_electric_truck_details.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 3: export_03_electric_truck_details.csv created")
    except Exception as e:
        csv_errors.append(('Export 3', str(e)))
        print(f"  Export 3: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 5: CHARGERS - full charger analysis
    # -------------------------------------------------------------------------
    try:
        charger_details = []
        unit_count = {ct: 0 for ct in CHARGER_TYPES}
        for charger_position in range(MAX_CHARGERS):
            for ct in CHARGER_TYPES:
                # Only the type that is installed at this position
                if charger_type_at_pos[charger_position, ct].X < 0.5:
                    continue
                unit_count[ct] += 1

                # Spots of this charger
                s1 = charger_position * 2
                s2 = charger_position * 2 + 1

                # Calculate usage statistics
                total_power_s1 = sum(sum(at_spot[slot_data['slot'], s1, t].X * slot_data['power'][t] for slot_data in active_slots) for t in range(TIME_INTERVALS))
                total_power_s2 = sum(sum(at_spot[slot_data['slot'], s2, t].X * slot_data['power'][t] for slot_data in active_slots) for t in range(TIME_INTERVALS))
                occupied_s1 = sum(1 for t in range(TIME_INTERVALS) if any(at_spot[slot_data['slot'], s1, t].X > 0.5 for slot_data in active_slots))
                occupied_s2 = sum(1 for t in range(TIME_INTERVALS) if any(at_spot[slot_data['slot'], s2, t].X > 0.5 for slot_data in active_slots))

                charger_details.append({
                    'Charger_Position': charger_position,
                    'Charger_Type': ct,
                    'Charger_Unit': unit_count[ct],
                    'Max_Power_kW': charger_data[ct]['max_power'],
                    'Spots': f'{s1}, {s2}',
                    'Spot_1_ID': s1,
                    'Spot_2_ID': s2,
                    # Cost
                    'CAPEX_EUR_Year': charger_data[ct]['capex_yearly'],
                    'OPEX_EUR_Year': charger_data[ct]['opex_yearly'],
                    'Total_Cost_EUR_Year': charger_data[ct]['capex_yearly'] + charger_data[ct]['opex_yearly'],
                    # Usage of spot 1
                    'Spot_1_Occupied_Intervals': occupied_s1,
                    'Spot_1_Occupied_Hours': occupied_s1 * INTERVAL_HOURS,
                    'Spot_1_Utilization_Percent': occupied_s1 / TIME_INTERVALS * 100,
                    'Spot_1_Energy_kWh_Day': total_power_s1 * INTERVAL_HOURS,
                    # Usage of spot 2
                    'Spot_2_Occupied_Intervals': occupied_s2,
                    'Spot_2_Occupied_Hours': occupied_s2 * INTERVAL_HOURS,
                    'Spot_2_Utilization_Percent': occupied_s2 / TIME_INTERVALS * 100,
                    'Spot_2_Energy_kWh_Day': total_power_s2 * INTERVAL_HOURS,
                    # Total
                    'Total_Energy_kWh_Day': (total_power_s1 + total_power_s2) * INTERVAL_HOURS,
                    'Total_Energy_kWh_Year': (total_power_s1 + total_power_s2) * INTERVAL_HOURS * OPERATING_DAYS,
                    'Average_Utilization_Percent': (occupied_s1 + occupied_s2) / (2 * TIME_INTERVALS) * 100
                })

        df_chargers = pd.DataFrame(charger_details)
        df_chargers.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_05_chargers.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 5: export_05_chargers.csv created")
    except Exception as e:
        csv_errors.append(('Export 5', str(e)))
        print(f"  Export 5: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 6: SPOT OCCUPANCY WITH POWER - per interval and spot
    # -------------------------------------------------------------------------
    try:
        spot_occupancy = []
        for t in range(TIME_INTERVALS):
            row = {
                'Interval': t,
                'Time': time_labels[t],
                'Hour': t // 4,
                'Is_Night': 1 if is_night_interval(t) else 0
            }
            for s in range(total_spots_val):
                occupied_by = None
                spot_power = 0
                truck_type = None
                for slot_data in active_slots:
                    if at_spot[slot_data['slot'], s, t].X > 0.5:
                        occupied_by = slot_data['slot']
                        spot_power = slot_data['power'][t]
                        truck_type = slot_data['type']
                        break
                row[f'Spot_{s}_Truck_Slot'] = occupied_by
                row[f'Spot_{s}_Truck_Type'] = truck_type
                row[f'Spot_{s}_Power_kW'] = spot_power
                row[f'Spot_{s}_Occupied'] = 1 if occupied_by is not None else 0
            # Aggregated values
            row['Number_of_Spots_Occupied'] = sum(1 for s in range(total_spots_val) if row.get(f'Spot_{s}_Occupied', 0) == 1)
            row['Total_Power_kW'] = sum(row.get(f'Spot_{s}_Power_kW', 0) for s in range(total_spots_val))
            spot_occupancy.append(row)
        df_spots = pd.DataFrame(spot_occupancy)
        df_spots.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_06_spot_occupancy.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 6: export_06_spot_occupancy.csv created")
    except Exception as e:
        csv_errors.append(('Export 6', str(e)))
        print(f"  Export 6: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 7: FLEET - full fleet overview with all truck types
    # -------------------------------------------------------------------------
    try:
        fleet_details = []
        for t in TRUCK_TYPES:
            count = truck_counts.get(t, 0)
            is_etruck = t in ETRUCK_TYPES

            # Calculate the values per truck type
            if is_etruck and count > 0:
                # Find all slots of this type
                type_slots = [s for s in active_slots if s['type'] == t]
                avg_energy_charged = np.mean([sum(s['power']) * INTERVAL_HOURS for s in type_slots]) if type_slots else 0
                avg_charging_time = np.mean([sum(1 for p in s['power'] if p > 0.1) * INTERVAL_HOURS for s in type_slots]) if type_slots else 0
                total_distance = sum(sum(routes[j]['distance_total'] for j in s['tours']) for s in type_slots)
            else:
                avg_energy_charged = 0
                avg_charging_time = 0
                total_distance = sum(routes[i]['distance_total'] for i in range(n) if w[i, t].X > 0.5) if count > 0 else 0

            fleet_details.append({
                'Truck_Type': t,
                'Count': count,
                'Is_E_Truck': 1 if is_etruck else 0,
                'Is_Diesel': 1 if t == 'Diesel' else 0,
                # Vehicle data
                'Battery_kWh': truck_data[t].get('soc_max_kWh', 0),
                'Max_Charging_Power_kW': truck_data[t].get('max_power', 0),
                'Consumption_kWh_100km': truck_data[t].get('avg_energy_kWh_per_100km', 0),
                'Consumption_Diesel_l_100km': truck_data[t].get('avg_diesel_per_100km', 0),
                # Cost per truck
                'CAPEX_per_Truck_EUR_Year': truck_data[t].get('capex_yearly', 0),
                'OPEX_per_Truck_EUR_Year': truck_data[t].get('opex_yearly', 0),
                'Vehicle_Tax_per_Truck_EUR_Year': truck_data[t].get('vehicle_tax_yearly', 0),
                'GHG_Quota_Credit_per_Truck_EUR_Year': truck_data[t].get('ghg_credit_yearly', 0),
                'Fixed_Cost_Net_per_Truck_EUR_Year': fix_costs.get(t, 0),
                # Total cost
                'Fixed_Cost_Total_EUR_Year': fix_costs.get(t, 0) * count,
                # Operating data (only for types in use)
                'Average_Energy_per_Truck_kWh_Day': avg_energy_charged if is_etruck else 0,
                'Average_Charging_Time_per_Truck_Hours': avg_charging_time if is_etruck else 0,
                'Distance_Total_km_Day': total_distance,
                'Distance_Total_km_Year': total_distance * OPERATING_DAYS
            })

        df_fleet = pd.DataFrame(fleet_details)
        df_fleet.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_07_fleet.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 7: export_07_fleet.csv created")
    except Exception as e:
        csv_errors.append(('Export 7', str(e)))
        print(f"  Export 7: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 8: STORAGE ANALYSIS - detailed storage time series
    # -------------------------------------------------------------------------
    try:
        storage_ts = []
        for t in range(TIME_INTERVALS):
            storage_ts.append({
                'Interval': t,
                'Time': time_labels[t],
                'Hour': t // 4,
                'Is_Night': 1 if is_night_interval(t) else 0,
                # SOC
                'Storage_SOC_kWh': storage_soc_profile[t],
                'Storage_SOC_Percent': storage_soc_profile[t] / (storage_capacity_value * STORAGE_DOD) * 100 if storage_capacity_value > 0 else 0,
                'Storage_SOC_Change_kWh': storage_soc_profile[t] - storage_soc_profile[t-1] if t > 0 else 0,
                # Charge/discharge
                'Storage_Charge_kW': storage_charge_profile[t],
                'Storage_Discharge_kW': storage_discharge_profile[t],
                'Storage_Net_kW': storage_charge_profile[t] - storage_discharge_profile[t],
                'Storage_Mode': 'Charge' if storage_charge_profile[t] > 0.1 else ('Discharge' if storage_discharge_profile[t] > 0.1 else 'Idle'),
                # Grid load
                'Charging_Load_E_Trucks_kW': grid_profile[t],
                'Grid_Import_kW': grid_import_profile[t],
                'Peak_Shaving_kW': grid_profile[t] - grid_import_profile[t],
                'Peak_Shaving_Percent': (grid_profile[t] - grid_import_profile[t]) / grid_profile[t] * 100 if grid_profile[t] > 0 else 0,
                # Grid utilization
                'Grid_Utilization_Percent': grid_import_profile[t] / grid_max_power_value * 100 if grid_max_power_value > 0 else 0,
                'Grid_Headroom_kW': grid_max_power_value - grid_import_profile[t],
                # Cumulative energy
                'Energy_Charged_Cumulative_kWh': sum(storage_charge_profile[:t+1]) * INTERVAL_HOURS,
                'Energy_Discharged_Cumulative_kWh': sum(storage_discharge_profile[:t+1]) * INTERVAL_HOURS,
            })
        df_storage = pd.DataFrame(storage_ts)
        df_storage.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_08_storage_analysis.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 8: export_08_storage_analysis.csv created")
    except Exception as e:
        csv_errors.append(('Export 8', str(e)))
        print(f"  Export 8: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 9: COST BREAKDOWN - detailed by category
    # -------------------------------------------------------------------------
    try:
        costs = []

        # Electric truck cost in detail - consistent with the objective function
        for slot_data in active_slots:
            et = slot_data['type']
            # Electricity cost from var_costs of the tours in this slot (consistent with the objective function)
            electricity_cost_slot = sum(var_costs[t][et] for t in slot_data['tours'])
            costs.append({
                'Category': 'E-Truck',
                'Subcategory': 'CAPEX',
                'Detail': f'Slot {slot_data["slot"]} ({et})',
                'Amount_EUR_Year': truck_data[et]['capex_yearly'],
                'Share_Percent': truck_data[et]['capex_yearly'] / model.objVal * 100 if model.objVal > 0 else 0
            })
            costs.append({
                'Category': 'E-Truck',
                'Subcategory': 'OPEX',
                'Detail': f'Slot {slot_data["slot"]} ({et})',
                'Amount_EUR_Year': truck_data[et]['opex_yearly'],
                'Share_Percent': truck_data[et]['opex_yearly'] / model.objVal * 100 if model.objVal > 0 else 0
            })
            ghg_credit = truck_data[et].get('ghg_credit_yearly', 0)
            if ghg_credit > 0:
                costs.append({
                    'Category': 'E-Truck',
                    'Subcategory': 'GHG quota credit (revenue)',
                    'Detail': f'Slot {slot_data["slot"]} ({et})',
                    'Amount_EUR_Year': -ghg_credit,
                    'Share_Percent': -ghg_credit / model.objVal * 100 if model.objVal > 0 else 0
                })
            costs.append({
                'Category': 'E-Truck',
                'Subcategory': 'Electricity cost (energy price)',
                'Detail': f'Slot {slot_data["slot"]} ({et})',
                'Amount_EUR_Year': electricity_cost_slot,
                'Share_Percent': electricity_cost_slot / model.objVal * 100 if model.objVal > 0 else 0
            })

        # Diesel cost
        if truck_counts.get('Diesel', 0) > 0:
            diesel_count = truck_counts['Diesel']
            costs.append({
                'Category': 'Diesel',
                'Subcategory': 'CAPEX',
                'Detail': f'{diesel_count}x diesel truck',
                'Amount_EUR_Year': diesel_count * truck_data['Diesel']['capex_yearly'],
                'Share_Percent': diesel_count * truck_data['Diesel']['capex_yearly'] / model.objVal * 100 if model.objVal > 0 else 0
            })
            costs.append({
                'Category': 'Diesel',
                'Subcategory': 'OPEX',
                'Detail': f'{diesel_count}x diesel truck',
                'Amount_EUR_Year': diesel_count * truck_data['Diesel']['opex_yearly'],
                'Share_Percent': diesel_count * truck_data['Diesel']['opex_yearly'] / model.objVal * 100 if model.objVal > 0 else 0
            })
            costs.append({
                'Category': 'Diesel',
                'Subcategory': 'Vehicle tax',
                'Detail': f'{diesel_count}x diesel truck',
                'Amount_EUR_Year': diesel_count * truck_data['Diesel']['vehicle_tax_yearly'],
                'Share_Percent': diesel_count * truck_data['Diesel']['vehicle_tax_yearly'] / model.objVal * 100 if model.objVal > 0 else 0
            })
            # Fuel cost
            costs.append({
                'Category': 'Diesel',
                'Subcategory': 'Fuel',
                'Detail': 'Fuel cost of the diesel tours',
                'Amount_EUR_Year': DIESEL_FUEL_OPTIMIZED,
                'Share_Percent': DIESEL_FUEL_OPTIMIZED / model.objVal * 100 if model.objVal > 0 else 0
            })
            # Toll cost
            costs.append({
                'Category': 'Diesel',
                'Subcategory': 'Toll',
                'Detail': 'Toll cost of the diesel tours',
                'Amount_EUR_Year': DIESEL_TOLL_OPTIMIZED,
                'Share_Percent': DIESEL_TOLL_OPTIMIZED / model.objVal * 100 if model.objVal > 0 else 0
            })

        # Charger cost
        for ct in CHARGER_TYPES:
            cnt = int(z[ct].X)
            if cnt > 0:
                costs.append({
                    'Category': 'Infrastructure',
                    'Subcategory': 'Charger CAPEX',
                    'Detail': f'{cnt}x {ct}',
                    'Amount_EUR_Year': cnt * charger_data[ct]['capex_yearly'],
                    'Share_Percent': cnt * charger_data[ct]['capex_yearly'] / model.objVal * 100 if model.objVal > 0 else 0
                })
                costs.append({
                    'Category': 'Infrastructure',
                    'Subcategory': 'Charger OPEX',
                    'Detail': f'{cnt}x {ct}',
                    'Amount_EUR_Year': cnt * charger_data[ct]['opex_yearly'],
                    'Share_Percent': cnt * charger_data[ct]['opex_yearly'] / model.objVal * 100 if model.objVal > 0 else 0
                })

        # Electricity cost
        costs.append({
            'Category': 'Electricity',
            'Subcategory': 'Base fee',
            'Detail': 'Annual connection cost',
            'Amount_EUR_Year': ELECTRICITY_BASE_FEE,
            'Share_Percent': ELECTRICITY_BASE_FEE / model.objVal * 100 if model.objVal > 0 else 0
        })
        costs.append({
            'Category': 'Electricity',
            'Subcategory': 'Demand charge',
            'Detail': f'Peak {peak_grid_import_value:.2f} kW x {ELECTRICITY_DEMAND_CHARGE} EUR/kW',
            'Amount_EUR_Year': peak_cost_final,
            'Share_Percent': peak_cost_final / model.objVal * 100 if model.objVal > 0 else 0
        })

        # Storage cost
        if storage_total > 0:
            costs.append({
                'Category': 'Storage',
                'Subcategory': 'CAPEX power',
                'Detail': f'{storage_power_value:.2f} kW x {STORAGE_CAPEX_POWER} EUR/kW',
                'Amount_EUR_Year': STORAGE_CAPEX_POWER * storage_power_value,
                'Share_Percent': STORAGE_CAPEX_POWER * storage_power_value / model.objVal * 100 if model.objVal > 0 else 0
            })
            costs.append({
                'Category': 'Storage',
                'Subcategory': 'CAPEX capacity',
                'Detail': f'{storage_capacity_value:.2f} kWh x {STORAGE_CAPEX_CAPACITY} EUR/kWh',
                'Amount_EUR_Year': STORAGE_CAPEX_CAPACITY * storage_capacity_value,
                'Share_Percent': STORAGE_CAPEX_CAPACITY * storage_capacity_value / model.objVal * 100 if model.objVal > 0 else 0
            })
            costs.append({
                'Category': 'Storage',
                'Subcategory': 'OPEX',
                'Detail': f'{STORAGE_OPEX_RATE*100:.2f}% of CAPEX',
                'Amount_EUR_Year': storage_opex,
                'Share_Percent': storage_opex / model.objVal * 100 if model.objVal > 0 else 0
            })

        # Grid upgrade
        if grid_upgrade_active:
            costs.append({
                'Category': 'Grid',
                'Subcategory': 'Upgrade',
                'Detail': f'+{GRID_UPGRADE_POWER:.2f} kW grid connection',
                'Amount_EUR_Year': GRID_UPGRADE_COST,
                'Share_Percent': GRID_UPGRADE_COST / model.objVal * 100 if model.objVal > 0 else 0
            })

        df_costs = pd.DataFrame(costs)
        df_costs.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_09_cost_breakdown.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 9: export_09_cost_breakdown.csv created")
    except Exception as e:
        csv_errors.append(('Export 9', str(e)))
        print(f"  Export 9: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 10: ALL INPUT PARAMETERS
    # -------------------------------------------------------------------------
    try:
        params = []
        # Time parameters
        params.append({'Category': 'Time', 'Parameter': 'OPERATING_DAYS', 'Value': OPERATING_DAYS, 'Unit': 'days/year', 'Description': 'Number of working days per year'})
        params.append({'Category': 'Time', 'Parameter': 'TIME_INTERVALS', 'Value': TIME_INTERVALS, 'Unit': 'intervals', 'Description': 'Number of 15-minute intervals per day'})
        params.append({'Category': 'Time', 'Parameter': 'INTERVAL_HOURS', 'Value': INTERVAL_HOURS, 'Unit': 'hours', 'Description': 'Length of one interval'})
        params.append({'Category': 'Time', 'Parameter': 'NIGHT_START', 'Value': NIGHT_START, 'Unit': 'interval', 'Description': 'Start of the night (no staff)'})
        params.append({'Category': 'Time', 'Parameter': 'NIGHT_END', 'Value': NIGHT_END, 'Unit': 'interval', 'Description': 'End of the night'})
        # Electricity cost
        params.append({'Category': 'Electricity', 'Parameter': 'ELECTRICITY_ENERGY_PRICE', 'Value': ELECTRICITY_ENERGY_PRICE, 'Unit': 'EUR/kWh', 'Description': 'Price per kWh'})
        params.append({'Category': 'Electricity', 'Parameter': 'ELECTRICITY_DEMAND_CHARGE', 'Value': ELECTRICITY_DEMAND_CHARGE, 'Unit': 'EUR/kW/year', 'Description': 'Price per kW of peak load'})
        params.append({'Category': 'Electricity', 'Parameter': 'ELECTRICITY_BASE_FEE', 'Value': ELECTRICITY_BASE_FEE, 'Unit': 'EUR/year', 'Description': 'Fixed connection cost'})
        # Diesel
        params.append({'Category': 'Diesel', 'Parameter': 'DIESEL_PRICE', 'Value': DIESEL_PRICE, 'Unit': 'EUR/liter', 'Description': 'Diesel price'})
        params.append({'Category': 'Diesel', 'Parameter': 'TOLL_RATE', 'Value': TOLL_RATE, 'Unit': 'EUR/km', 'Description': 'Toll cost per km'})
        # Grid
        params.append({'Category': 'Grid', 'Parameter': 'GRID_MAX_POWER_BASE', 'Value': GRID_MAX_POWER_BASE, 'Unit': 'kW', 'Description': 'Base grid connection power'})
        params.append({'Category': 'Grid', 'Parameter': 'GRID_UPGRADE_POWER', 'Value': GRID_UPGRADE_POWER, 'Unit': 'kW', 'Description': 'Additional power with the grid upgrade'})
        params.append({'Category': 'Grid', 'Parameter': 'GRID_UPGRADE_COST', 'Value': GRID_UPGRADE_COST, 'Unit': 'EUR/year', 'Description': 'Cost of the grid upgrade'})
        # Storage
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_CAPEX_POWER', 'Value': STORAGE_CAPEX_POWER, 'Unit': 'EUR/kW/year', 'Description': 'CAPEX per kW of storage power'})
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_CAPEX_CAPACITY', 'Value': STORAGE_CAPEX_CAPACITY, 'Unit': 'EUR/kWh/year', 'Description': 'CAPEX per kWh of capacity'})
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_OPEX_RATE', 'Value': STORAGE_OPEX_RATE, 'Unit': 'fraction', 'Description': 'OPEX as a share of CAPEX'})
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_EFFICIENCY', 'Value': STORAGE_EFFICIENCY, 'Unit': 'fraction', 'Description': 'Round-trip efficiency'})
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_DOD', 'Value': STORAGE_DOD, 'Unit': 'fraction', 'Description': 'Max. depth of discharge (DoD)'})
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_MAX_POWER', 'Value': STORAGE_MAX_POWER, 'Unit': 'kW', 'Description': 'Max. installable storage power'})
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_MAX_CAPACITY', 'Value': STORAGE_MAX_CAPACITY, 'Unit': 'kWh', 'Description': 'Max. installable capacity'})
        # CO2
        params.append({'Category': 'CO2', 'Parameter': 'CO2_DIESEL_PER_LITER', 'Value': CO2_DIESEL_PER_LITER, 'Unit': 'kg/liter', 'Description': 'CO2 emissions per liter of diesel'})
        params.append({'Category': 'CO2', 'Parameter': 'CO2_ELECTRICITY_PER_KWH', 'Value': CO2_ELECTRICITY_PER_KWH, 'Unit': 'kg/kWh', 'Description': 'CO2 emissions per kWh of electricity'})
        # Limits
        params.append({'Category': 'Limits', 'Parameter': 'MAX_CHARGERS', 'Value': MAX_CHARGERS, 'Unit': 'units', 'Description': 'Max. number of chargers'})
        params.append({'Category': 'Limits', 'Parameter': 'MAX_ETRUCKS', 'Value': MAX_ETRUCKS, 'Unit': 'units', 'Description': 'Max. number of electric truck slots'})
        params.append({'Category': 'Limits', 'Parameter': 'BIG_M', 'Value': BIG_M, 'Unit': '-', 'Description': 'Big-M constant for linearization'})

        df_params = pd.DataFrame(params)
        df_params.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_10_parameters.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 10: export_10_parameters.csv created")
    except Exception as e:
        csv_errors.append(('Export 10', str(e)))
        print(f"  Export 10: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 11: HOURLY AGGREGATION
    # -------------------------------------------------------------------------
    try:
        hourly_data = []
        for h in range(24):
            start_t = h * 4
            end_t = start_t + 4
            hourly_data.append({
                'Hour': h,
                'Time_From': f'{h:02d}:00',
                'Time_To': f'{(h+1) % 24:02d}:00',
                'Is_Night': 1 if h >= 18 or h < 6 else 0,
                # Grid load
                'Charging_Load_Average_kW': np.mean(grid_profile[start_t:end_t]),
                'Charging_Load_Max_kW': max(grid_profile[start_t:end_t]),
                'Charging_Load_Min_kW': min(grid_profile[start_t:end_t]),
                'Grid_Import_Average_kW': np.mean(grid_import_profile[start_t:end_t]),
                'Grid_Import_Max_kW': max(grid_import_profile[start_t:end_t]),
                # Storage
                'Storage_SOC_Average_kWh': np.mean(storage_soc_profile[start_t:end_t]),
                'Storage_Charge_Total_kW': sum(storage_charge_profile[start_t:end_t]),
                'Storage_Discharge_Total_kW': sum(storage_discharge_profile[start_t:end_t]),
                # Energy
                'Energy_Charged_kWh': sum(grid_profile[start_t:end_t]) * INTERVAL_HOURS,
                # Truck activity
                'Number_of_Trucks_Charging_Average': np.mean([sum(1 for s in active_slots if s['power'][t] > 0.1) for t in range(start_t, end_t)]),
                'Number_of_Trucks_On_Tour_Average': np.mean([sum(1 for s in active_slots if on_any_tour[s['slot'], t].X > 0.5) for t in range(start_t, end_t)])
            })
        df_hourly = pd.DataFrame(hourly_data)
        df_hourly.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_11_hourly_aggregation.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 11: export_11_hourly_aggregation.csv created")
    except Exception as e:
        csv_errors.append(('Export 11', str(e)))
        print(f"  Export 11: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 12: TOUR CHAINS - which tours are driven by the same truck
    # -------------------------------------------------------------------------
    try:
        chaining = []
        for slot_data in active_slots:
            tours = slot_data['tours']
            for idx, tour_id in enumerate(tours):
                chaining.append({
                    'E_Truck_Slot': slot_data['slot'],
                    'E_Truck_Type': slot_data['type'],
                    'Position_In_Chain': idx + 1,
                    'Tour_ID': tour_id,
                    'Tour_Name': routes[tour_id]['route_id'],
                    'Start_Time': routes[tour_id]['starttime'],
                    'End_Time': routes[tour_id]['endtime'],
                    'Distance_km': routes[tour_id]['distance_total'],
                    'Energy_kWh': energy_consumption[tour_id][slot_data['type']],
                    'Predecessor_Tour': tours[idx-1] if idx > 0 else None,
                    'Successor_Tour': tours[idx+1] if idx < len(tours)-1 else None,
                    'Break_Before_Tour_Min': (routes[tour_id]['start_interval'] - routes[tours[idx-1]]['end_interval']) * 15 if idx > 0 else None
                })
        df_chaining = pd.DataFrame(chaining)
        df_chaining.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_12_tour_chains.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 12: export_12_tour_chains.csv created")
    except Exception as e:
        csv_errors.append(('Export 12', str(e)))
        print(f"  Export 12: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 13: COMPARISON OF THE DIESEL-ONLY FLEET AND THE OPTIMIZED MIXED FLEET
    # -------------------------------------------------------------------------
    # Note: the optimized fleet can contain both electric and diesel trucks.
    # This export compares:
    #   - Diesel-only fleet (20 trucks without tour chaining)
    #   - Optimized mixed fleet (e.g. 6 electric + 8 diesel trucks with tour chaining)
    # -------------------------------------------------------------------------
    try:
        # ================================================================
        # DIESEL-ONLY FLEET (baseline without optimization)
        # ================================================================
        # Assumption: 1 truck per tour (no chaining) = n trucks
        diesel_fix_total = n * fix_costs['Diesel']
        diesel_var_total = sum(var_costs[i]['Diesel'] for i in range(n))
        diesel_co2_total = sum(routes[i]['distance_total'] for i in range(n)) * OPERATING_DAYS / 100 * truck_data['Diesel']['avg_diesel_per_100km'] * CO2_DIESEL_PER_LITER / 1000

        # ================================================================
        # OPTIMIZED MIXED FLEET (result of the Gurobi optimization)
        # ================================================================
        # Number of vehicles from truck_counts (consistent with the objective function)
        num_etrucks_csv13 = sum(truck_counts.get(et, 0) for et in ETRUCK_TYPES)
        num_diesel_csv13 = truck_counts.get('Diesel', 0)
        num_trucks_opt_csv13 = num_etrucks_csv13 + num_diesel_csv13

        # Fixed cost of the optimized fleet
        opt_fix_etruck = sum(fix_costs[et] * truck_counts.get(et, 0) for et in ETRUCK_TYPES)
        opt_fix_diesel = fix_costs['Diesel'] * num_diesel_csv13
        opt_fix_total = opt_fix_etruck + opt_fix_diesel

        # Variable cost of the optimized fleet
        opt_var_etruck = sum(var_costs[i][et] * w[i, et].X for i in range(n) for et in ETRUCK_TYPES)
        opt_var_diesel = sum(var_costs[i]['Diesel'] * w[i, 'Diesel'].X for i in range(n))
        opt_var_total = opt_var_etruck + opt_var_diesel

        # Infrastructure cost
        opt_infra = charger_total + storage_total + (GRID_UPGRADE_COST if grid_upgrade_active else 0)
        opt_electricity_peak = peak_cost_final + ELECTRICITY_BASE_FEE

        # CO2 of the optimized fleet (electric and diesel trucks in the mix)
        opt_co2_etruck = sum(sum(s['power']) * INTERVAL_HOURS for s in active_slots) * OPERATING_DAYS * CO2_ELECTRICITY_PER_KWH / 1000
        # Calculate the diesel kilometers in the optimized fleet
        opt_diesel_km_day = sum(routes[i]['distance_total'] * w[i, 'Diesel'].X for i in range(n))
        opt_co2_diesel = opt_diesel_km_day * OPERATING_DAYS / 100 * truck_data['Diesel']['avg_diesel_per_100km'] * CO2_DIESEL_PER_LITER / 1000
        opt_co2_total = opt_co2_etruck + opt_co2_diesel

        comparison = [
            {'Metric': 'Number_of_Trucks_Total', 'Diesel_Only_Fleet': n, 'Optimized_Mixed_Fleet': num_trucks_opt_csv13, 'Difference': n - num_trucks_opt_csv13, 'Unit': 'units'},
            {'Metric': 'Number_of_E_Trucks', 'Diesel_Only_Fleet': 0, 'Optimized_Mixed_Fleet': num_etrucks_csv13, 'Difference': -num_etrucks_csv13, 'Unit': 'units'},
            {'Metric': 'Number_of_Diesel_Trucks', 'Diesel_Only_Fleet': n, 'Optimized_Mixed_Fleet': num_diesel_csv13, 'Difference': n - num_diesel_csv13, 'Unit': 'units'},
            {'Metric': 'Fixed_Cost_Trucks', 'Diesel_Only_Fleet': diesel_fix_total, 'Optimized_Mixed_Fleet': opt_fix_total, 'Difference': diesel_fix_total - opt_fix_total, 'Unit': 'EUR/year'},
            {'Metric': 'Variable_Cost', 'Diesel_Only_Fleet': diesel_var_total, 'Optimized_Mixed_Fleet': opt_var_total, 'Difference': diesel_var_total - opt_var_total, 'Unit': 'EUR/year'},
            {'Metric': 'Infrastructure_Cost', 'Diesel_Only_Fleet': 0, 'Optimized_Mixed_Fleet': opt_infra, 'Difference': -opt_infra, 'Unit': 'EUR/year'},
            {'Metric': 'Electricity_Demand_Charge_and_Base_Fee', 'Diesel_Only_Fleet': 0, 'Optimized_Mixed_Fleet': opt_electricity_peak, 'Difference': -opt_electricity_peak, 'Unit': 'EUR/year'},
            {'Metric': 'Total_Cost', 'Diesel_Only_Fleet': diesel_fix_total + diesel_var_total, 'Optimized_Mixed_Fleet': model.objVal, 'Difference': diesel_fix_total + diesel_var_total - model.objVal, 'Unit': 'EUR/year'},
            {'Metric': 'CO2_Emissions_Total', 'Diesel_Only_Fleet': diesel_co2_total, 'Optimized_Mixed_Fleet': opt_co2_total, 'Difference': diesel_co2_total - opt_co2_total, 'Unit': 't/year'},
            {'Metric': 'CO2_from_E_Trucks', 'Diesel_Only_Fleet': 0, 'Optimized_Mixed_Fleet': opt_co2_etruck, 'Difference': -opt_co2_etruck, 'Unit': 't/year'},
            {'Metric': 'CO2_from_Diesel_Trucks', 'Diesel_Only_Fleet': diesel_co2_total, 'Optimized_Mixed_Fleet': opt_co2_diesel, 'Difference': diesel_co2_total - opt_co2_diesel, 'Unit': 't/year'},
            {'Metric': 'CO2_Reduction_Percent', 'Diesel_Only_Fleet': 0, 'Optimized_Mixed_Fleet': (diesel_co2_total - opt_co2_total) / diesel_co2_total * 100 if diesel_co2_total > 0 else 0, 'Difference': 0, 'Unit': '%'},
        ]
        df_comparison = pd.DataFrame(comparison)
        df_comparison.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_13_diesel_vs_electric.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 13: export_13_diesel_vs_electric.csv created")
    except Exception as e:
        csv_errors.append(('Export 13', str(e)))
        print(f"  Export 13: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 14: FEASIBILITY MATRIX - which electric truck can drive which tour
    # -------------------------------------------------------------------------
    try:
        feasibility = []
        for i in range(n):
            row = {
                'Tour_ID': i,
                'Tour_Name': routes[i]['route_id'],
                'Distance_km': routes[i]['distance_total']
            }
            for et in ETRUCK_TYPES:
                row[f'Feasible_{et}'] = 1 if route_feasible_etruck[i].get(et, False) else 0
                row[f'Energy_{et}_kWh'] = energy_consumption[i].get(et, 0)
                row[f'Battery_{et}_kWh'] = truck_data[et]['soc_max_kWh']
                row[f'Utilization_{et}_Percent'] = energy_consumption[i].get(et, 0) / truck_data[et]['soc_max_kWh'] * 100 if truck_data[et]['soc_max_kWh'] > 0 else 0
            feasibility.append(row)
        df_feasibility = pd.DataFrame(feasibility)
        df_feasibility.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_14_feasibility_matrix.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 14: export_14_feasibility_matrix.csv created")
    except Exception as e:
        csv_errors.append(('Export 14', str(e)))
        print(f"  Export 14: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 15: ENERGY BALANCE PER ELECTRIC TRUCK - detailed per interval
    # -------------------------------------------------------------------------
    try:
        energy_balance = []
        for slot_data in active_slots:
            slot_id = slot_data['slot']
            et = slot_data['type']
            for t in range(TIME_INTERVALS):
                energy_balance.append({
                    'E_Truck_Slot': slot_id,
                    'E_Truck_Type': et,
                    'Interval': t,
                    'Time': time_labels[t],
                    'SOC_kWh': slot_data['soc'][t],
                    'SOC_Percent': slot_data['soc'][t] / slot_data['cap'] * 100 if slot_data['cap'] > 0 else 0,
                    'Charging_Power_kW': slot_data['power'][t],
                    'Energy_Charged_kWh': slot_data['power'][t] * INTERVAL_HOURS,
                    'At_Depot': 1 if at_depot[slot_id, t].X > 0.5 else 0,
                    'On_Tour': 1 if on_any_tour[slot_id, t].X > 0.5 else 0,
                    'Charging': 1 if slot_data['power'][t] > 0.1 else 0
                })
        df_energy_balance = pd.DataFrame(energy_balance)
        df_energy_balance.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_15_energy_balance_per_truck.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 15: export_15_energy_balance_per_truck.csv created")
    except Exception as e:
        csv_errors.append(('Export 15', str(e)))
        print(f"  Export 15: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 16: CO2 ANALYSIS
    # -------------------------------------------------------------------------
    # Note: the optimized fleet can contain both electric and diesel trucks.
    # This export lists every CO2 source separately.
    # -------------------------------------------------------------------------
    try:
        co2_analysis = []

        # ================================================================
        # DIESEL-ONLY FLEET (baseline)
        # ================================================================
        diesel_liters_day = sum(routes[i]['distance_total'] for i in range(n)) / 100 * truck_data['Diesel']['avg_diesel_per_100km']
        co2_analysis.append({
            'Scenario': 'Diesel_Only_Fleet',
            'Component': 'Diesel_Consumption',
            'Energy_Source': 'Diesel',
            'Consumption_per_Day': diesel_liters_day,
            'Consumption_Unit': 'liters',
            'Consumption_per_Year': diesel_liters_day * OPERATING_DAYS,
            'CO2_Factor': CO2_DIESEL_PER_LITER,
            'CO2_Factor_Unit': 'kg/liter',
            'CO2_per_Day_kg': diesel_liters_day * CO2_DIESEL_PER_LITER,
            'CO2_per_Year_kg': diesel_liters_day * OPERATING_DAYS * CO2_DIESEL_PER_LITER,
            'CO2_per_Year_t': diesel_liters_day * OPERATING_DAYS * CO2_DIESEL_PER_LITER / 1000
        })

        # ================================================================
        # OPTIMIZED MIXED FLEET - share of the electric trucks (electricity)
        # ================================================================
        etruck_kwh_day = sum(grid_profile) * INTERVAL_HOURS
        co2_etruck_day = etruck_kwh_day * CO2_ELECTRICITY_PER_KWH
        co2_etruck_year = co2_etruck_day * OPERATING_DAYS
        co2_analysis.append({
            'Scenario': 'Optimized_Mixed_Fleet',
            'Component': 'E_Truck_Electricity_Consumption',
            'Energy_Source': 'Electricity',
            'Consumption_per_Day': etruck_kwh_day,
            'Consumption_Unit': 'kWh',
            'Consumption_per_Year': etruck_kwh_day * OPERATING_DAYS,
            'CO2_Factor': CO2_ELECTRICITY_PER_KWH,
            'CO2_Factor_Unit': 'kg/kWh',
            'CO2_per_Day_kg': co2_etruck_day,
            'CO2_per_Year_kg': co2_etruck_year,
            'CO2_per_Year_t': co2_etruck_year / 1000
        })

        # ================================================================
        # OPTIMIZED MIXED FLEET - share of the diesel trucks (if there are any in the mix)
        # ================================================================
        # Calculate the kilometers that diesel trucks still drive in the optimized fleet
        opt_diesel_km_day_csv22 = sum(routes[i]['distance_total'] * w[i, 'Diesel'].X for i in range(n))
        opt_diesel_liters_day = opt_diesel_km_day_csv22 / 100 * truck_data['Diesel']['avg_diesel_per_100km']
        co2_diesel_opt_day = opt_diesel_liters_day * CO2_DIESEL_PER_LITER
        co2_diesel_opt_year = co2_diesel_opt_day * OPERATING_DAYS

        co2_analysis.append({
            'Scenario': 'Optimized_Mixed_Fleet',
            'Component': 'Diesel_Truck_Consumption',
            'Energy_Source': 'Diesel',
            'Consumption_per_Day': opt_diesel_liters_day,
            'Consumption_Unit': 'liters',
            'Consumption_per_Year': opt_diesel_liters_day * OPERATING_DAYS,
            'CO2_Factor': CO2_DIESEL_PER_LITER,
            'CO2_Factor_Unit': 'kg/liter',
            'CO2_per_Day_kg': co2_diesel_opt_day,
            'CO2_per_Year_kg': co2_diesel_opt_year,
            'CO2_per_Year_t': co2_diesel_opt_year / 1000
        })

        # ================================================================
        # OPTIMIZED MIXED FLEET - total
        # ================================================================
        co2_opt_total_day = co2_etruck_day + co2_diesel_opt_day
        co2_opt_total_year = co2_opt_total_day * OPERATING_DAYS
        co2_analysis.append({
            'Scenario': 'Optimized_Mixed_Fleet',
            'Component': 'TOTAL',
            'Energy_Source': 'Mix',
            'Consumption_per_Day': 0,
            'Consumption_Unit': '-',
            'Consumption_per_Year': 0,
            'CO2_Factor': 0,
            'CO2_Factor_Unit': '-',
            'CO2_per_Day_kg': co2_opt_total_day,
            'CO2_per_Year_kg': co2_opt_total_year,
            'CO2_per_Year_t': co2_opt_total_year / 1000
        })

        # ================================================================
        # SAVINGS (diesel-only fleet vs. optimized mixed fleet)
        # ================================================================
        co2_diesel_baseline_day = diesel_liters_day * CO2_DIESEL_PER_LITER
        co2_savings_day = co2_diesel_baseline_day - co2_opt_total_day
        co2_savings_year = co2_savings_day * OPERATING_DAYS
        co2_savings_percent = co2_savings_year / (co2_diesel_baseline_day * OPERATING_DAYS) * 100 if co2_diesel_baseline_day > 0 else 0

        co2_analysis.append({
            'Scenario': 'Savings',
            'Component': 'CO2_Reduction',
            'Energy_Source': '-',
            'Consumption_per_Day': 0,
            'Consumption_Unit': '-',
            'Consumption_per_Year': 0,
            'CO2_Factor': 0,
            'CO2_Factor_Unit': '-',
            'CO2_per_Day_kg': co2_savings_day,
            'CO2_per_Year_kg': co2_savings_year,
            'CO2_per_Year_t': co2_savings_year / 1000
        })

        # Additional row with the percentage
        co2_analysis.append({
            'Scenario': 'Savings',
            'Component': 'Reduction_Percent',
            'Energy_Source': '-',
            'Consumption_per_Day': 0,
            'Consumption_Unit': '-',
            'Consumption_per_Year': 0,
            'CO2_Factor': 0,
            'CO2_Factor_Unit': '-',
            'CO2_per_Day_kg': 0,
            'CO2_per_Year_kg': 0,
            'CO2_per_Year_t': co2_savings_percent  # This row holds the value in percent
        })

        df_co2 = pd.DataFrame(co2_analysis)
        df_co2.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_16_co2_analysis.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 16: export_16_co2_analysis.csv created")
    except Exception as e:
        csv_errors.append(('Export 16', str(e)))
        print(f"  Export 16: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 17: OPTIMIZATION STATISTICS
    # -------------------------------------------------------------------------
    try:
        opt_stats = {
            'Metric': [
                'Solver', 'Status', 'Objective_Value', 'MIP_Gap', 'Number_of_Variables',
                'Number_of_Binary_Variables', 'Number_of_Constraints', 'Runtime_Seconds',
                'Number_of_Iterations', 'Number_of_Nodes'
            ],
            'Value': [
                'Gurobi', 'Optimal' if model.status == GRB.OPTIMAL else 'TimeLimit',
                model.objVal, model.MIPGap * 100,
                model.NumVars, model.NumBinVars, model.NumConstrs,
                model.Runtime, model.IterCount, model.NodeCount
            ],
            'Unit': [
                '-', '-', 'EUR/year', '%', 'units', 'units', 'units', 's', 'units', 'units'
            ]
        }
        df_opt_stats = pd.DataFrame(opt_stats)
        df_opt_stats.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_17_optimization_statistics.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 17: export_17_optimization_statistics.csv created")
    except Exception as e:
        csv_errors.append(('Export 17', str(e)))
        print(f"  Export 17: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 18: MANAGEMENT SUMMARY (executive dashboard)
    # -------------------------------------------------------------------------
    # Note: uses the CO2 values from export_16.
    # -------------------------------------------------------------------------
    try:
        # Calculate the fleet sizes
        num_etrucks_mgmt = sum(truck_counts.get(et, 0) for et in ETRUCK_TYPES)
        num_diesel_mgmt = truck_counts.get('Diesel', 0)
        num_trucks_mgmt = num_etrucks_mgmt + num_diesel_mgmt

        # CO2 savings including the diesel trucks in the mix
        # These values are calculated in export_16 and reused here
        co2_savings_mgmt = co2_savings_year / 1000  # In metric tons

        management_summary = {
            'KPI': [
                'Total cost per year',
                'Savings vs. diesel',
                'Savings in percent',
                'Total number of trucks',
                'Number of electric trucks',
                'Number of diesel trucks',
                'Number of chargers',
                'Peak grid import',
                'CO2 savings per year',
                'CO2 reduction in percent',
                'Storage payback period',
                'Average cost per tour'
            ],
            'Value': [
                f"{model.objVal:,.0f}",
                f"{(diesel_fix_total + diesel_var_total - model.objVal):,.0f}",
                f"{((diesel_fix_total + diesel_var_total - model.objVal) / (diesel_fix_total + diesel_var_total) * 100):.1f}" if (diesel_fix_total + diesel_var_total) > 0 else "0",
                f"{num_trucks_mgmt}",
                f"{num_etrucks_mgmt}",
                f"{num_diesel_mgmt}",
                f"{num_chargers_purchased}",
                f"{peak_grid_import_value:,.0f}",
                f"{co2_savings_mgmt:,.1f}",
                f"{co2_savings_percent:.1f}",
                f"{(storage_total / (peak_reduction * ELECTRICITY_DEMAND_CHARGE)):.1f}" if peak_reduction * ELECTRICITY_DEMAND_CHARGE > 0 else "n/a",
                f"{(model.objVal / n / OPERATING_DAYS):,.2f}"
            ],
            'Unit': [
                'EUR/year', 'EUR/year', '%', 'units', 'units', 'units', 'units', 'kW', 't/year', '%', 'years', 'EUR/tour'
            ],
            'Rating': [
                'Optimized',
                'Positive' if (diesel_fix_total + diesel_var_total - model.objVal) > 0 else 'Negative',
                'Good' if ((diesel_fix_total + diesel_var_total - model.objVal) / (diesel_fix_total + diesel_var_total) * 100) > 10 else 'Moderate' if (diesel_fix_total + diesel_var_total) > 0 else 'n/a',
                'Optimized',
                'Electrified',
                'Conventional' if num_diesel_mgmt > 0 else '-',
                'Optimized',
                'Below the grid limit' if peak_grid_import_value <= grid_max_power_value else 'Critical',
                'Very good' if co2_savings_mgmt > 50 else 'Good' if co2_savings_mgmt > 20 else 'Moderate',
                'Very good' if co2_savings_percent > 50 else 'Good' if co2_savings_percent > 30 else 'Moderate',
                'Good' if storage_total > 0 and (storage_total / (peak_reduction * ELECTRICITY_DEMAND_CHARGE)) < 5 else 'Long' if storage_total > 0 else 'No storage',
                'Info'
            ]
        }
        df_management = pd.DataFrame(management_summary)
        df_management.to_csv(os.path.join(CSV_EXPORTS_DIR, 'export_18_management_summary.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 18: export_18_management_summary.csv created")
    except Exception as e:
        csv_errors.append(('Export 18', str(e)))
        print(f"  Export 18: ERROR - {e}")

    print(f"\n{'='*80}")
    print("ALL CSV EXPORTS CREATED SUCCESSFULLY")
    print(f"{'='*80}")
    print("\nOverview of the exported files:")
    print("  export_01_executive_summary.csv        - all KPIs by category")
    print("  export_02_time_series.csv              - 96 intervals, all variables")
    print("  export_03_electric_truck_details.csv   - full analysis per electric truck")
    print("  export_05_chargers.csv                 - chargers and their usage")
    print("  export_06_spot_occupancy.csv           - spot occupancy + power")
    print("  export_07_fleet.csv                    - all truck types")
    print("  export_08_storage_analysis.csv         - storage in detail")
    print("  export_09_cost_breakdown.csv           - cost by category")
    print("  export_10_parameters.csv               - all input parameters")
    print("  export_11_hourly_aggregation.csv       - hourly summary")
    print("  export_12_tour_chains.csv              - tour chains per truck")
    print("  export_13_diesel_vs_electric.csv       - diesel-only fleet vs. optimized mixed fleet")
    print("  export_14_feasibility_matrix.csv       - tour feasibility per electric truck type")
    print("  export_15_energy_balance_per_truck.csv - energy per truck and interval")
    print("  export_16_co2_analysis.csv             - CO2 emissions (including the diesel trucks in the mix)")
    print("  export_17_optimization_statistics.csv  - solver statistics")
    print("  export_18_management_summary.csv       - management dashboard")

    if csv_errors:
        print(f"\n{len(csv_errors)} CSV exports with errors:")
        for exp_name, error_msg in csv_errors:
            print(f"  - {exp_name}: {error_msg}")

elif model.status == GRB.INFEASIBLE:
    print("\nModel is INFEASIBLE - there is no feasible solution")
    print("Possible reasons:")
    print("  - Too little charging capacity for the tours")
    print("  - Time windows too tight")
    print("  - Battery capacity too small")

    # Compute the IIS to find the conflicts
    print("\nComputing IIS (Irreducible Infeasible Subsystem)...")
    model.computeIIS()
    model.write("integrated_iis.ilp")
    print("IIS saved to: integrated_iis.ilp")

else:
    print(f"\nOptimization failed. Status: {model.status}")
