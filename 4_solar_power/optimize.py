"""
================================================================================
TRUCK FLEET OPTIMIZATION - INTEGRATED MIP MODEL (WITH DASHBOARDS)
================================================================================

MODEL STRUCTURE:
  1. SETS & INDICES
  2. PARAMETERS (incl. helper functions)
  3. DECISION VARIABLES
  4. CONSTRAINTS (C1, C2, ...)
  5. OBJECTIVE FUNCTION
  6. RESULTS
  7. CHARTS (dashboards) - in create_dashboards.py; comment out the call if they are not needed

OPTIMIZATION GOAL:
  Minimize the total cost (fleet + infrastructure + energy + storage + solar plant)

DECISIONS:
  - Fleet composition (diesel vs. electric truck types)
  - Tour assignment and tour chaining
  - Charging infrastructure (number and type of chargers)
  - Charging schedule (SOC, charging power, spot occupancy)
  - Battery storage (capacity, power, peak shaving)
  - Grid upgrade (optional transformer)
  - Solar plant (capacity, self-consumption, feed-in)

INPUT DATA:
  - routes.csv:          tours with start/end, distance, toll kilometers
  - diesel_trucks.csv:   cost and consumption of the diesel trucks
  - electric_trucks.csv: cost, battery and consumption of the electric trucks
  - chargers.csv:        cost and power of the chargers

SOLVER: Gurobi (MIP)
================================================================================
"""

import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os
from gurobipy import Model, GRB, quicksum

# Get the script folder (works from any working directory)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Import the export and dashboard modules
from create_csv_exports import create_csv_exports
from create_dashboards import create_dashboards

# ==============================================================================
# 1. SETS & INDICES (notation - defined when the data is loaded)
# ==============================================================================
# i, j in {0, ..., n-1}     : tours
# t in {0, ..., T-1}        : time intervals (15-minute slots)
# k in {0, ..., K-1}        : charger positions
# s in {0, ..., S-1}        : charging spots (2 per charger)
# TRUCK_TYPES               : set of all truck types {Diesel, E-Truck1, E-Truck2, ...}
# ETRUCK_TYPES              : set of electric truck types
# CHARGER_TYPES             : set of charger types

# ==============================================================================
# 2. PARAMETERS
# ==============================================================================

# --- 2.1 Time parameters ---
OPERATING_DAYS = 260        # Working days per year (Mon-Fri)
TIME_INTERVALS = 96         # 15-minute intervals per day (24 h * 4)
INTERVAL_HOURS = 0.25       # Hours per interval
INTERVAL_MINUTES = 15       # Minutes per interval

# --- 2.2 Time boundaries (interval indices) ---
NIGHT_START = 18 * 4        # 18:00 = interval 72
NIGHT_END = 6 * 4           # 06:00 = interval 24
DAY_START = 6 * 4           # 06:00 = interval 24
DAY_END = 18 * 4            # 18:00 = interval 72

# --- 2.3 Fuel and toll cost ---
DIESEL_PRICE = 1.60         # EUR/liter
TOLL_RATE = 0.34            # EUR/km (tolled distance)

# --- 2.4 Electricity cost (day/night tariff) ---
ELECTRICITY_ENERGY_PRICE_DAY = 0.25    # EUR/kWh (daytime electricity, 06:00-22:00)
ELECTRICITY_ENERGY_PRICE_NIGHT = 0.18  # EUR/kWh (night-rate electricity, 22:00-06:00)
ELECTRICITY_BASE_FEE = 1000            # EUR/year (fixed)
ELECTRICITY_DEMAND_CHARGE = 150        # EUR per kW of peak load per year

# --- 2.4.1 Night-rate time window (regular tariff) ---
NIGHT_RATE_START = 22 * 4   # 22:00 = interval 88
NIGHT_RATE_END = 6 * 4      # 06:00 = interval 24

# --- 2.5 CO2 emission factors ---
CO2_DIESEL_PER_LITER = 2.65    # kg CO2 per liter of diesel
CO2_ELECTRICITY_PER_KWH = 0.4  # kg CO2/kWh (German electricity mix)

# --- 2.6 Charging infrastructure ---
MAX_CHARGERS = 3                  # Max. number of chargers
CHARGING_SPOTS_PER_CHARGER = 2    # Spots per charger (they share its power)
MAX_TOTAL_SPOTS = MAX_CHARGERS * CHARGING_SPOTS_PER_CHARGER  # = 6

# --- 2.7 Grid connection ---
GRID_MAX_POWER_BASE = 500         # kW base connection
GRID_UPGRADE_POWER = 500          # kW upgrade
GRID_UPGRADE_COST = 10000         # EUR/year

# --- 2.8 Battery storage ---
STORAGE_CAPEX_POWER = 30          # EUR/kW/year
STORAGE_CAPEX_CAPACITY = 350      # EUR/kWh/year
STORAGE_OPEX_RATE = 0.02          # 2% OPEX
STORAGE_EFFICIENCY = 0.98         # Round-trip efficiency
STORAGE_DOD = 0.975               # Depth of discharge (97.5%)
STORAGE_MAX_POWER = 500           # kW max
STORAGE_MAX_CAPACITY = 1000       # kWh max

# --- 2.8a SOLAR PLANT (PV) ---
# Realistic values for a depot roof in Germany
PV_CAPEX_PER_KWP = 950            # EUR/kWp (incl. installation, 2024 market price)
PV_OPEX_RATE = 0.015              # 1.5% of the yearly annuity (maintenance, cleaning)
PV_LIFETIME = 25                  # Years (for the annuity)
PV_DEGRADATION = 0.005            # 0.5% power loss per year
PV_MAX_CAPACITY = 500             # kWp max (about 3,500 m² of roof)
PV_MIN_CAPACITY = 0               # kWp min (0 = optional)

# Feed-in tariff and self-consumption
PV_FEED_IN_TARIFF = 0.07         # EUR/kWh (for plants >100 kWp, 2024)
PV_SELF_CONSUMPTION_BONUS = 0.0  # EUR/kWh extra (does not apply to commercial users)

# Specific annual yield (Germany, south-facing roof, ~30° tilt)
PV_YIELD_KWH_PER_KWP = 950       # kWh/kWp/year (conservative for Germany)

# Typical normalized daily generation profile for Germany (summer/average)
# 96 intervals (15 min), normalized to a daily generation of 1.0
# Profile based on typical global irradiance data
PV_DAILY_PROFILE_NORMALIZED = [
    # 00:00-05:45 (night, no generation)
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,  # 00:00-02:00
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,  # 02:00-04:00
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,  # 04:00-06:00
    # 06:00-09:00 (morning, rise)
    0.005, 0.015, 0.025, 0.040,              # 06:00-07:00
    0.055, 0.070, 0.085, 0.095,              # 07:00-08:00
    0.105, 0.115, 0.125, 0.130,              # 08:00-09:00
    # 09:00-12:00 (late morning)
    0.140, 0.150, 0.155, 0.160,              # 09:00-10:00
    0.165, 0.170, 0.175, 0.180,              # 10:00-11:00
    0.185, 0.190, 0.192, 0.195,              # 11:00-12:00
    # 12:00-15:00 (midday, peak)
    0.195, 0.195, 0.192, 0.190,              # 12:00-13:00
    0.188, 0.185, 0.180, 0.175,              # 13:00-14:00
    0.170, 0.165, 0.160, 0.155,              # 14:00-15:00
    # 15:00-18:00 (afternoon)
    0.150, 0.145, 0.138, 0.130,              # 15:00-16:00
    0.120, 0.110, 0.100, 0.090,              # 16:00-17:00
    0.080, 0.070, 0.055, 0.040,              # 17:00-18:00
    # 18:00-21:00 (evening, decline)
    0.030, 0.020, 0.010, 0.005,              # 18:00-19:00
    0.002, 0.0, 0.0, 0.0,                    # 19:00-20:00
    0.0, 0.0, 0.0, 0.0,                      # 20:00-21:00
    # 21:00-24:00 (night)
    0.0, 0.0, 0.0, 0.0,                      # 21:00-22:00
    0.0, 0.0, 0.0, 0.0,                      # 22:00-23:00
    0.0, 0.0, 0.0, 0.0,                      # 23:00-24:00
]

# Scaling: derive the daily generation from the annual yield
# PV_YIELD_KWH_PER_KWP / OPERATING_DAYS = kWh/kWp/day
PV_DAILY_YIELD_PER_KWP = PV_YIELD_KWH_PER_KWP / OPERATING_DAYS  # ~3.65 kWh/kWp/day

