# =============================================================================
# CSV EXPORT MODULE
# =============================================================================
# This module writes all optimization results to CSV files.
# It is called by optimize.py.
# =============================================================================

import pandas as pd
import numpy as np
import os
from gurobipy import GRB

# Path to the script folder and the CSV folder
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_DIR = os.path.join(SCRIPT_DIR, 'csv_exports')


def create_csv_exports(data):
    """
    Create all CSV exports from the optimization results.

    Parameters:
    -----------
    data : dict
        Dictionary with all required variables from the optimization.

    Returns:
    --------
    list : List of errors (empty if everything succeeded)
    """

    # =============================================================================
    # READ THE VARIABLES FROM THE DATA DICTIONARY
    # =============================================================================

    # Gurobi model
    model = data['model']

    # Tours and their number
    routes = data['routes']
    n = data['n']

    # Fleet
    truck_counts = data['truck_counts']
    active_slots = data['active_slots']
    truck_data = data['truck_data']
    TRUCK_TYPES = data['TRUCK_TYPES']
    ETRUCK_TYPES = data['ETRUCK_TYPES']

    # Chargers
    charger_data = data['charger_data']
    CHARGER_TYPES = data['CHARGER_TYPES']

    # Profiles
    grid_profile = data['grid_profile']
    grid_import_profile = data['grid_import_profile']
    storage_soc_profile = data['storage_soc_profile']
    storage_charge_profile = data['storage_charge_profile']
    storage_discharge_profile = data['storage_discharge_profile']

    # Decision variables
    z = data['z']
    charger_type_at_pos = data['charger_type_at_pos']
    w = data['w']
    at_depot = data['at_depot']
    at_spot = data['at_spot']
    on_any_tour = data['on_any_tour']

    # Cost and energy
    fix_costs = data['fix_costs']
    var_costs = data['var_costs']
    energy_consumption = data['energy_consumption']
    route_feasible_etruck = data['route_feasible_etruck']

    # Time
    time_labels = data['time_labels']
    is_night_interval = data['is_night_interval']

    # Constants
    TIME_INTERVALS = data['TIME_INTERVALS']
    OPERATING_DAYS = data['OPERATING_DAYS']
    INTERVAL_HOURS = data['INTERVAL_HOURS']
    NIGHT_START = data['NIGHT_START']
    NIGHT_END = data['NIGHT_END']
    ELECTRICITY_ENERGY_PRICE_DAY = data['ELECTRICITY_ENERGY_PRICE_DAY']
    ELECTRICITY_ENERGY_PRICE_NIGHT = data['ELECTRICITY_ENERGY_PRICE_NIGHT']
    NIGHT_RATE_START = data['NIGHT_RATE_START']
    NIGHT_RATE_END = data['NIGHT_RATE_END']
    electricity_price_interval = data['electricity_price_interval']
    is_night_rate_interval = data['is_night_rate_interval']
    ELECTRICITY_DEMAND_CHARGE = data['ELECTRICITY_DEMAND_CHARGE']
    ELECTRICITY_BASE_FEE = data['ELECTRICITY_BASE_FEE']
    DIESEL_PRICE = data['DIESEL_PRICE']
    TOLL_RATE = data['TOLL_RATE']
    GRID_MAX_POWER_BASE = data['GRID_MAX_POWER_BASE']
    GRID_UPGRADE_POWER = data['GRID_UPGRADE_POWER']
    GRID_UPGRADE_COST = data['GRID_UPGRADE_COST']
    STORAGE_CAPEX_POWER = data['STORAGE_CAPEX_POWER']
    STORAGE_CAPEX_CAPACITY = data['STORAGE_CAPEX_CAPACITY']
    STORAGE_OPEX_RATE = data['STORAGE_OPEX_RATE']
    STORAGE_DOD = data['STORAGE_DOD']
    CO2_DIESEL_PER_LITER = data['CO2_DIESEL_PER_LITER']
    CO2_ELECTRICITY_PER_KWH = data['CO2_ELECTRICITY_PER_KWH']
    MAX_CHARGERS = data['MAX_CHARGERS']
    MAX_ETRUCKS = data['MAX_ETRUCKS']
    BIG_M = data['BIG_M']

    # Calculated values
    num_chargers_purchased = data['num_chargers_purchased']
    total_spots_val = data['total_spots_val']
    max_inst = data['max_inst']
    peak_actual = data['peak_actual']
    grid_upgrade_active = data['grid_upgrade_active']
    grid_max_power_value = data['grid_max_power_value']
    storage_power_value = data['storage_power_value']
    storage_capacity_value = data['storage_capacity_value']
    peak_grid_import_value = data['peak_grid_import_value']
    peak_reduction = data['peak_reduction']
    peak_cost_final = data['peak_cost_final']
    fix_total = data['fix_total']
    charger_total = data['charger_total']
    storage_total = data['storage_total']
    storage_opex = data['storage_opex']
    GRID_MAX = data['GRID_MAX']
    GRID_IMPORT_MEAN = data['GRID_IMPORT_MEAN']
    DIESEL_FUEL_OPTIMIZED = data['DIESEL_FUEL_OPTIMIZED']
    DIESEL_TOLL_OPTIMIZED = data['DIESEL_TOLL_OPTIMIZED']

    # Electricity cost by day and night
    daytime_energy = data['daytime_energy']
    night_energy = data['night_energy']
    total_grid_import_energy = data['total_grid_import_energy']
    daytime_cost_year = data['daytime_cost_year']
    night_cost_year = data['night_cost_year']
    electricity_cost_year = data['electricity_cost_year']
    night_tariff_savings = data['night_tariff_savings']

    # Solar plant
    pv_active = data.get('pv_active', False)
    pv_capacity_value = data.get('pv_capacity_value', 0)
    pv_generation_profile = data.get('pv_generation_profile', [0] * TIME_INTERVALS)
    pv_self_consumption_profile = data.get('pv_self_consumption_profile', [0] * TIME_INTERVALS)
    pv_feed_in_profile = data.get('pv_feed_in_profile', [0] * TIME_INTERVALS)
    pv_to_storage_profile = data.get('pv_to_storage_profile', [0] * TIME_INTERVALS)
    pv_generation_day = data.get('pv_generation_day', 0)
    pv_self_consumption_day = data.get('pv_self_consumption_day', 0)
    pv_feed_in_day = data.get('pv_feed_in_day', 0)
    pv_to_storage_day = data.get('pv_to_storage_day', 0)
    pv_generation_year = data.get('pv_generation_year', 0)
    pv_self_consumption_year = data.get('pv_self_consumption_year', 0)
    pv_feed_in_year = data.get('pv_feed_in_year', 0)
    pv_self_consumption_rate = data.get('pv_self_consumption_rate', 0)
    pv_cost_total = data.get('pv_cost_total', 0)
    pv_feed_in_revenue = data.get('pv_feed_in_revenue', 0)
    pv_self_consumption_savings = data.get('pv_self_consumption_savings', 0)
    pv_net_savings = data.get('pv_net_savings', 0)
    PV_FEED_IN_TARIFF = data.get('PV_FEED_IN_TARIFF', 0.07)
    PV_YIELD_KWH_PER_KWP = data.get('PV_YIELD_KWH_PER_KWP', 950)

    # =============================================================================
    # CREATE THE CSV FOLDER (if it does not exist)
    # =============================================================================
    if not os.path.exists(CSV_DIR):
        os.makedirs(CSV_DIR)
        print(f"CSV folder created: {CSV_DIR}")

    # =============================================================================
    # START THE CSV EXPORT
    # =============================================================================

    print(f"\n{'='*80}")
    print("CREATING DETAILED CSV EXPORTS")
    print(f"{'='*80}")

    # List of CSV export errors
    csv_errors = []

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
                'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost', 'Cost',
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
                'Grid_Upgrade_Cost_EUR_Year', 'Energy_Cost_Daytime_Electricity_EUR_Year', 'Energy_Cost_Night_Rate_Electricity_EUR_Year', 'Energy_Cost_Diesel_EUR_Year',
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
                daytime_cost_year,
                night_cost_year,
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
                'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year',
                # KPIs
                'EUR/year', 'EUR/kWh', 'EUR/km', 'kWh/km', '%', 'kW'
            ]
        }
        df_summary = pd.DataFrame(summary_data)
        df_summary.to_csv(os.path.join(CSV_DIR, 'export_01_executive_summary.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
            # PV
            'PV_Generation_kW': pv_generation_profile if pv_active else [0] * TIME_INTERVALS,
            'PV_Self_Consumption_kW': pv_self_consumption_profile if pv_active else [0] * TIME_INTERVALS,
            'PV_Feed_In_kW': pv_feed_in_profile if pv_active else [0] * TIME_INTERVALS,
            'PV_to_Storage_kW': pv_to_storage_profile if pv_active else [0] * TIME_INTERVALS,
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
        df_timeseries.to_csv(os.path.join(CSV_DIR, 'export_02_time_series.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 2: export_02_time_series.csv created")
    except Exception as e:
        csv_errors.append(('Export 2', str(e)))
        print(f"  Export 2: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 3: ELECTRIC TRUCK DETAILS - full analysis per electric truck
    # -------------------------------------------------------------------------
    try:
        # Total energy consumption of all electric trucks (for the proportional electricity cost)
        total_energy_etrucks = sum(
            sum(energy_consumption[j][slot_data['type']] for j in slot_data['tours'])
            for slot_data in active_slots
        )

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
                # Cost (electricity cost in proportion to energy consumption because of the day/night tariff)
                'CAPEX_EUR_Year': truck_data[et]['capex_yearly'],
                'OPEX_EUR_Year': truck_data[et]['opex_yearly'],
                'GHG_Quota_Credit_EUR_Year': truck_data[et].get('ghg_credit_yearly', 0),
                'Fixed_Cost_Net_EUR_Year': fix_costs[et],
                # Electricity cost = share of the total consumption * total electricity cost (day/night tariff)
                'Electricity_Cost_EUR_Year': (energy_used / total_energy_etrucks * electricity_cost_year) if total_energy_etrucks > 0 else 0,
                'Total_Cost_Truck_EUR_Year': fix_costs[et] + ((energy_used / total_energy_etrucks * electricity_cost_year) if total_energy_etrucks > 0 else 0)
            })
        df_etrucks = pd.DataFrame(etruck_details)
        df_etrucks.to_csv(os.path.join(CSV_DIR, 'export_03_electric_truck_details.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        df_chargers.to_csv(os.path.join(CSV_DIR, 'export_05_chargers.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        df_spots.to_csv(os.path.join(CSV_DIR, 'export_06_spot_occupancy.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        df_fleet.to_csv(os.path.join(CSV_DIR, 'export_07_fleet.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        df_storage.to_csv(os.path.join(CSV_DIR, 'export_08_storage_analysis.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 8: export_08_storage_analysis.csv created")
    except Exception as e:
        csv_errors.append(('Export 8', str(e)))
        print(f"  Export 8: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 9: COST BREAKDOWN - detailed by category
    # -------------------------------------------------------------------------
    try:
        costs = []

        # Electric truck cost in detail - consistent with the objective function (day/night tariff)
        for slot_data in active_slots:
            et = slot_data['type']
            # Electricity cost in proportion to energy consumption (the day/night tariff applies to the grid import)
            energy_slot = sum(energy_consumption[t][et] for t in slot_data['tours'])
            electricity_cost_slot = (energy_slot / total_energy_etrucks * electricity_cost_year) if total_energy_etrucks > 0 else 0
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
                'Subcategory': 'Electricity cost (day/night tariff)',
                'Detail': f'Slot {slot_data["slot"]} ({et}) - proportional share',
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
        # Energy cost split into day and night
        costs.append({
            'Category': 'Electricity',
            'Subcategory': 'Energy cost (daytime electricity)',
            'Detail': f'{daytime_energy:.1f} kWh/day x {ELECTRICITY_ENERGY_PRICE_DAY:.2f} EUR/kWh x {OPERATING_DAYS} days',
            'Amount_EUR_Year': daytime_cost_year,
            'Share_Percent': daytime_cost_year / model.objVal * 100 if model.objVal > 0 else 0
        })
        costs.append({
            'Category': 'Electricity',
            'Subcategory': 'Energy cost (night-rate electricity)',
            'Detail': f'{night_energy:.1f} kWh/day x {ELECTRICITY_ENERGY_PRICE_NIGHT:.2f} EUR/kWh x {OPERATING_DAYS} days',
            'Amount_EUR_Year': night_cost_year,
            'Share_Percent': night_cost_year / model.objVal * 100 if model.objVal > 0 else 0
        })
        if night_tariff_savings > 0:
            costs.append({
                'Category': 'Electricity',
                'Subcategory': 'Savings from night tariff',
                'Detail': f'vs. constant {ELECTRICITY_ENERGY_PRICE_DAY:.2f} EUR/kWh',
                'Amount_EUR_Year': -night_tariff_savings,  # Negative = savings
                'Share_Percent': -night_tariff_savings / model.objVal * 100 if model.objVal > 0 else 0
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

        # Solar plant
        if pv_active:
            costs.append({
                'Category': 'Solar plant',
                'Subcategory': 'Cost (annuity + OPEX)',
                'Detail': f'{pv_capacity_value:.0f} kWp',
                'Amount_EUR_Year': pv_cost_total,
                'Share_Percent': pv_cost_total / model.objVal * 100 if model.objVal > 0 else 0
            })
            costs.append({
                'Category': 'Solar plant',
                'Subcategory': 'Feed-in revenue',
                'Detail': f'{pv_feed_in_year:.0f} kWh/year x {PV_FEED_IN_TARIFF:.2f} EUR/kWh',
                'Amount_EUR_Year': -pv_feed_in_revenue,  # Negative = revenue
                'Share_Percent': -pv_feed_in_revenue / model.objVal * 100 if model.objVal > 0 else 0
            })

        df_costs = pd.DataFrame(costs)
        df_costs.to_csv(os.path.join(CSV_DIR, 'export_09_cost_breakdown.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        # Electricity cost (day/night tariff)
        params.append({'Category': 'Electricity', 'Parameter': 'ELECTRICITY_ENERGY_PRICE_DAY', 'Value': ELECTRICITY_ENERGY_PRICE_DAY, 'Unit': 'EUR/kWh', 'Description': 'Daytime electricity (06:00-22:00)'})
        params.append({'Category': 'Electricity', 'Parameter': 'ELECTRICITY_ENERGY_PRICE_NIGHT', 'Value': ELECTRICITY_ENERGY_PRICE_NIGHT, 'Unit': 'EUR/kWh', 'Description': 'Night-rate electricity (22:00-06:00)'})
        params.append({'Category': 'Electricity', 'Parameter': 'NIGHT_RATE_START', 'Value': NIGHT_RATE_START, 'Unit': 'interval', 'Description': 'Start of night-rate electricity (22:00)'})
        params.append({'Category': 'Electricity', 'Parameter': 'NIGHT_RATE_END', 'Value': NIGHT_RATE_END, 'Unit': 'interval', 'Description': 'End of night-rate electricity (06:00)'})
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
        params.append({'Category': 'Storage', 'Parameter': 'STORAGE_DOD', 'Value': STORAGE_DOD, 'Unit': 'fraction', 'Description': 'Max. depth of discharge (DoD)'})
        # CO2
        params.append({'Category': 'CO2', 'Parameter': 'CO2_DIESEL_PER_LITER', 'Value': CO2_DIESEL_PER_LITER, 'Unit': 'kg/liter', 'Description': 'CO2 emissions per liter of diesel'})
        params.append({'Category': 'CO2', 'Parameter': 'CO2_ELECTRICITY_PER_KWH', 'Value': CO2_ELECTRICITY_PER_KWH, 'Unit': 'kg/kWh', 'Description': 'CO2 emissions per kWh of electricity'})
        # Limits
        params.append({'Category': 'Limits', 'Parameter': 'MAX_CHARGERS', 'Value': MAX_CHARGERS, 'Unit': 'units', 'Description': 'Max. number of chargers'})
        params.append({'Category': 'Limits', 'Parameter': 'MAX_ETRUCKS', 'Value': MAX_ETRUCKS, 'Unit': 'units', 'Description': 'Max. number of electric truck slots'})
        params.append({'Category': 'Limits', 'Parameter': 'BIG_M', 'Value': BIG_M, 'Unit': '-', 'Description': 'Big-M constant for linearization'})

        df_params = pd.DataFrame(params)
        df_params.to_csv(os.path.join(CSV_DIR, 'export_10_parameters.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        df_hourly.to_csv(os.path.join(CSV_DIR, 'export_11_hourly_aggregation.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        df_chaining.to_csv(os.path.join(CSV_DIR, 'export_12_tour_chains.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 12: export_12_tour_chains.csv created")
    except Exception as e:
        csv_errors.append(('Export 12', str(e)))
        print(f"  Export 12: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 13: COMPARISON OF THE DIESEL-ONLY FLEET AND THE OPTIMIZED MIXED FLEET
    # -------------------------------------------------------------------------
    try:
        # DIESEL-ONLY FLEET (baseline without optimization)
        diesel_fix_total = n * fix_costs['Diesel']
        diesel_var_total = sum(var_costs[i]['Diesel'] for i in range(n))
        diesel_co2_total = sum(routes[i]['distance_total'] for i in range(n)) * OPERATING_DAYS / 100 * truck_data['Diesel']['avg_diesel_per_100km'] * CO2_DIESEL_PER_LITER / 1000

        # OPTIMIZED MIXED FLEET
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

        # CO2 of the optimized fleet
        opt_co2_etruck = sum(sum(s['power']) * INTERVAL_HOURS for s in active_slots) * OPERATING_DAYS * CO2_ELECTRICITY_PER_KWH / 1000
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
        df_comparison.to_csv(os.path.join(CSV_DIR, 'export_13_diesel_vs_electric.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 13: export_13_diesel_vs_electric.csv created")
    except Exception as e:
        csv_errors.append(('Export 13', str(e)))
        print(f"  Export 13: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 14: FEASIBILITY MATRIX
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
        df_feasibility.to_csv(os.path.join(CSV_DIR, 'export_14_feasibility_matrix.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 14: export_14_feasibility_matrix.csv created")
    except Exception as e:
        csv_errors.append(('Export 14', str(e)))
        print(f"  Export 14: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 15: ENERGY BALANCE PER ELECTRIC TRUCK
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
        df_energy_balance.to_csv(os.path.join(CSV_DIR, 'export_15_energy_balance_per_truck.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 15: export_15_energy_balance_per_truck.csv created")
    except Exception as e:
        csv_errors.append(('Export 15', str(e)))
        print(f"  Export 15: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 16: CO2 ANALYSIS
    # -------------------------------------------------------------------------
    try:
        co2_analysis = []

        # DIESEL-ONLY FLEET (baseline)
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

        # OPTIMIZED MIXED FLEET - share of the electric trucks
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

        # OPTIMIZED MIXED FLEET - share of the diesel trucks
        opt_diesel_km_day_csv16 = sum(routes[i]['distance_total'] * w[i, 'Diesel'].X for i in range(n))
        opt_diesel_liters_day = opt_diesel_km_day_csv16 / 100 * truck_data['Diesel']['avg_diesel_per_100km']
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

        # TOTAL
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

        # SAVINGS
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
            'CO2_per_Year_t': co2_savings_percent
        })

        df_co2 = pd.DataFrame(co2_analysis)
        df_co2.to_csv(os.path.join(CSV_DIR, 'export_16_co2_analysis.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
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
        df_opt_stats.to_csv(os.path.join(CSV_DIR, 'export_17_optimization_statistics.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 17: export_17_optimization_statistics.csv created")
    except Exception as e:
        csv_errors.append(('Export 17', str(e)))
        print(f"  Export 17: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 18: MANAGEMENT SUMMARY
    # -------------------------------------------------------------------------
    try:
        # Calculate the baseline values
        diesel_fix_total = n * fix_costs['Diesel']
        diesel_var_total = sum(var_costs[i]['Diesel'] for i in range(n))
        diesel_liters_day = sum(routes[i]['distance_total'] for i in range(n)) / 100 * truck_data['Diesel']['avg_diesel_per_100km']
        co2_diesel_baseline_day = diesel_liters_day * CO2_DIESEL_PER_LITER

        # Optimized fleet
        etruck_kwh_day = sum(grid_profile) * INTERVAL_HOURS
        co2_etruck_day = etruck_kwh_day * CO2_ELECTRICITY_PER_KWH
        opt_diesel_km_day = sum(routes[i]['distance_total'] * w[i, 'Diesel'].X for i in range(n))
        opt_diesel_liters_day = opt_diesel_km_day / 100 * truck_data['Diesel']['avg_diesel_per_100km']
        co2_diesel_opt_day = opt_diesel_liters_day * CO2_DIESEL_PER_LITER
        co2_opt_total_day = co2_etruck_day + co2_diesel_opt_day
        co2_savings_day = co2_diesel_baseline_day - co2_opt_total_day
        co2_savings_year = co2_savings_day * OPERATING_DAYS
        co2_savings_percent = co2_savings_year / (co2_diesel_baseline_day * OPERATING_DAYS) * 100 if co2_diesel_baseline_day > 0 else 0

        num_etrucks_mgmt = sum(truck_counts.get(et, 0) for et in ETRUCK_TYPES)
        num_diesel_mgmt = truck_counts.get('Diesel', 0)
        num_trucks_mgmt = num_etrucks_mgmt + num_diesel_mgmt
        co2_savings_mgmt = co2_savings_year / 1000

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
        df_management.to_csv(os.path.join(CSV_DIR, 'export_18_management_summary.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
        print("  CSV 18: export_18_management_summary.csv created")
    except Exception as e:
        csv_errors.append(('Export 18', str(e)))
        print(f"  Export 18: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 19: SOLAR PLANT OVERVIEW
    # -------------------------------------------------------------------------
    try:
        if pv_active:
            pv_summary = {
                'Metric': [
                    'PV capacity',
                    'Estimated roof area',
                    'Specific yield',
                    'Generation per day',
                    'Generation per year',
                    'Self-consumption per day',
                    'Self-consumption per year',
                    'Self-consumption rate',
                    'Feed-in per day',
                    'Feed-in per year',
                    'Into storage per day',
                    'PV cost (annuity + OPEX)',
                    'Feed-in revenue',
                    'Savings from self-consumption',
                    'Net savings'
                ],
                'Value': [
                    pv_capacity_value,
                    pv_capacity_value * 7,  # ~7 m²/kWp
                    PV_YIELD_KWH_PER_KWP,
                    pv_generation_day,
                    pv_generation_year,
                    pv_self_consumption_day,
                    pv_self_consumption_year,
                    pv_self_consumption_rate,
                    pv_feed_in_day,
                    pv_feed_in_year,
                    pv_to_storage_day,
                    pv_cost_total,
                    pv_feed_in_revenue,
                    pv_self_consumption_savings,
                    pv_net_savings
                ],
                'Unit': [
                    'kWp', 'm²', 'kWh/kWp/year', 'kWh', 'kWh', 'kWh', 'kWh', '%',
                    'kWh', 'kWh', 'kWh', 'EUR/year', 'EUR/year', 'EUR/year', 'EUR/year'
                ]
            }
            df_pv_summary = pd.DataFrame(pv_summary)
            df_pv_summary.to_csv(os.path.join(CSV_DIR, 'export_19_pv_summary.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
            print("  CSV 19: export_19_pv_summary.csv created")
        else:
            print("  CSV 19: Skipped (no solar plant)")
    except Exception as e:
        csv_errors.append(('Export 19', str(e)))
        print(f"  Export 19: ERROR - {e}")

    # -------------------------------------------------------------------------
    # CSV 20: PV PROFILE OVER THE DAY
    # -------------------------------------------------------------------------
    try:
        if pv_active:
            pv_profile_data = {
                'Interval': list(range(TIME_INTERVALS)),
                'Time': time_labels,
                'PV_Generation_kW': pv_generation_profile,
                'PV_Self_Consumption_kW': pv_self_consumption_profile,
                'PV_Feed_In_kW': pv_feed_in_profile,
                'PV_to_Storage_kW': pv_to_storage_profile,
                'Charging_Load_kW': grid_profile,
                'Grid_Import_kW': grid_import_profile
            }
            df_pv_profile = pd.DataFrame(pv_profile_data)
            df_pv_profile.to_csv(os.path.join(CSV_DIR, 'export_20_pv_profile.csv'), index=False, sep=';', encoding='utf-8-sig', float_format='%.2f')
            print("  CSV 20: export_20_pv_profile.csv created")
        else:
            print("  CSV 20: Skipped (no solar plant)")
    except Exception as e:
        csv_errors.append(('Export 20', str(e)))
        print(f"  Export 20: ERROR - {e}")

    # -------------------------------------------------------------------------
    # FINAL SUMMARY
    # -------------------------------------------------------------------------
    num_exports = 20 if pv_active else 18
    print(f"\n{'='*80}")
    print(f"CSV EXPORTS 1 TO {num_exports} COMPLETED")
    print(f"{'='*80}")

    if csv_errors:
        print(f"\n{len(csv_errors)} CSV exports with errors:")
        for exp_name, error_msg in csv_errors:
            print(f"  - {exp_name}: {error_msg}")

    return csv_errors