# Annuity factor for the CAPEX (converted to a yearly amount)
PV_INTEREST_RATE = 0.04  # 4% interest rate
PV_ANNUITY_FACTOR = (PV_INTEREST_RATE * (1 + PV_INTEREST_RATE)**PV_LIFETIME) / \
                       ((1 + PV_INTEREST_RATE)**PV_LIFETIME - 1)
PV_CAPEX_ANNUITY = PV_CAPEX_PER_KWP * PV_ANNUITY_FACTOR  # EUR/kWp/year

# --- 2.9 Solver parameters (Big-M) ---
BIG_M_SOC = 700             # > max. battery capacity
BIG_M_POWER = 500           # > max. charging power
BIG_M = 10000               # Fallback
MAX_ETRUCKS = 14            # Max. number of electric truck slots

# --- 2.10 Helper functions ---
def time_to_interval(time_str: str) -> int:
    h, m = map(int, time_str.split(':'))
    return h * 4 + m // 15

def interval_to_time(interval: int) -> str:
    interval = interval % 96
    h = interval // 4
    m = (interval % 4) * 15
    return f"{h:02d}:{m:02d}"

def is_night_interval(interval: int) -> bool:
    interval = interval % 96
    return interval >= NIGHT_START or interval < NIGHT_END

def is_day_interval(interval: int) -> bool:
    return not is_night_interval(interval)

def is_night_rate_interval(interval: int) -> bool:
    """Check whether an interval lies in the night-rate window (22:00-06:00)"""
    interval = interval % 96
    return interval >= NIGHT_RATE_START or interval < NIGHT_RATE_END

def get_electricity_price(interval: int) -> float:
    """Return the electricity price of an interval (day/night tariff)"""
    if is_night_rate_interval(interval):
        return ELECTRICITY_ENERGY_PRICE_NIGHT
    else:
        return ELECTRICITY_ENERGY_PRICE_DAY

def get_spots_for_charger(k, spots_per_charger=2):
    return list(range(k * spots_per_charger, (k + 1) * spots_per_charger))

# --- 2.11 Dashboard helper functions ---
def set_time_axis(ax, rotation=45):
    ax.set_xticks(TICK_POSITIONS)
    ax.set_xticklabels(TICK_LABELS, rotation=rotation)

def save_dashboard(filename, dpi=None):
    import matplotlib.pyplot as plt
    plt.tight_layout()
    plt.savefig(filename, dpi=dpi or FIGURE_DPI, bbox_inches='tight')
    plt.close()

def handle_dashboard_error(dashboard_name, error, error_list):
    import matplotlib.pyplot as plt
    error_list.append((dashboard_name, str(error)))
    print(f"  {dashboard_name}: ERROR - {error}")
    plt.close('all')

# ==============================================================================
# LOAD THE DATA (parameters from CSV files)
# ==============================================================================
print("=" * 80)
print("       TRUCK FLEET OPTIMIZATION - INTEGRATED MIP MODEL")
print("=" * 80)

print("\n[DATA] Loading input files...")
routes_df = pd.read_csv(os.path.join(SCRIPT_DIR, 'raw_data', 'routes.csv'), sep=';', encoding='utf-8-sig')
routes_df['start_interval'] = routes_df['starttime'].apply(time_to_interval)
routes_df['end_interval'] = routes_df['endtime'].apply(time_to_interval)

diesel_trucks_df = pd.read_csv(os.path.join(SCRIPT_DIR, 'raw_data', 'diesel_trucks.csv'), sep=';')
diesel_truck = diesel_trucks_df.iloc[0]

electric_trucks_df = pd.read_csv(os.path.join(SCRIPT_DIR, 'raw_data', 'electric_trucks.csv'), sep=';')
chargers_df = pd.read_csv(os.path.join(SCRIPT_DIR, 'raw_data', 'chargers.csv'), sep=';')

TRUCK_TYPES = ['Diesel']
ETRUCK_TYPES = []
truck_data = {'Diesel': diesel_truck}

for _, etruck in electric_trucks_df.iterrows():
    name = etruck['truck_model']
    TRUCK_TYPES.append(name)
    ETRUCK_TYPES.append(name)
    truck_data[name] = etruck

CHARGER_TYPES = chargers_df['charger_model'].tolist()
charger_data = {row['charger_model']: row for _, row in chargers_df.iterrows()}

n = len(routes_df)
routes = routes_df.to_dict('records')

print(f"        Tours loaded:        {n}")
print(f"        Truck types:         {TRUCK_TYPES}")
print(f"        Charger types:       {CHARGER_TYPES}")

print(f"\n[PARAMETERS] Model configuration:")
print(f"        Operating days/year: {OPERATING_DAYS}")
print(f"        Time resolution:     {INTERVAL_MINUTES} min ({TIME_INTERVALS} intervals/day)")
print(f"        Max. chargers:       {MAX_CHARGERS} ({MAX_TOTAL_SPOTS} spots)")
print(f"        Grid connection:     {GRID_MAX_POWER_BASE} kW")
print(f"        Grid upgrade:        +{GRID_UPGRADE_POWER} kW (optional)")

energy_consumption = {i: {} for i in range(n)}
route_feasible_etruck = {i: {} for i in range(n)}

for i, route in enumerate(routes):
    km = route['distance_total']
    for et in ETRUCK_TYPES:
        consumption = truck_data[et]['avg_energy_kWh_per_100km']
        battery_cap = truck_data[et]['soc_max_kWh']
        energy_needed = (km / 100) * consumption
        energy_consumption[i][et] = energy_needed
        route_feasible_etruck[i][et] = energy_needed <= battery_cap

# COST CALCULATION
charger_costs = {ct: charger_data[ct]['capex_yearly'] + charger_data[ct]['opex_yearly']
                 for ct in CHARGER_TYPES}

fix_costs = {}
for t in TRUCK_TYPES:
    if t == 'Diesel':
        fix_costs[t] = truck_data[t]['capex_yearly'] + truck_data[t]['opex_yearly'] + truck_data[t]['vehicle_tax_yearly']
    else:
        fix_costs[t] = truck_data[t]['capex_yearly'] + truck_data[t]['opex_yearly'] - truck_data[t]['ghg_credit_yearly']

var_costs = {i: {} for i in range(n)}
fuel_costs = {i: 0.0 for i in range(n)}
toll_costs = {i: 0.0 for i in range(n)}

for i, route in enumerate(routes):
    km_year = route['distance_total'] * OPERATING_DAYS
    toll_km_year = route['distance_toll'] * OPERATING_DAYS

    for t in TRUCK_TYPES:
        if t == 'Diesel':
            diesel_liters = (km_year / 100) * truck_data[t]['avg_diesel_per_100km']
            fuel_costs[i] = diesel_liters * DIESEL_PRICE
            toll_costs[i] = toll_km_year * TOLL_RATE
            var_costs[i][t] = fuel_costs[i] + toll_costs[i]
        else:
            # The electricity cost of the electric trucks is time-dependent and part of the objective function
            # (day/night tariff based on the actual charging time)
            var_costs[i][t] = 0.0

# TOUR COMPATIBILITY
compatible = [[False] * n for _ in range(n)]
gap_intervals = [[0] * n for _ in range(n)]

for i in range(n):
    for j in range(n):
        if i != j and routes[i]['end_interval'] <= routes[j]['start_interval']:
            compatible[i][j] = True
            gap_intervals[i][j] = routes[j]['start_interval'] - routes[i]['end_interval']

# TOUR PRESENCE MATRIX
tour_active = {}
for i in range(n):
    tour_active[i] = {}
    start_t = routes[i]['start_interval']
    end_t = routes[i]['end_interval']
    for t in range(TIME_INTERVALS):
        tour_active[i][t] = 1 if start_t <= t < end_t else 0

tour_energy_per_interval = {i: {} for i in range(n)}
for i in range(n):
    start_t = routes[i]['start_interval']
    end_t = routes[i]['end_interval']
    duration = end_t - start_t if end_t > start_t else 1
    for et in ETRUCK_TYPES:
        tour_energy_per_interval[i][et] = energy_consumption[i][et] / duration

# ==============================================================================
# BUILD THE GUROBI MODEL
# ==============================================================================
print("\n" + "=" * 80)
print("       BUILDING THE MODEL")
print("=" * 80)

model = Model("Fleet_Mix_Integrated_with_Storage")
model.setParam('OutputFlag', 1)
model.setParam('MIPGap', 0.04)
model.setParam('TimeLimit', 1800)
model.setParam('Threads', 0)

# ==============================================================================
# 3. DECISION VARIABLES
# ==============================================================================

print("\n[1/10] Strategic variables...")

# --- 3.1 Fleet variables ---
# w[i,t] = 1 if tour i is driven with truck type t
w = {}
for i in range(n):
    for t in TRUCK_TYPES:
        ub = 0 if (t in ETRUCK_TYPES and not route_feasible_etruck[i][t]) else 1
        w[i, t] = model.addVar(vtype=GRB.BINARY, ub=ub, name=f"w_{i}_{t}")

# x[i,j] = 1 if the same truck drives tour j directly after tour i
x = {(i, j): model.addVar(vtype=GRB.BINARY, name=f"x_{i}_{j}")
     for i in range(n) for j in range(n) if compatible[i][j]}

# y[i] = 1 if tour i is the start of a chain (first tour of a truck on that day)
y = {i: model.addVar(vtype=GRB.BINARY, name=f"y_{i}") for i in range(n)}

# Number of trucks per type
num_trucks_type = {t: model.addVar(vtype=GRB.INTEGER, lb=0, name=f"num_{t}") for t in TRUCK_TYPES}

# --- 3.2 Charging infrastructure variables ---
# z[ct] = number of chargers of type ct
z = {ct: model.addVar(vtype=GRB.INTEGER, lb=0, ub=MAX_CHARGERS, name=f"z_{ct}") for ct in CHARGER_TYPES}

# 1 if at least one electric truck is used
uses_etruck = model.addVar(vtype=GRB.BINARY, name="uses_etruck")

# --- 3.3 Grid variables ---
# 1 if the grid upgrade (transformer) is active
grid_upgrade = model.addVar(vtype=GRB.BINARY, name="grid_upgrade")

# Grid import per time interval (after storage balancing)
grid_import = {}
for t in range(TIME_INTERVALS):
    grid_import[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"grid_import_{t}")

# Maximum of the grid import (for the demand charge)
peak_grid_import = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name="peak_grid_import")

# --- 3.4 Storage variables ---
# Storage size (power in kW, capacity in kWh)
storage_power = model.addVar(vtype=GRB.CONTINUOUS, lb=0, ub=STORAGE_MAX_POWER,
                                  name="storage_power")
storage_capacity = model.addVar(vtype=GRB.CONTINUOUS, lb=0, ub=STORAGE_MAX_CAPACITY,
                                    name="storage_capacity")

# Storage SOC per time interval
storage_soc = {}
for t in range(TIME_INTERVALS):
    storage_soc[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"storage_soc_{t}")

# Storage charge/discharge power per time interval
storage_charge = {}
for t in range(TIME_INTERVALS):
    storage_charge[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"storage_charge_{t}")

storage_discharge = {}
for t in range(TIME_INTERVALS):
    storage_discharge[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"storage_discharge_{t}")

# --- 3.4a SOLAR PLANT VARIABLES ---
# PV capacity (kWp) - decision variable for the size of the solar plant
pv_capacity = model.addVar(vtype=GRB.CONTINUOUS, lb=PV_MIN_CAPACITY, ub=PV_MAX_CAPACITY,
                              name="pv_capacity")

# PV generation per time interval (kW)
pv_generation = {}
for t in range(TIME_INTERVALS):
    pv_generation[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"pv_gen_{t}")

# PV self-consumption per time interval (used directly for charging)
pv_self_consumption = {}
for t in range(TIME_INTERVALS):
    pv_self_consumption[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"pv_self_{t}")

# PV feed-in to the grid per time interval (surplus)
pv_feed_in = {}
for t in range(TIME_INTERVALS):
    pv_feed_in[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"pv_feed_{t}")

# PV power into storage per time interval (PV charges the storage)
pv_to_storage = {}
for t in range(TIME_INTERVALS):
    pv_to_storage[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"pv_storage_{t}")

model.update()

print("[2/10] Operational variables...")

# --- 3.5 Electric truck chain variables ---
# etruck_active[i] = 1 if electric truck chain i is active (start of a chain with an electric truck)
etruck_active = {}
for i in range(n):
    etruck_active[i] = model.addVar(vtype=GRB.BINARY, name=f"ea_{i}")

# etruck_type[i,et] = 1 if electric truck chain i is of type et
etruck_type = {}
for i in range(n):
    for et in ETRUCK_TYPES:
        etruck_type[i, et] = model.addVar(vtype=GRB.BINARY, name=f"et_{i}_{et}")

# soc[i,t] = state of charge of electric truck chain i at time t
soc = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        soc[i, t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"soc_{i}_{t}")

# power[i,t] = charging power of electric truck chain i at time t
power = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        power[i, t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"pow_{i}_{t}")

# at_depot[i,t] = 1 if electric truck chain i is at the depot at time t
at_depot = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        at_depot[i, t] = model.addVar(vtype=GRB.BINARY, name=f"dep_{i}_{t}")

# --- 3.6 Spot variables ---
# spot_active[s] = 1 if charging spot s is active (charger installed)
spot_active = {}
for s in range(MAX_TOTAL_SPOTS):
    spot_active[s] = model.addVar(vtype=GRB.BINARY, name=f"sa_{s}")

# at_spot[i,s,t] = 1 if electric truck chain i is at spot s at time t
at_spot = {}
for i in range(n):
    for s in range(MAX_TOTAL_SPOTS):
        for t in range(TIME_INTERVALS):
            at_spot[i, s, t] = model.addVar(vtype=GRB.BINARY, name=f"as_{i}_{s}_{t}")

# Max. available charging power per spot (depends on the charger type)
spot_charger_power = {}
for s in range(MAX_TOTAL_SPOTS):
    spot_charger_power[s] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"scp_{s}")

# --- 3.7 Grid load variables ---
# grid_load[t] = total charging load at time t
grid_load = {}
for t in range(TIME_INTERVALS):
    grid_load[t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"grid_{t}")

model.update()

var_count = model.NumVars
print(f"      Total number of variables: {var_count}")

# ==============================================================================
# 4. CONSTRAINTS
# ==============================================================================

print("[3/10] Creating constraints...")

# ------------------------------------------------------------------------------
# C1: TOUR ASSIGNMENT
# ------------------------------------------------------------------------------
# C1.1: Each tour needs exactly one truck type
#       sum_t w[i,t] = 1  for all i
for i in range(n):
    model.addConstr(quicksum(w[i, t] for t in TRUCK_TYPES) == 1, name=f"C1_tour_assign_{i}")

# ------------------------------------------------------------------------------
# C2: TOUR CHAINING
# ------------------------------------------------------------------------------
# C2.1: At most one successor per tour
#       sum_j x[i,j] <= 1  for all i
for i in range(n):
    successors = [x[i, j] for j in range(n) if (i, j) in x]
    if successors:
        model.addConstr(quicksum(successors) <= 1, name=f"C2_max_succ_{i}")

# C2.2: Either the start of a chain (y=1) or exactly one predecessor
#       y[j] + sum_i x[i,j] = 1  for all j
for j in range(n):
    predecessors = [x[i, j] for i in range(n) if (i, j) in x]
    if predecessors:
        model.addConstr(y[j] + quicksum(predecessors) == 1, name=f"C2_pred_{j}")
    else:
        model.addConstr(y[j] == 1, name=f"C2_first_{j}")

# C2.3: Chained tours must have the same truck type
#       x[i,j] <= w[i,t] - w[j,t] + 1  for all i,j,t
for i in range(n):
    for j in range(n):
        if (i, j) in x:
            for t in TRUCK_TYPES:
                model.addConstr(x[i, j] <= w[i, t] - w[j, t] + 1, name=f"C2_chain_a_{i}_{j}_{t}")
                model.addConstr(x[i, j] <= w[j, t] - w[i, t] + 1, name=f"C2_chain_b_{i}_{j}_{t}")

# ------------------------------------------------------------------------------
# C3: FLEET SIZE
# ------------------------------------------------------------------------------
# C3.1: Auxiliary variable start_type[i,t] = y[i] * w[i,t] (linearization)
start_type = {}
for i in range(n):
    for t in TRUCK_TYPES:
        start_type[i, t] = model.addVar(vtype=GRB.BINARY, name=f"st_{i}_{t}")
        model.addConstr(start_type[i, t] <= y[i], name=f"C3_st_a_{i}_{t}")
        model.addConstr(start_type[i, t] <= w[i, t], name=f"C3_st_b_{i}_{t}")
        model.addConstr(start_type[i, t] >= y[i] + w[i, t] - 1, name=f"C3_st_c_{i}_{t}")

# C3.2: Minimum number of trucks per type = number of chain starts of this type
#       num_trucks[t] >= sum_i start_type[i,t]
for t in TRUCK_TYPES:
    model.addConstr(num_trucks_type[t] >= quicksum(start_type[i, t] for i in range(n)), name=f"C3_min_trucks_{t}")

# ------------------------------------------------------------------------------
# C4: CHARGING INFRASTRUCTURE
# ------------------------------------------------------------------------------
# C4.1: Limit on the number of chargers
#       sum_ct z[ct] <= K
model.addConstr(quicksum(z[ct] for ct in CHARGER_TYPES) <= MAX_CHARGERS, name="C4_max_chargers")

# C4.2: At least one charger if there are electric trucks
for et in ETRUCK_TYPES:
    model.addConstr(uses_etruck >= num_trucks_type[et] / 100, name=f"C4_use_et_{et}")
model.addConstr(quicksum(z[ct] for ct in CHARGER_TYPES) >= uses_etruck, name="C4_min_chargers")

model.update()

# ------------------------------------------------------------------------------
# C5: ELECTRIC TRUCK ACTIVATION
# ------------------------------------------------------------------------------
print("[4/10] Linking strategic and operational variables...")

# C5.1: etruck_active[i] = 1 if and only if tour i is the start of a chain AND uses an electric truck
#       (linearization of etruck_active[i] = y[i] * sum_et w[i,et])
for i in range(n):
    model.addConstr(etruck_active[i] <= y[i], name=f"C5_ea_y_{i}")
    model.addConstr(etruck_active[i] <= quicksum(w[i, et] for et in ETRUCK_TYPES), name=f"C5_ea_et_{i}")
    model.addConstr(etruck_active[i] >= y[i] + quicksum(w[i, et] for et in ETRUCK_TYPES) - 1, name=f"C5_ea_comb_{i}")

    # C5.2: etruck_type[i,et] = 1 if and only if electric truck chain i is of type et
    for et in ETRUCK_TYPES:
        model.addConstr(etruck_type[i, et] <= etruck_active[i], name=f"C5_ett_a_{i}_{et}")
        model.addConstr(etruck_type[i, et] <= w[i, et], name=f"C5_ett_b_{i}_{et}")
        model.addConstr(etruck_type[i, et] >= etruck_active[i] + w[i, et] - 1, name=f"C5_ett_c_{i}_{et}")

    # -------------------------------------------------------------------------
    # CONSTRAINT: EXACTLY ONE TYPE IF ACTIVE
    # C5.3: Exactly one electric truck type per active chain
    model.addConstr(quicksum(etruck_type[i, et] for et in ETRUCK_TYPES) == etruck_active[i], name=f"C5_one_type_{i}")

# ------------------------------------------------------------------------------
# C6: ASSIGNMENT OF TOURS TO CHAINS
# ------------------------------------------------------------------------------
print("[5/10] Depot presence constraints...")

# Auxiliary variables for chain tracking
on_any_tour = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        on_any_tour[i, t] = model.addVar(vtype=GRB.BINARY, name=f"oat_{i}_{t}")

tour_in_chain = {}
for i in range(n):
    for j in range(n):
        tour_in_chain[i, j] = model.addVar(vtype=GRB.BINARY, name=f"tic_{i}_{j}")

# C6.1: The start of a chain belongs to its own chain
#       tour_in_chain[i,i] = etruck_active[i]
for i in range(n):
    model.addConstr(tour_in_chain[i, i] == etruck_active[i], name=f"C6_tic_self_{i}")

# C6.2: Chain propagation: tour j is in chain i if its predecessor is in chain i
for i in range(n):
    for j in range(n):
        if i != j:
            model.addConstr(tour_in_chain[i, j] <= etruck_active[i], name=f"C6_tic_act_{i}_{j}")
            predecessors = [(k, j) for k in range(n) if (k, j) in x]
            if predecessors:
                for k, _ in predecessors:
                    model.addConstr(tour_in_chain[i, j] >= tour_in_chain[i, k] + x[k, j] - 1,
                                   name=f"C6_tic_chain_{i}_{k}_{j}")

# C6.3: Each electric truck tour belongs to exactly one chain
#       sum_i tour_in_chain[i,j] = sum_et w[j,et]
for j in range(n):
    model.addConstr(
        quicksum(tour_in_chain[i, j] for i in range(n)) == quicksum(w[j, et] for et in ETRUCK_TYPES),
        name=f"C6_tic_unique_{j}"
    )

# ------------------------------------------------------------------------------
# C7: DEPOT PRESENCE
# ------------------------------------------------------------------------------
# C7.1: on_any_tour[i,t] = 1 if electric truck chain i is on tour at time t
for i in range(n):
    for t in range(TIME_INTERVALS):
        active_tours_at_t = [tour_in_chain[i, j] for j in range(n) if tour_active[j][t] == 1]
        if active_tours_at_t:
            model.addConstr(on_any_tour[i, t] <= quicksum(active_tours_at_t), name=f"C7_oat_ub_{i}_{t}")
            for j in range(n):
                if tour_active[j][t] == 1:
                    model.addConstr(on_any_tour[i, t] >= tour_in_chain[i, j], name=f"C7_oat_lb_{i}_{t}_{j}")
        else:
            model.addConstr(on_any_tour[i, t] == 0, name=f"C7_oat_zero_{i}_{t}")

# C7.2: at_depot[i,t] = 1 if and only if the electric truck is active AND not on tour
#       (linearization: at_depot = etruck_active * (1 - on_any_tour))
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(at_depot[i, t] <= etruck_active[i], name=f"C7_dep_act_{i}_{t}")
        model.addConstr(at_depot[i, t] <= 1 - on_any_tour[i, t], name=f"C7_dep_tour_{i}_{t}")
        model.addConstr(at_depot[i, t] >= etruck_active[i] - on_any_tour[i, t], name=f"C7_dep_comb_{i}_{t}")

model.update()

# ------------------------------------------------------------------------------
# C8: SOC DYNAMICS AND ENERGY CONSUMPTION
# ------------------------------------------------------------------------------
print("[6/10] SOC dynamics constraints...")

# Battery capacity and max. charging power depend on the electric truck type
battery_cap = {}
max_charge_power = {}
for i in range(n):
    battery_cap[i] = quicksum(etruck_type[i, et] * truck_data[et]['soc_max_kWh'] for et in ETRUCK_TYPES)
    max_charge_power[i] = quicksum(etruck_type[i, et] * truck_data[et]['max_power'] for et in ETRUCK_TYPES)

# C8.1: Energy consumption per interval based on the active tours
energy_use = {}
for i in range(n):
    for t in range(TIME_INTERVALS):
        energy_use[i, t] = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"eu_{i}_{t}")
        consumption_terms = []
        for et in ETRUCK_TYPES:
            for j in range(n):
                if tour_active[j][t] == 1:
                    consumption_terms.append((tour_in_chain[i, j], etruck_type[i, et],
                                             tour_energy_per_interval[j][et]))
        if consumption_terms:
            energy_use_terms = []
            for idx, (tic_var, et_var, coef) in enumerate(consumption_terms):
                aux = model.addVar(vtype=GRB.BINARY, name=f"aux_eu_{i}_{t}_{idx}")
                model.addConstr(aux <= tic_var, name=f"C8_aux_a_{i}_{t}_{idx}")
                model.addConstr(aux <= et_var, name=f"C8_aux_b_{i}_{t}_{idx}")
                model.addConstr(aux >= tic_var + et_var - 1, name=f"C8_aux_c_{i}_{t}_{idx}")
                energy_use_terms.append(aux * coef)
            model.addConstr(energy_use[i, t] == quicksum(energy_use_terms), name=f"C8_eu_def_{i}_{t}")
        else:
            model.addConstr(energy_use[i, t] == 0, name=f"C8_eu_zero_{i}_{t}")

# C8.2: Upper SOC bound = battery capacity
#       soc[i,t] <= battery_cap[i]
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(soc[i, t] <= battery_cap[i], name=f"C8_soc_ub_{i}_{t}")
        model.addConstr(soc[i, t] <= BIG_M_SOC * etruck_active[i], name=f"C8_soc_act_{i}_{t}")

# C8.3: SOC dynamics: SOC(t+1) = SOC(t) + charge - consumption
#       soc[i,t+1] = soc[i,t] + power[i,t] * dt - energy_use[i,t]
for i in range(n):
    for t in range(TIME_INTERVALS - 1):
        model.addConstr(
            soc[i, t + 1] == soc[i, t] + power[i, t] * INTERVAL_HOURS - energy_use[i, t],
            name=f"C8_soc_dyn_{i}_{t}"
        )
    # C8.4: Cyclic boundary condition (the day repeats)
    model.addConstr(
        soc[i, 0] == soc[i, TIME_INTERVALS - 1] + power[i, TIME_INTERVALS - 1] * INTERVAL_HOURS - energy_use[i, TIME_INTERVALS - 1],
        name=f"C8_soc_cyclic_{i}"
    )

# C8.5: Min. SOC before a tour starts: enough energy for the whole tour
#       soc[i, start_t] >= energy_consumption[j] if tour j is in chain i
for i in range(n):
    for j in range(n):
        start_t = routes[j]['start_interval']
        for et in ETRUCK_TYPES:
            min_soc_needed = energy_consumption[j][et]
            aux_min = model.addVar(vtype=GRB.BINARY, name=f"aux_min_{i}_{j}_{et}")
            model.addConstr(aux_min <= tour_in_chain[i, j], name=f"C8_amin_a_{i}_{j}_{et}")
            model.addConstr(aux_min <= etruck_type[i, et], name=f"C8_amin_b_{i}_{j}_{et}")
            model.addConstr(aux_min >= tour_in_chain[i, j] + etruck_type[i, et] - 1, name=f"C8_amin_c_{i}_{j}_{et}")
            model.addConstr(soc[i, start_t] >= min_soc_needed * aux_min, name=f"C8_min_soc_{i}_{j}_{et}")

# C8.6: Charging only at the depot, limited by the max. charging power of the truck
#       power[i,t] <= max_charge_power[i] * at_depot[i,t]
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(power[i, t] <= max_charge_power[i] * at_depot[i, t], name=f"C8_pow_depot_{i}_{t}")

model.update()

# ------------------------------------------------------------------------------
# C9: SPOT ASSIGNMENT AND CHARGERS
# ------------------------------------------------------------------------------
print("[7/10] Spot assignment and power sharing...")

# C9.1: Charger positions: at most one type per position
charger_type_at_pos = {}
for k in range(MAX_CHARGERS):
    for ct in CHARGER_TYPES:
        charger_type_at_pos[k, ct] = model.addVar(vtype=GRB.BINARY, name=f"ct_pos_{k}_{ct}")
    model.addConstr(
        quicksum(charger_type_at_pos[k, ct] for ct in CHARGER_TYPES) <= 1,
        name=f"C9_one_type_pos_{k}"
    )

# C9.2: Link the number of chargers to the positions
#       sum_k charger_type_at_pos[k,ct] = z[ct]
for ct in CHARGER_TYPES:
    model.addConstr(
        quicksum(charger_type_at_pos[k, ct] for k in range(MAX_CHARGERS)) == z[ct],
        name=f"C9_z_link_{ct}"
    )

# C9.3: Spot power and activation based on the charger type
for k in range(MAX_CHARGERS):
    s1 = k * 2
    s2 = k * 2 + 1
    current_power = quicksum(
        charger_type_at_pos[k, ct] * charger_data[ct]['max_power']
        for ct in CHARGER_TYPES
    )
    model.addConstr(spot_charger_power[s1] == current_power, name=f"C9_scp_pos_{k}_a")
    model.addConstr(spot_charger_power[s2] == current_power, name=f"C9_scp_pos_{k}_b")
    has_charger_at_pos = quicksum(charger_type_at_pos[k, ct] for ct in CHARGER_TYPES)
    model.addConstr(spot_active[s1] == has_charger_at_pos, name=f"C9_sa_pos_{k}_a")
    model.addConstr(spot_active[s2] == has_charger_at_pos, name=f"C9_sa_pos_{k}_b")

# C9.4: At most one truck per spot and time interval
#       sum_i at_spot[i,s,t] <= spot_active[s]
for s in range(MAX_TOTAL_SPOTS):
    for t in range(TIME_INTERVALS):
        model.addConstr(quicksum(at_spot[i, s, t] for i in range(n)) <= spot_active[s],
                       name=f"C9_spot_cap_{s}_{t}")

# C9.5: A truck can only be at one spot at a time
#       sum_s at_spot[i,s,t] <= at_depot[i,t]
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(quicksum(at_spot[i, s, t] for s in range(MAX_TOTAL_SPOTS)) <= at_depot[i, t],
                       name=f"C9_one_spot_{i}_{t}")

# C9.6: No spot switch within the same charger
for k in range(MAX_CHARGERS):
    s1 = k * 2
    s2 = k * 2 + 1
    for i in range(n):
        for t in range(TIME_INTERVALS):
            t_next = (t + 1) % TIME_INTERVALS
            model.addConstr(at_spot[i, s1, t] + at_spot[i, s2, t_next] + at_depot[i, t_next] <= 2,
                name=f"C9_no_switch_s1s2_{k}_{i}_{t}")
            model.addConstr(at_spot[i, s2, t] + at_spot[i, s1, t_next] + at_depot[i, t_next] <= 2,
                name=f"C9_no_switch_s2s1_{k}_{i}_{t}")

# C9.7: Charging power only at a spot
#       power[i,t] <= M * sum_s at_spot[i,s,t]
for i in range(n):
    for t in range(TIME_INTERVALS):
        model.addConstr(power[i, t] <= BIG_M_POWER * quicksum(at_spot[i, s, t] for s in range(MAX_TOTAL_SPOTS)),
                       name=f"C9_pow_spot_{i}_{t}")

# ------------------------------------------------------------------------------
# C10: NIGHT BLOCKING (no staff 18:00-06:00)
# ------------------------------------------------------------------------------
print("[8/10] Night blocking constraints...")

# C10.1: No plugging in or unplugging during the night
night_intervals = list(range(NIGHT_START, TIME_INTERVALS)) + list(range(0, NIGHT_END))

for i in range(n):
    for s in range(MAX_TOTAL_SPOTS):
        for t in night_intervals:
            t_next = (t + 1) % TIME_INTERVALS
            if t_next == DAY_START:
                continue
            model.addConstr(
                at_spot[i, s, t] <= at_spot[i, s, t_next] + on_any_tour[i, t_next],
                name=f"C10_no_unplug_{i}_{s}_{t}"
            )
            model.addConstr(
                at_spot[i, s, t_next] <= at_spot[i, s, t] + on_any_tour[i, t],
                name=f"C10_no_ghost_plug_{i}_{s}_{t}"
            )

# ------------------------------------------------------------------------------
# C11: POWER SHARING
# ------------------------------------------------------------------------------
# C11.1: Both spots of a charger share its power
#        sum_i power_on_spot[i,s,t] <= charger_power[k]
for k in range(MAX_CHARGERS):
    s1 = k * 2
    s2 = k * 2 + 1
    for t in range(TIME_INTERVALS):
        power_on_charger = []
        for i in range(n):
            for s in [s1, s2]:
                aux_ps = model.addVar(vtype=GRB.CONTINUOUS, lb=0, name=f"aux_ps_{i}_{s}_{t}")
                model.addConstr(aux_ps <= power[i, t], name=f"C11_aps_a_{i}_{s}_{t}")
                model.addConstr(aux_ps <= BIG_M_POWER * at_spot[i, s, t], name=f"C11_aps_b_{i}_{s}_{t}")
                model.addConstr(aux_ps >= power[i, t] - BIG_M_POWER * (1 - at_spot[i, s, t]), name=f"C11_aps_c_{i}_{s}_{t}")
                power_on_charger.append(aux_ps)
        model.addConstr(
            quicksum(power_on_charger) <= spot_charger_power[s1],
            name=f"C11_charger_cap_{k}_{t}"
        )

# ------------------------------------------------------------------------------
# C12: GRID LOAD
# ------------------------------------------------------------------------------
# C12.1: Total grid load = sum of all charging power
#        grid_load[t] = sum_i power[i,t]
for t in range(TIME_INTERVALS):
    model.addConstr(grid_load[t] == quicksum(power[i, t] for i in range(n)), name=f"C12_grid_def_{t}")

# ------------------------------------------------------------------------------
# C13: GRID UPGRADE
# ------------------------------------------------------------------------------
print("[9/10] Grid upgrade and battery storage constraints...")

# C13.1: Grid import = charging load + storage charge - storage discharge - PV self-consumption
#        grid_import[t] = grid_load[t] + storage_charge[t] - storage_discharge[t] - pv_self_consumption[t]
#        Note: PV self-consumption directly reduces the grid import.
#        The storage charge also includes PV -> storage, so:
#        grid charge = storage_charge - pv_to_storage
for t in range(TIME_INTERVALS):
    model.addConstr(grid_import[t] == grid_load[t] + (storage_charge[t] - pv_to_storage[t])
                    - storage_discharge[t] - pv_self_consumption[t],
                   name=f"C13_grid_import_def_{t}")

# C13.2: Grid import limited by the grid connection (base + optional upgrade)
#        grid_import[t] <= P_base + grid_upgrade * P_upgrade
for t in range(TIME_INTERVALS):
    model.addConstr(grid_import[t] <= GRID_MAX_POWER_BASE + grid_upgrade * GRID_UPGRADE_POWER,
                   name=f"C13_grid_import_max_{t}")

# C13.3: Peak grid import for the demand charge
#        peak_grid_import >= grid_import[t]  for all t
for t in range(TIME_INTERVALS):
    model.addConstr(peak_grid_import >= grid_import[t], name=f"C13_peak_grid_{t}")

# ------------------------------------------------------------------------------
# C14: BATTERY STORAGE
# ------------------------------------------------------------------------------
# C14.1: Storage power limits (charge/discharge)
#        storage_charge[t] <= storage_power, storage_discharge[t] <= storage_power
for t in range(TIME_INTERVALS):
    model.addConstr(storage_charge[t] <= storage_power, name=f"C14_storage_charge_max_{t}")
    model.addConstr(storage_discharge[t] <= storage_power, name=f"C14_storage_discharge_max_{t}")

# C14.2: Storage SOC limited by capacity * DoD
#        storage_soc[t] <= storage_capacity * DoD
for t in range(TIME_INTERVALS):
    model.addConstr(storage_soc[t] <= storage_capacity * STORAGE_DOD,
                   name=f"C14_storage_soc_max_{t}")

# C14.3: Storage SOC dynamics with efficiency
#        storage_soc[t+1] = storage_soc[t] + storage_charge[t]*sqrt(eta)*dt - storage_discharge[t]/sqrt(eta)*dt
import math
SQRT_EFF = math.sqrt(STORAGE_EFFICIENCY)
for t in range(TIME_INTERVALS - 1):
    model.addConstr(
        storage_soc[t + 1] == storage_soc[t] +
        storage_charge[t] * SQRT_EFF * INTERVAL_HOURS -
        storage_discharge[t] / SQRT_EFF * INTERVAL_HOURS,
        name=f"C14_storage_soc_dyn_{t}"
    )

# C14.4: Cyclic boundary condition of the storage (the day repeats)
model.addConstr(
    storage_soc[0] == storage_soc[TIME_INTERVALS - 1] +
    storage_charge[TIME_INTERVALS - 1] * SQRT_EFF * INTERVAL_HOURS -
    storage_discharge[TIME_INTERVALS - 1] / SQRT_EFF * INTERVAL_HOURS,
    name="C14_storage_soc_cyclic"
)

# C14.5: Either charge OR discharge per interval (not both)
#        storage_charge[t] <= storage_power * storage_mode[t]
#        storage_discharge[t] <= storage_power * (1 - storage_mode[t])
storage_mode = {}
for t in range(TIME_INTERVALS):
    storage_mode[t] = model.addVar(vtype=GRB.BINARY, name=f"storage_mode_{t}")
    model.addConstr(storage_charge[t] <= storage_power * storage_mode[t], name=f"C14_storage_charge_{t}")
    model.addConstr(storage_discharge[t] <= storage_power * (1 - storage_mode[t]), name=f"C14_storage_discharge_{t}")

# ------------------------------------------------------------------------------
# C15: SOLAR PLANT
# ------------------------------------------------------------------------------
print("[10/10] Solar plant constraints...")

# Precompute the PV output factor per interval (kW per installed kWp)
# Based on the normalized daily profile and the daily yield
pv_output_factor = {}
for t in range(TIME_INTERVALS):
    # Normalized profile * daily yield / sum of the normalized profile = kWh per kWp and interval
    # Divided by INTERVAL_HOURS = kW per kWp
    profile_total = sum(PV_DAILY_PROFILE_NORMALIZED)
    if profile_total > 0:
        pv_output_factor[t] = (PV_DAILY_PROFILE_NORMALIZED[t] / profile_total) * PV_DAILY_YIELD_PER_KWP / INTERVAL_HOURS
    else:
        pv_output_factor[t] = 0

# C15.1: PV generation = capacity * output factor
#        pv_generation[t] = pv_capacity * pv_output_factor[t]
for t in range(TIME_INTERVALS):
    model.addConstr(pv_generation[t] == pv_capacity * pv_output_factor[t],
                   name=f"C15_pv_gen_{t}")

# C15.2: PV balance: generation = self-consumption + storage charge + feed-in
#        pv_generation[t] = pv_self_consumption[t] + pv_to_storage[t] + pv_feed_in[t]
for t in range(TIME_INTERVALS):
    model.addConstr(pv_generation[t] == pv_self_consumption[t] + pv_to_storage[t] + pv_feed_in[t],
                   name=f"C15_pv_balance_{t}")

# C15.3: Self-consumption limited by the charging load
#        pv_self_consumption[t] <= grid_load[t]
for t in range(TIME_INTERVALS):
    model.addConstr(pv_self_consumption[t] <= grid_load[t], name=f"C15_pv_self_max_{t}")

# C15.4: PV power into storage limited by the storage power
#        pv_to_storage[t] <= storage_power
for t in range(TIME_INTERVALS):
    model.addConstr(pv_to_storage[t] <= storage_power, name=f"C15_pv_storage_max_{t}")

# C15.5: PV charging in the storage SOC dynamics
#        (covered by C14.3, no separate constraint here)
# Note: the storage in C14.3 can also be charged from PV.
# The storage charging power (storage_charge) can come from the grid OR from PV

# C15.6: Split the storage charge into a grid part and a PV part
#        storage_charge[t] >= pv_to_storage[t]  (PV can charge the storage)
#        grid part = storage_charge[t] - pv_to_storage[t]  (implied by the balance)
for t in range(TIME_INTERVALS):
    model.addConstr(storage_charge[t] >= pv_to_storage[t], name=f"C15_storage_pv_min_{t}")

model.update()

constraint_count = model.NumConstrs
print(f"\nModel created:")
print(f"  Variables: {model.NumVars}")
print(f"  Constraints: {constraint_count}")

# ==============================================================================
# 5. OBJECTIVE FUNCTION
# ==============================================================================
# Minimize the total cost per year:
#   min Z = C_fix + C_var + C_charger + C_energy + C_demand + C_grid + C_storage + C_pv - R_pv
#
# Where:
#   C_fix     = sum_t (fix_costs[t] * num_trucks[t])     -- Fixed cost of the fleet
#   C_var     = sum_i,t (var_costs[i,t] * w[i,t])        -- Variable cost (diesel)
#   C_charger = sum_ct (charger_costs[ct] * z[ct])       -- Chargers
#   C_energy  = sum_t (grid_import[t] * dt * price[t])   -- Electricity cost (time-dependent, see note below)
#   C_demand  = BASE_FEE + DEMAND_CHARGE * peak          -- Demand charge
#   C_grid    = GRID_COST * grid_upgrade                 -- Grid upgrade
#   C_storage = CAPEX_P * P_st + CAPEX_E * E_st          -- Storage cost
#   C_pv      = PV_CAPEX_ANNUITY * pv_capacity + PV_OPEX -- PV cost (annuity)
#   R_pv      = feed-in * feed-in tariff                 -- PV revenue (subtracted)

storage_cost_factor = (1 + STORAGE_OPEX_RATE)

# Precompute the electricity price per interval (day/night tariff)
electricity_price_interval = {t: get_electricity_price(t) for t in range(TIME_INTERVALS)}

# Time-dependent electricity cost: grid import * time * price * operating days
# Note: based on grid_import[t], not on power[i,t]
#       grid_import = grid_load + storage_charge - storage_discharge - pv_self_consumption
#       This accounts for storage losses and PV self-consumption
electricity_energy_cost = quicksum(
    grid_import[t] * INTERVAL_HOURS * electricity_price_interval[t] * OPERATING_DAYS
    for t in range(TIME_INTERVALS)
)

# PV cost: annuity of the investment + OPEX
pv_cost_factor = (1 + PV_OPEX_RATE)
pv_cost = PV_CAPEX_ANNUITY * pv_cost_factor * pv_capacity

# PV revenue: feed-in * feed-in tariff * operating days
# Note: revenue is subtracted (it reduces the total cost)
pv_revenue = quicksum(
    pv_feed_in[t] * INTERVAL_HOURS * PV_FEED_IN_TARIFF * OPERATING_DAYS
    for t in range(TIME_INTERVALS)
)

model.setObjective(
    quicksum(fix_costs[t] * num_trucks_type[t] for t in TRUCK_TYPES) +
    quicksum(var_costs[i][t] * w[i, t] for i in range(n) for t in TRUCK_TYPES) +
    quicksum(charger_costs[ct] * z[ct] for ct in CHARGER_TYPES) +
    electricity_energy_cost +                                      # Time-dependent electricity cost
    ELECTRICITY_BASE_FEE +
    ELECTRICITY_DEMAND_CHARGE * peak_grid_import +
    GRID_UPGRADE_COST * grid_upgrade +
    STORAGE_CAPEX_POWER * storage_cost_factor * storage_power +
    STORAGE_CAPEX_CAPACITY * storage_cost_factor * storage_capacity +
    pv_cost -                                                  # PV cost (positive)
    pv_revenue,                                                # PV revenue (subtracted)
    GRB.MINIMIZE
)

# ==============================================================================
# START THE OPTIMIZATION
# ==============================================================================
print("\n" + "=" * 80)
print("       OPTIMIZATION RUNNING...")
print("=" * 80)

model.optimize()

# ==============================================================================
# 6. RESULTS
# ==============================================================================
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

    # =============================================================================
    # SOLAR PLANT - READ THE RESULTS
    # =============================================================================
    pv_capacity_value = pv_capacity.X
    pv_active = pv_capacity_value > 1  # More than 1 kWp

    # Extract the profiles
    pv_generation_profile = [pv_generation[t].X for t in range(TIME_INTERVALS)]
    pv_self_consumption_profile = [pv_self_consumption[t].X for t in range(TIME_INTERVALS)]
    pv_feed_in_profile = [pv_feed_in[t].X for t in range(TIME_INTERVALS)]
    pv_to_storage_profile = [pv_to_storage[t].X for t in range(TIME_INTERVALS)]

    # Energy totals per day
    pv_generation_day = sum(pv_generation_profile) * INTERVAL_HOURS
    pv_self_consumption_day = sum(pv_self_consumption_profile) * INTERVAL_HOURS
    pv_feed_in_day = sum(pv_feed_in_profile) * INTERVAL_HOURS
    pv_to_storage_day = sum(pv_to_storage_profile) * INTERVAL_HOURS

    # Values per year
    pv_generation_year = pv_generation_day * OPERATING_DAYS
    pv_self_consumption_year = pv_self_consumption_day * OPERATING_DAYS
    pv_feed_in_year = pv_feed_in_day * OPERATING_DAYS

    # Self-consumption rate
    pv_self_consumption_rate = (pv_self_consumption_day / pv_generation_day * 100) if pv_generation_day > 0 else 0

    # Cost and revenue
    pv_capex_annuity_value = PV_CAPEX_ANNUITY * pv_capacity_value
    pv_opex_value = pv_capex_annuity_value * PV_OPEX_RATE
    pv_cost_total = pv_capex_annuity_value * (1 + PV_OPEX_RATE)
    pv_feed_in_revenue = pv_feed_in_year * PV_FEED_IN_TARIFF

    # Savings from self-consumption (avoided grid import)
    # Valued at the electricity price of each interval
    pv_self_consumption_savings = 0
    for t in range(TIME_INTERVALS):
        pv_self_consumption_savings += pv_self_consumption_profile[t] * INTERVAL_HOURS * electricity_price_interval[t]
    pv_self_consumption_savings *= OPERATING_DAYS

    # Net savings from PV
    pv_net_savings = pv_self_consumption_savings + pv_feed_in_revenue - pv_cost_total

    if pv_active:
        print(f"\n>>> SOLAR PLANT: *** ACTIVE ***")
        print(f"    Installed capacity:    {pv_capacity_value:.2f} kWp")
        print(f"    Estimated roof area:   ~{pv_capacity_value * 7:.0f} m² (at 7 m²/kWp)")
        print(f"    ---")
        print(f"    Daily generation:      {pv_generation_day:.2f} kWh/day")
        print(f"    Annual generation:     {pv_generation_year:.2f} kWh/year")
        print(f"    Specific yield:        {pv_generation_year/pv_capacity_value:.0f} kWh/kWp/year" if pv_capacity_value > 0 else "")
        print(f"    ---")
        print(f"    Self-consumption:      {pv_self_consumption_day:.2f} kWh/day ({pv_self_consumption_rate:.1f}%)")
        print(f"    Into storage:          {pv_to_storage_day:.2f} kWh/day")
        print(f"    Feed-in:               {pv_feed_in_day:.2f} kWh/day")
        print(f"    ---")
        print(f"    PV CAPEX (annuity):    {pv_capex_annuity_value:,.2f} EUR/year")
        print(f"    PV OPEX (1.5%):        {pv_opex_value:,.2f} EUR/year")
        print(f"    Total PV cost:         {pv_cost_total:,.2f} EUR/year")
        print(f"    ---")
        print(f"    Feed-in revenue:       {pv_feed_in_revenue:,.2f} EUR/year (@ {PV_FEED_IN_TARIFF:.2f} EUR/kWh)")
        print(f"    Self-cons. savings:    {pv_self_consumption_savings:,.2f} EUR/year (avoided grid import)")
        print(f"    ---")
        if pv_net_savings > 0:
            print(f"    NET SAVINGS:           {pv_net_savings:,.2f} EUR/year ✓")
        else:
            print(f"    NET EXTRA COST:        {-pv_net_savings:,.2f} EUR/year")
    else:
        print(f"\n>>> SOLAR PLANT: NOT INSTALLED")
        print(f"    --> The solver decided that a solar plant is not economical.")
        pv_cost_total = 0
        pv_feed_in_revenue = 0
        pv_self_consumption_savings = 0
        pv_net_savings = 0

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
        print(f"    (= charging load minus solar power used, as there is no storage)")
    peak_reduction = GRID_MAX - peak_grid_import_value if GRID_MAX > 0 else 0

    # =============================================================================
    # SPLIT THE ELECTRICITY COST INTO DAY AND NIGHT
    # =============================================================================
    # Split energy and cost into day and night
    daytime_energy = sum(grid_import[t].X * INTERVAL_HOURS for t in range(TIME_INTERVALS)
                      if not is_night_rate_interval(t))
    night_energy = sum(grid_import[t].X * INTERVAL_HOURS for t in range(TIME_INTERVALS)
                        if is_night_rate_interval(t))
    total_grid_import_energy = daytime_energy + night_energy

    # Cost per day
    daytime_cost_per_day = daytime_energy * ELECTRICITY_ENERGY_PRICE_DAY
    night_cost_per_day = night_energy * ELECTRICITY_ENERGY_PRICE_NIGHT
    electricity_cost_per_day = daytime_cost_per_day + night_cost_per_day

    # Cost per year
    daytime_cost_year = daytime_cost_per_day * OPERATING_DAYS
    night_cost_year = night_cost_per_day * OPERATING_DAYS
    electricity_cost_year = electricity_cost_per_day * OPERATING_DAYS

    # Comparison: cost at a constant daytime price
    cost_without_night_tariff = total_grid_import_energy * ELECTRICITY_ENERGY_PRICE_DAY * OPERATING_DAYS
    night_tariff_savings = cost_without_night_tariff - electricity_cost_year

    print(f"\n>>> ELECTRICITY COST (day/night tariff):")
    print(f"    Daytime price:         {ELECTRICITY_ENERGY_PRICE_DAY:.2f} EUR/kWh (06:00-22:00)")
    print(f"    Night-rate price:      {ELECTRICITY_ENERGY_PRICE_NIGHT:.2f} EUR/kWh (22:00-06:00)")
    print(f"    ---")
    print(f"    Energy, daytime:       {daytime_energy:.2f} kWh/day")
    print(f"    Energy, nighttime:     {night_energy:.2f} kWh/day")
    print(f"    Total energy:          {total_grid_import_energy:.2f} kWh/day")
    print(f"    ---")
    print(f"    Cost, daytime:         {daytime_cost_year:,.2f} EUR/year")
    print(f"    Cost, nighttime:       {night_cost_year:,.2f} EUR/year")
    print(f"    Total energy cost:     {electricity_cost_year:,.2f} EUR/year")
    print(f"    ---")
    if night_tariff_savings > 0:
        print(f"    Savings from night tariff: {night_tariff_savings:,.2f} EUR/year")
        print(f"    (vs. constant {ELECTRICITY_ENERGY_PRICE_DAY:.2f} EUR/kWh: {cost_without_night_tariff:,.2f} EUR/year)")

    # Compute the demand charge including the effect of the storage
    peak_cost_final = ELECTRICITY_DEMAND_CHARGE * peak_grid_import_value

    # Heading of the cost breakdown
    cost_header = ">>> COST BREAKDOWN"
    if storage_active and pv_active:
        cost_header += " (with storage + PV):"
    elif storage_active:
        cost_header += " (with storage):"
    elif pv_active:
        cost_header += " (with PV):"
    else:
        cost_header += ":"
    print(f"\n{cost_header}")
    print(f"    Truck fixed cost:      {fix_total:,.2f} EUR/year")
    print(f"    Charger cost:          {charger_total:,.2f} EUR/year")
    print(f"    Electricity base fee:  {ELECTRICITY_BASE_FEE:,.2f} EUR/year")
    print(f"    Electricity (energy):  {electricity_cost_year:,.2f} EUR/year")
    print(f"    Demand charge (grid):  {peak_cost_final:,.2f} EUR/year (based on grid import)")
    print(f"    Storage cost:          {storage_total:,.2f} EUR/year")
    grid_upgrade_cost_print = GRID_UPGRADE_COST if grid_upgrade_active else 0
    print(f"    Grid upgrade:          {grid_upgrade_cost_print:,.2f} EUR/year")
    if pv_active:
        print(f"    PV cost:               {pv_cost_total:,.2f} EUR/year")
        print(f"    PV revenue:            -{pv_feed_in_revenue:,.2f} EUR/year")
    if peak_reduction > 0:
        print(f"    Peak reduction:        {peak_reduction:.2f} kW ({peak_reduction/GRID_MAX*100:.2f}%)")
    print(f"    Avg. grid import:      {GRID_IMPORT_MEAN:.2f} kW")

    # =============================================================================
    # GLOBAL COST VARIABLES FOR THE DASHBOARDS
    # =============================================================================
    # These variables are used in several dashboards

    # Electricity cost (energy price) for electric trucks - time-dependent
    # Based on the grid import with the day/night tariff (see electricity_cost_year above)
    energy_cost_total = electricity_cost_year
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
    # CALL THE EXPORT MODULES (CSV export and dashboards)
    # =============================================================================

    # Build the data dictionary for the export modules
    data = {
        # Gurobi model
        'model': model,
        # Tours and their number
        'routes': routes,
        'n': n,
        # Fleet
        'truck_counts': truck_counts,
        'active_slots': active_slots,
        'truck_data': truck_data,
        'TRUCK_TYPES': TRUCK_TYPES,
        'ETRUCK_TYPES': ETRUCK_TYPES,
        'num_trucks_type': num_trucks_type,
        # Chargers
        'charger_data': charger_data,
        'CHARGER_TYPES': CHARGER_TYPES,
        'charger_type_at_pos': charger_type_at_pos,
        'spot_info': spot_info,
        # Profiles
        'grid_profile': grid_profile,
        'grid_import_profile': grid_import_profile,
        'storage_soc_profile': storage_soc_profile,
        'storage_charge_profile': storage_charge_profile,
        'storage_discharge_profile': storage_discharge_profile,
        # Decision variables
        'z': z,
        'w': w,
        'at_depot': at_depot,
        'at_spot': at_spot,
        'on_any_tour': on_any_tour,
        'tour_active': tour_active,
        # Cost and energy
        'fix_costs': fix_costs,
        'var_costs': var_costs,
        'energy_consumption': energy_consumption,
        'fuel_costs': fuel_costs,
        'toll_costs': toll_costs,
        'route_feasible_etruck': route_feasible_etruck,
        'energy_cost_total': energy_cost_total,
        'peak_cost_total': peak_cost_total,
        'etruck_cost_total': etruck_cost_total,
        # Time
        'time_labels': time_labels,
        'is_night_interval': is_night_interval,
        # Constants
        'TIME_INTERVALS': TIME_INTERVALS,
        'OPERATING_DAYS': OPERATING_DAYS,
        'INTERVAL_HOURS': INTERVAL_HOURS,
        'DAY_START': DAY_START,
        'NIGHT_START': NIGHT_START,
        'NIGHT_END': NIGHT_END,
        'ELECTRICITY_ENERGY_PRICE_DAY': ELECTRICITY_ENERGY_PRICE_DAY,
        'ELECTRICITY_ENERGY_PRICE_NIGHT': ELECTRICITY_ENERGY_PRICE_NIGHT,
        'NIGHT_RATE_START': NIGHT_RATE_START,
        'NIGHT_RATE_END': NIGHT_RATE_END,
        'electricity_price_interval': electricity_price_interval,
        'is_night_rate_interval': is_night_rate_interval,
        'ELECTRICITY_DEMAND_CHARGE': ELECTRICITY_DEMAND_CHARGE,
        'ELECTRICITY_BASE_FEE': ELECTRICITY_BASE_FEE,
        'DIESEL_PRICE': DIESEL_PRICE,
        'TOLL_RATE': TOLL_RATE,
        'GRID_MAX_POWER_BASE': GRID_MAX_POWER_BASE,
        'GRID_UPGRADE_POWER': GRID_UPGRADE_POWER,
        'GRID_UPGRADE_COST': GRID_UPGRADE_COST,
        'STORAGE_CAPEX_POWER': STORAGE_CAPEX_POWER,
        'STORAGE_CAPEX_CAPACITY': STORAGE_CAPEX_CAPACITY,
        'STORAGE_OPEX_RATE': STORAGE_OPEX_RATE,
        'STORAGE_DOD': STORAGE_DOD,
        'CO2_DIESEL_PER_LITER': CO2_DIESEL_PER_LITER,
        'CO2_ELECTRICITY_PER_KWH': CO2_ELECTRICITY_PER_KWH,
        'MAX_CHARGERS': MAX_CHARGERS,
        'MAX_ETRUCKS': MAX_ETRUCKS,
        'BIG_M': BIG_M,
        # Calculated values
        'num_chargers_purchased': num_chargers_purchased,
        'total_spots_val': total_spots_val,
        'max_inst': max_inst,
        'peak_actual': peak_actual,
        'grid_upgrade_active': grid_upgrade_active,
        'grid_max_power_value': grid_max_power_value,
        'storage_power_value': storage_power_value,
        'storage_capacity_value': storage_capacity_value,
        'storage_active': storage_active,
        'peak_grid_import_value': peak_grid_import_value,
        'peak_reduction': peak_reduction,
        'peak_cost_final': peak_cost_final,
        'fix_total': fix_total,
        'charger_total': charger_total,
        'storage_total': storage_total,
        'storage_opex': storage_opex,
        'GRID_MAX': GRID_MAX,
        'GRID_IMPORT_MEAN': GRID_IMPORT_MEAN,
        'DIESEL_FUEL_OPTIMIZED': DIESEL_FUEL_OPTIMIZED,
        'DIESEL_TOLL_OPTIMIZED': DIESEL_TOLL_OPTIMIZED,
        'DIESEL_VAR_OPTIMIZED': DIESEL_VAR_OPTIMIZED,
        'DIESEL_FUEL_ALL': DIESEL_FUEL_ALL,
        'DIESEL_TOLL_ALL': DIESEL_TOLL_ALL,
        'DIESEL_VAR_ALL': DIESEL_VAR_ALL,
        # Electricity cost by day and night
        'daytime_energy': daytime_energy,
        'night_energy': night_energy,
        'total_grid_import_energy': total_grid_import_energy,
        'daytime_cost_year': daytime_cost_year,
        'night_cost_year': night_cost_year,
        'electricity_cost_year': electricity_cost_year,
        'night_tariff_savings': night_tariff_savings,
        # Solar plant
        'pv_active': pv_active,
        'pv_capacity_value': pv_capacity_value,
        'pv_generation_profile': pv_generation_profile,
        'pv_self_consumption_profile': pv_self_consumption_profile,
        'pv_feed_in_profile': pv_feed_in_profile,
        'pv_to_storage_profile': pv_to_storage_profile,
        'pv_generation_day': pv_generation_day,
        'pv_self_consumption_day': pv_self_consumption_day,
        'pv_feed_in_day': pv_feed_in_day,
        'pv_to_storage_day': pv_to_storage_day,
        'pv_generation_year': pv_generation_year,
        'pv_self_consumption_year': pv_self_consumption_year,
        'pv_feed_in_year': pv_feed_in_year,
        'pv_self_consumption_rate': pv_self_consumption_rate,
        'pv_cost_total': pv_cost_total,
        'pv_feed_in_revenue': pv_feed_in_revenue,
        'pv_self_consumption_savings': pv_self_consumption_savings,
        'pv_net_savings': pv_net_savings,
        'PV_FEED_IN_TARIFF': PV_FEED_IN_TARIFF,
        'PV_CAPEX_ANNUITY': PV_CAPEX_ANNUITY,
        'PV_OPEX_RATE': PV_OPEX_RATE,
        'PV_YIELD_KWH_PER_KWP': PV_YIELD_KWH_PER_KWP,
        'pv_output_factor': pv_output_factor,
    }

    # Create the CSV exports
    csv_errors = create_csv_exports(data)
    if csv_errors:
        print(f"\n*** {len(csv_errors)} CSV export errors occurred ***")

    # Create the dashboards
    dashboard_errors = create_dashboards(data)
    if dashboard_errors:
        print(f"\n*** {len(dashboard_errors)} dashboard errors occurred ***")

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
