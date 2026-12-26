# =============================================================================
# DASHBOARD MODULE
# =============================================================================
# This module creates all charts and dashboards for the optimization.
# It is called by optimize.py.
# =============================================================================

import matplotlib.pyplot as plt
import numpy as np
import os
from matplotlib.patches import Patch
from matplotlib.colors import ListedColormap

# Fonts of all charts: the first installed font of each list is used
plt.rcParams['font.sans-serif'] = ['Segoe UI', 'Helvetica Neue', 'Arial', 'DejaVu Sans']
plt.rcParams['font.monospace'] = ['Consolas', 'Menlo', 'DejaVu Sans Mono']

# Path to the script folder and the dashboards folder
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DASHBOARD_DIR = os.path.join(SCRIPT_DIR, 'dashboards')


def create_dashboards(data):
    """
    Create all dashboards and charts from the optimization results.

    Parameters:
    -----------
    data : dict
        Dictionary with all required variables from the optimization.

    Returns:
    --------
    list : List of errors (empty if everything succeeded)
    """

    # =============================================================================
    # CREATE THE DASHBOARDS FOLDER (if it does not exist)
    # =============================================================================
    if not os.path.exists(DASHBOARD_DIR):
        os.makedirs(DASHBOARD_DIR)
        print(f"Dashboards folder created: {DASHBOARD_DIR}")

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
    num_trucks_type = data['num_trucks_type']

    # Chargers
    charger_data = data['charger_data']
    CHARGER_TYPES = data['CHARGER_TYPES']
    charger_type_at_pos = data['charger_type_at_pos']
    spot_info = data['spot_info']

    # Profiles
    grid_profile = data['grid_profile']
    grid_import_profile = data['grid_import_profile']
    storage_soc_profile = data['storage_soc_profile']
    storage_charge_profile = data['storage_charge_profile']
    storage_discharge_profile = data['storage_discharge_profile']

    # Decision variables
    z = data['z']
    w = data['w']
    at_depot = data['at_depot']
    at_spot = data['at_spot']
    on_any_tour = data['on_any_tour']
    tour_active = data['tour_active']

    # Cost and energy
    fix_costs = data['fix_costs']
    var_costs = data['var_costs']
    energy_consumption = data['energy_consumption']
    fuel_costs = data['fuel_costs']
    toll_costs = data['toll_costs']
    energy_cost_total = data['energy_cost_total']
    peak_cost_total = data['peak_cost_total']
    etruck_cost_total = data['etruck_cost_total']

    # Time
    time_labels = data['time_labels']
    is_night_interval = data['is_night_interval']

    # Constants
    TIME_INTERVALS = data['TIME_INTERVALS']
    OPERATING_DAYS = data['OPERATING_DAYS']
    INTERVAL_HOURS = data['INTERVAL_HOURS']
    DAY_START = data['DAY_START']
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

    # Calculated values
    num_chargers_purchased = data['num_chargers_purchased']
    total_spots_val = data['total_spots_val']
    max_inst = data['max_inst']
    peak_actual = data['peak_actual']
    grid_upgrade_active = data['grid_upgrade_active']
    grid_max_power_value = data['grid_max_power_value']
    storage_power_value = data['storage_power_value']
    storage_capacity_value = data['storage_capacity_value']
    storage_active = data['storage_active']
    peak_grid_import_value = data['peak_grid_import_value']
    peak_reduction = data['peak_reduction']
    charger_total = data['charger_total']
    storage_total = data['storage_total']
    GRID_MAX = data['GRID_MAX']
    GRID_IMPORT_MEAN = data['GRID_IMPORT_MEAN']
    DIESEL_VAR_OPTIMIZED = data['DIESEL_VAR_OPTIMIZED']
    DIESEL_FUEL_OPTIMIZED = data['DIESEL_FUEL_OPTIMIZED']
    DIESEL_TOLL_OPTIMIZED = data['DIESEL_TOLL_OPTIMIZED']
    DIESEL_VAR_ALL = data['DIESEL_VAR_ALL']
    DIESEL_FUEL_ALL = data['DIESEL_FUEL_ALL']
    DIESEL_TOLL_ALL = data['DIESEL_TOLL_ALL']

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
    PV_CAPEX_ANNUITY = data.get('PV_CAPEX_ANNUITY', 60)
    PV_OPEX_RATE = data.get('PV_OPEX_RATE', 0.015)
    PV_YIELD_KWH_PER_KWP = data.get('PV_YIELD_KWH_PER_KWP', 950)

    # =============================================================================
    # HELPER FUNCTIONS AND CONSTANTS
    # =============================================================================

    # Chart parameters
    FIGURE_DPI = 150
    PIE_EXPLODE = 0.02
    YLIM_FACTOR = 1.2
    TICK_POSITIONS = [i * 4 for i in range(25)]
    TICK_LABELS = [f"{i:02d}:00" for i in range(25)]

    # Colors of the spots (the same in all dashboards)
    SPOT_COLORS = {
        0: '#1f77b4',  # Spot 1 - Blue
        1: '#ff7f0e',  # Spot 2 - Orange
        2: '#2ca02c',  # Spot 3 - Green
        3: '#d62728',  # Spot 4 - Red
        4: '#9467bd',  # Spot 5 - Purple
        5: '#8c564b',  # Spot 6 - Brown
    }

    def set_time_axis(ax):
        """Set the x-axis to times of day (00:00 to 24:00)."""
        ax.set_xticks(TICK_POSITIONS)
        ax.set_xticklabels(TICK_LABELS, rotation=45, ha='right', fontsize=9)

    def save_dashboard(fig, filename, dpi=FIGURE_DPI):
        """Save a dashboard as a PNG file in the dashboards folder."""
        plt.tight_layout()
        filepath = os.path.join(DASHBOARD_DIR, filename)
        plt.savefig(filepath, dpi=dpi, bbox_inches='tight')
        plt.close(fig)

    def handle_dashboard_error(name, error, errors_list):
        """Handle a dashboard error."""
        errors_list.append((name, str(error)))
        print(f"  {name}: ERROR - {error}")
        plt.close('all')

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
            plt.savefig(os.path.join(DASHBOARD_DIR, f'dashboard_01_{idx+1}_soc_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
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
            plt.savefig(os.path.join(DASHBOARD_DIR, f'dashboard_02_{idx+1}_power_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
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
            plt.savefig(os.path.join(DASHBOARD_DIR, f'dashboard_03_{idx+1}_spots_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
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
            plt.savefig(os.path.join(DASHBOARD_DIR, f'dashboard_04_{idx+1}_tours_slot{i}.png'), dpi=150, bbox_inches='tight')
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
            plt.savefig(os.path.join(DASHBOARD_DIR, f'dashboard_05_{idx+1}_combined_slot{slot_data["slot"]}.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_06_depot_all_soc.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_07_depot_stacked_power.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_08_depot_spots_timeline.png'), dpi=150, bbox_inches='tight')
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
            plt.savefig(os.path.join(DASHBOARD_DIR, f'dashboard_09_charger_{k+1}.png'), dpi=150, bbox_inches='tight')
            plt.close()
        print(f"  Dashboard 9: Charger usage for {num_chargers_purchased} charger positions created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 9', str(e)))
        print(f"  Dashboard 9: ERROR - {e}")
        plt.close('all')

    # -------------------------------------------------------------------------
    # DASHBOARD 10: Electricity demand of the electric truck fleet over the day
    # Shows the charging power of all electric trucks over the day (incl. PV if active)
    # -------------------------------------------------------------------------
    try:
        # Number of subplots depends on storage and PV
        num_subplots = 1
        if storage_active:
            num_subplots = 2
        if pv_active and storage_active:
            num_subplots = 3
        elif pv_active:
            num_subplots = 2

        if num_subplots == 3:
            fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(16, 16), sharex=True)
        elif num_subplots == 2:
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 12), sharex=True)
        else:
            fig, ax1 = plt.subplots(figsize=(16, 8))

        # Top subplot: charging power over the day
        ax1.fill_between(range(TIME_INTERVALS), grid_profile, alpha=0.4, color='#2196F3',
                        label=f'E-Truck charging power ({len(active_slots)} vehicles)')
        ax1.plot(range(TIME_INTERVALS), grid_profile, '#1565C0', linewidth=2)

        # Show the PV generation (if active)
        if pv_active:
            ax1.fill_between(range(TIME_INTERVALS), pv_generation_profile, alpha=0.3, color='#FFD700',
                            label=f'PV generation ({pv_capacity_value:.0f} kWp)')
            ax1.plot(range(TIME_INTERVALS), pv_generation_profile, '#FFA500', linewidth=2)

        # Only with storage: show a separate line for the grid import
        if storage_active or pv_active:
            ax1.fill_between(range(TIME_INTERVALS), grid_import_profile, alpha=0.3, color='#4CAF50',
                            label='Actual grid import (after storage/PV)')
            ax1.plot(range(TIME_INTERVALS), grid_import_profile, '#2E7D32', linewidth=2)
            ax1.axhline(y=GRID_MAX, color='#1565C0', linestyle='--', linewidth=1.5, alpha=0.7,
                       label=f'Max. charging power: {GRID_MAX:.2f} kW')
            ax1.axhline(y=peak_grid_import_value, color='#2E7D32', linestyle='--', linewidth=2,
                       label=f'Max. grid import (for the demand charge): {peak_grid_import_value:.2f} kW')
        else:
            # Without storage and PV: charging power = grid import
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
        if storage_active and pv_active:
            info_text = f"""WHAT DOES THIS CHART SHOW?
Blue area: charging power of all E-Trucks → electricity the trucks need for charging
Yellow area: PV generation ({pv_capacity_value:.0f} kWp) → directly reduces the grid import
Green area: actual grid import → after subtracting storage discharge AND PV self-consumption
Peak reduction: {GRID_MAX - peak_grid_import_value:.2f} kW from storage + PV | PV self-consumption: {pv_self_consumption_rate:.1f}%"""
        elif storage_active:
            info_text = f"""WHAT DOES THIS CHART SHOW?
Blue area: charging power of all E-Trucks → electricity the trucks need for charging
Green area: actual grid import → after subtracting the storage discharge
Dashed lines: maximum values → determine the demand charge (EUR/kW/year)
Storage savings: {GRID_MAX - peak_grid_import_value:.2f} kW peak reduction"""
        elif pv_active:
            utilization = (peak_grid_import_value / grid_max_power_value * 100) if grid_max_power_value > 0 else 0
            info_text = f"""WHAT DOES THIS CHART SHOW?
Blue area: charging power of all E-Trucks → electricity the trucks need for charging
Yellow area: PV generation ({pv_capacity_value:.0f} kWp) → directly reduces the grid import
Green area: actual grid import → after subtracting PV self-consumption
PV self-consumption: {pv_self_consumption_rate:.1f}% | Peak reduction: {GRID_MAX - peak_grid_import_value:.2f} kW"""
        else:
            # Compute the utilization
            utilization = (peak_grid_import_value / grid_max_power_value * 100) if grid_max_power_value > 0 else 0
            info_text = f"""WHAT DOES THIS CHART SHOW?
Blue area: total charging power → all E-Trucks that are charging at that time
Peak load: {peak_grid_import_value:.2f} kW → determines the demand charge ({ELECTRICITY_DEMAND_CHARGE:.0f} EUR/kW/year) → cost: {peak_grid_import_value * ELECTRICITY_DEMAND_CHARGE:,.0f} EUR/year
Grid utilization: {utilization:.1f}% → peak / grid connection limit"""

        # Middle subplot: storage activity (only with storage)
        if storage_active:
            ax2.fill_between(range(TIME_INTERVALS), storage_charge_profile, alpha=0.5, color='orange', label='Storage charge')
            ax2.fill_between(range(TIME_INTERVALS), [-x for x in storage_discharge_profile], alpha=0.5, color='purple', label='Storage discharge')
            ax2.plot(range(TIME_INTERVALS), storage_charge_profile, 'orange', linewidth=1.5)
            ax2.plot(range(TIME_INTERVALS), [-x for x in storage_discharge_profile], 'purple', linewidth=1.5)
            ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5)

            ax2.text(0.02, 0.95, f'Storage: {storage_power_value:.2f} kW / {storage_capacity_value:.2f} kWh',
                    transform=ax2.transAxes, fontsize=10, verticalalignment='top',
                    bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

            ax2.set_ylabel('Storage power (kW)', fontsize=11)
            ax2.set_title('Battery storage: charge (+) and discharge (-)', fontsize=12, fontweight='bold')
            ax2.grid(True, alpha=0.3)
            ax2.legend(loc='upper right')
            set_time_axis(ax2)

            # PV subplot (if PV is active as well)
            if pv_active:
                ax3.fill_between(range(TIME_INTERVALS), pv_generation_profile, alpha=0.3, color='gold', label='PV generation')
                ax3.fill_between(range(TIME_INTERVALS), pv_self_consumption_profile, alpha=0.5, color='green', label='Self-consumption')
                ax3.fill_between(range(TIME_INTERVALS), pv_feed_in_profile, alpha=0.5, color='red', label='Feed-in')
                ax3.plot(range(TIME_INTERVALS), pv_generation_profile, 'orange', linewidth=2)
                ax3.axhline(y=0, color='black', linestyle='-', linewidth=0.5)

                ax3.text(0.02, 0.95, f'PV: {pv_capacity_value:.0f} kWp | Self-consumption: {pv_self_consumption_rate:.1f}%',
                        transform=ax3.transAxes, fontsize=10, verticalalignment='top',
                        bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

                ax3.set_xlabel('Time', fontsize=11)
                ax3.set_ylabel('PV power (kW)', fontsize=11)
                ax3.set_title('Solar power: generation and use', fontsize=12, fontweight='bold')
                ax3.grid(True, alpha=0.3)
                ax3.legend(loc='upper right')
                set_time_axis(ax3)

        # PV subplot (if PV is active without storage)
        elif pv_active:
            ax2.fill_between(range(TIME_INTERVALS), pv_generation_profile, alpha=0.3, color='gold', label='PV generation')
            ax2.fill_between(range(TIME_INTERVALS), pv_self_consumption_profile, alpha=0.5, color='green', label='Self-consumption')
            ax2.fill_between(range(TIME_INTERVALS), pv_feed_in_profile, alpha=0.5, color='red', label='Feed-in')
            ax2.plot(range(TIME_INTERVALS), pv_generation_profile, 'orange', linewidth=2)
            ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5)

            ax2.text(0.02, 0.95, f'PV: {pv_capacity_value:.0f} kWp | Self-consumption: {pv_self_consumption_rate:.1f}%',
                    transform=ax2.transAxes, fontsize=10, verticalalignment='top',
                    bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

            ax2.set_xlabel('Time', fontsize=11)
            ax2.set_ylabel('PV power (kW)', fontsize=11)
            ax2.set_title('Solar power: generation and use', fontsize=12, fontweight='bold')
            ax2.grid(True, alpha=0.3)
            ax2.legend(loc='upper right')
            set_time_axis(ax2)

        # Legend below the x-axis (for ax1)
        ax1.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=3, fontsize=9)

        # Info box far below the legend
        fig.text(0.5, -0.08, info_text, ha='center', va='top', fontsize=9,
                family='monospace', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.95))

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.20, hspace=0.40)  # Space for the legends and the info box
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_10_peak_analysis.png'), dpi=150, bbox_inches='tight')
        plt.close()

        # Status message
        status_parts = []
        if storage_active:
            status_parts.append('Storage')
        if pv_active:
            status_parts.append(f'PV {pv_capacity_value:.0f} kWp')
        status_str = f" (with {' + '.join(status_parts)})" if status_parts else ""
        print(f"  Dashboard 10: Electricity demand of the electric truck fleet created{status_str}")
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
        elif pv_active:
            ax2.set_title('Grid import (after solar power)')
            ax2.margins(y=0.2)  # Space for the legend
        else:
            ax2.set_title('Grid import (= charging load)')
        ax2.legend()
        ax2.grid(True, alpha=0.3)

        plt.suptitle('Dashboard 11: Peak load distribution - charging load vs. grid import', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_11_peak_histogram.png'), dpi=150, bbox_inches='tight')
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

    # PV cost and revenue (if PV is active)
    pv_cost_dashboard = pv_cost_total if pv_active else 0
    pv_revenue_dashboard = pv_feed_in_revenue if pv_active else 0
    pv_self_consumption_savings_dashboard = pv_self_consumption_savings if pv_active else 0

    # Text with the active options for the titles
    config_parts = []
    if storage_active:
        config_parts.append("Storage")
    if grid_upgrade_active:
        config_parts.append("Grid upgrade")
    if pv_active:
        config_parts.append(f"PV {pv_capacity_value:.0f} kWp")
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
        # Electricity cost split into day and night
        if daytime_cost_year > 0:
            pie_data.append(('Day rate (06:00-22:00)', daytime_cost_year, '#FFEB3B'))
        if night_cost_year > 0:
            pie_data.append(('Night rate (22:00-06:00)', night_cost_year, '#FDD835'))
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
        if pv_cost_dashboard > 0:
            pie_data.append(('Solar plant', pv_cost_dashboard, '#FFD700'))

        if pie_data:
            pie_labels = [d[0] for d in pie_data]
            pie_values = [d[1] for d in pie_data]
            pie_colors = [d[2] for d in pie_data]

            wedges, texts, autotexts = ax1.pie(pie_values, labels=pie_labels, autopct='%1.1f%%',
                                                colors=pie_colors, startangle=90, pctdistance=0.75)
            for autotext in autotexts:
                autotext.set_fontsize(8)
            gross_cost = sum(pie_values)
            ax1.set_title(f'Gross cost: {gross_cost:,.2f} EUR/year\n(before GHG quota credit and PV feed-in revenue)', fontsize=11)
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

ELECTRICITY COST (day/night tariff):
  Day rate (06:00-22:00):     {daytime_cost_year:>12,.2f} EUR/year  ({ELECTRICITY_ENERGY_PRICE_DAY:.2f} EUR/kWh)
  Night rate (22:00-06:00):   {night_cost_year:>12,.2f} EUR/year  ({ELECTRICITY_ENERGY_PRICE_NIGHT:.2f} EUR/kWh)
  Demand charge (peak):       {electricity_demand_charge:>12,.2f} EUR/year
  Base fee:                   {electricity_base_fee:>12,.2f} EUR/year
  ─────────────────────────────────────────────
  Total electricity:          {daytime_cost_year + night_cost_year + electricity_demand_charge + electricity_base_fee:>12,.2f} EUR/year

OPTIONAL COMPONENTS:
  Battery storage:            {storage_total:>12,.2f} EUR/year
  Grid upgrade:               {grid_upgrade_cost:>12,.2f} EUR/year
  Solar plant (PV):           {pv_cost_dashboard:>12,.2f} EUR/year
  PV feed-in revenue:         {-pv_revenue_dashboard:>12,.2f} EUR/year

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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_12_cost_breakdown.png'), dpi=150, bbox_inches='tight')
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
        # Electricity cost split into day and night
        if daytime_cost_year > 0:
            all_items.append(('Day rate\n(06-22h)', daytime_cost_year, '#FFEB3B'))
        if night_cost_year > 0:
            all_items.append(('Night rate\n(22-06h)', night_cost_year, '#FDD835'))
        if electricity_demand_charge > 0:
            all_items.append(('Electricity\n(demand)', electricity_demand_charge, '#FFC107'))
        if electricity_base_fee > 0:
            all_items.append(('Electricity\n(base fee)', electricity_base_fee, '#FF9800'))
        if storage_total > 0:
            all_items.append(('Battery\nstorage', storage_total, '#00BCD4'))
        if grid_upgrade_cost > 0:
            all_items.append(('Grid\nupgrade', grid_upgrade_cost, '#E91E63'))
        # Solar plant: cost and revenue separately
        if pv_cost_dashboard > 0:
            all_items.append(('Solar plant\ncost', pv_cost_dashboard, '#FFD700'))
        if pv_revenue_dashboard > 0:
            all_items.append(('PV feed-in\nrevenue', -pv_revenue_dashboard, '#4CAF50'))  # Negative = revenue
        if pv_self_consumption_savings_dashboard > 0:
            # For information only: already part of the lower electricity cost, so not added to the total
            all_items.append(('PV self-cons.\nsavings *', -pv_self_consumption_savings_dashboard, '#8BC34A'))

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
        if pv_self_consumption_savings_dashboard > 0:
            info_text += '\n* For information only: already part of the lower electricity cost'

        ax.text(0.02, 0.98, info_text, transform=ax.transAxes, fontsize=9,
                verticalalignment='top', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.9))

        plt.title(f'Dashboard 13: Complete cost breakdown{config_string}', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.subplots_adjust(bottom=0.18)  # More space for the large legend at the bottom
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_13_cost_bars.png'), dpi=150, bbox_inches='tight')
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

        # Energy cost of the electric trucks - split into day and night
        cost_labels.append('Day rate\n(06-22h)')
        cost_values.append(daytime_cost_year)
        cost_colors.append('#FFEB3B')

        cost_labels.append('Night rate\n(22-06h)')
        cost_values.append(night_cost_year)
        cost_colors.append('#FDD835')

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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_14_kpis.png'), dpi=150, bbox_inches='tight')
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
        # Shades of green for electric truck types (darker)
        green_shades = ['#388E3C', '#2E7D32', '#1B5E20', '#0D4F12']  # Dark green shades
        # Shades of orange for diesel (darker)
        orange_shades = ['#E65100', '#BF360C', '#8D2B0B', '#5D1F08']  # Dark orange shades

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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_15_tour_matrix.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_16_tour_energy.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_17_day_night.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_18_charger_utilization.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_19_soc_minmax.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_20_soc_heatmap.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_21_power_heatmap.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_22_spot_departures.png'), dpi=150, bbox_inches='tight')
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

        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_23_charging_time.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_24_charged_energy.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_25_avg_power.png'), dpi=150, bbox_inches='tight')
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

        # Total energy consumption of all electric trucks (for the proportional electricity cost)
        total_energy_etrucks = sum(
            sum(energy_consumption[j][slot_data['type']] for j in slot_data['tours'])
            for slot_data in active_slots
        )

        for idx, slot_data in enumerate(active_slots):
            et = slot_data['type']
            capex = truck_data[et]["capex_yearly"]
            opex = truck_data[et]["opex_yearly"]
            ghg_credit = truck_data[et].get("ghg_credit_yearly", 0)  # GHG quota credit (revenue, negative)
            # Electricity cost in proportion to energy consumption (day/night tariff)
            energy_slot = sum(energy_consumption[t][et] for t in slot_data['tours'])
            energy_cost = (energy_slot / total_energy_etrucks * electricity_cost_year) if total_energy_etrucks > 0 else 0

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
        bars3 = ax1.bar(x, energy_list, bar_width, bottom=bottom2, label='Electricity cost (day/night tariff)', color='#FFA000', alpha=0.85)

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

        categories = ['CAPEX\n(purchase)', 'OPEX\n(maintenance etc.)', 'Electricity\n(day/night)', 'GHG quota credit\n(revenue)', 'TOTAL']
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
        info_text = f"""COST COMPONENTS: CAPEX = purchase/year | OPEX = maintenance etc. | Electricity = day {ELECTRICITY_ENERGY_PRICE_DAY:.2f} EUR/kWh, night {ELECTRICITY_ENERGY_PRICE_NIGHT:.2f} EUR/kWh | GHG quota credit = revenue (subtracted)
NOTE: Chargers, grid connection and demand charge are NOT included (they are allocated to the whole fleet)"""

        fig.text(0.5, -0.08, info_text, ha='center', va='top', fontsize=9,
                family='monospace', bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.95))

        plt.suptitle('Dashboard 26: Detailed cost analysis per E-Truck', fontsize=14, fontweight='bold', y=1.02)
        plt.tight_layout()
        plt.subplots_adjust(bottom=0.12)
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_26_cost_per_truck.png'), dpi=150, bbox_inches='tight')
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
  → grid import = charging power - solar power used

Peak hour: {peak_hour:02d}:00 ({peak_load:.1f} kW)
Avg. while charging: {avg_load:.1f} kW

Gaps = trucks are on tour (no charging)"""

        fig.text(0.5, -0.42, info_text, ha='center', va='top', multialignment='left', fontsize=9,
                family='monospace', transform=ax.transAxes,
                bbox=dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.95))

        plt.tight_layout()
        plt.subplots_adjust(bottom=0.45)  # Space for the legend and the info box at the bottom
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_27_hourly_load.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_28_charger_config.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_29_fleet_overview.png'), dpi=150, bbox_inches='tight')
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

        # Electricity cost (electric trucks) - split into day and night
        opt_electricity_day = daytime_cost_year
        opt_electricity_night = night_cost_year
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
            ('Day rate (06-22h)', opt_electricity_day, 0, '#FFEB3B'),
            ('Night rate (22-06h)', opt_electricity_night, 0, '#FDD835'),
            ('Electricity (demand)', opt_electricity_demand_charge, 0, '#FFC107'),
            ('Electricity (base fee)', opt_electricity_base_fee, 0, '#FF9800'),
            ('Chargers', opt_charger, 0, '#9C27B0'),
            ('Storage', opt_storage, 0, '#00BCD4'),
            ('Grid upgrade', opt_grid, 0, '#E91E63'),
            ('Solar plant (net)', pv_cost_dashboard - pv_revenue_dashboard, 0, '#FFD700'),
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
Day rate (06-22h):  {opt_electricity_day:>12,.0f} EUR
Night rate (22-06h):{opt_electricity_night:>12,.0f} EUR
Elec. (demand):     {opt_electricity_demand_charge:>12,.0f} EUR
Elec. (base fee):   {opt_electricity_base_fee:>12,.0f} EUR
Chargers:           {opt_charger:>12,.0f} EUR
Storage:            {opt_storage:>12,.0f} EUR
Grid upgrade:       {opt_grid:>12,.0f} EUR
Solar plant (PV):   {pv_cost_dashboard:>12,.0f} EUR
PV feed-in revenue: {-pv_revenue_dashboard:>12,.0f} EUR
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_30_diesel_vs_electric.png'), dpi=150, bbox_inches='tight')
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
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_31_co2_savings.png'), dpi=150, bbox_inches='tight')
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
            plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_36_battery_storage.png'), dpi=150, bbox_inches='tight')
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
            plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_36_battery_storage.png'), dpi=150, bbox_inches='tight')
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

        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_37_fleet_overview.png'), dpi=150, bbox_inches='tight')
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
    ║  OTHER (34, 35, 37, 38):                                                         ║
    ║  ├─ Dashboard 34: This overview                                                  ║
    ║  ├─ Dashboard 35: Integrated dashboard (only in 5_integrated_version)            ║
    ║  ├─ Dashboard 37: COMPLETE OVERVIEW OF ALL TRUCKS (electric + diesel)            ║
    ║  └─ Dashboard 38: Detailed solar plant analysis                                  ║
    ║                                                                                  ║
    ╚══════════════════════════════════════════════════════════════════════════════════╝
        """

        ax.text(0.5, 0.5, summary_text, transform=ax.transAxes, fontsize=10,
                verticalalignment='center', horizontalalignment='center',
                fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='white', alpha=0.9))
        ax.set_title('Dashboard 34: Overview of all dashboards (with storage & grid)', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_34_summary.png'), dpi=150, bbox_inches='tight')
        plt.close()
        print("  Dashboard 34: Summary created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 34', str(e)))
        print(f"  Dashboard 34: ERROR - {e}")
        plt.close('all')

    # DASHBOARD 38: Solar plant - detailed analysis
    try:
        if pv_active:
            # Larger figure with more vertical space
            fig, axes = plt.subplots(2, 2, figsize=(16, 14))
            plt.subplots_adjust(hspace=0.35, wspace=0.25)  # More space between the rows

            # Plot 1: PV generation and use over the day
            ax1 = axes[0, 0]
            x = range(TIME_INTERVALS)
            ax1.fill_between(x, 0, pv_generation_profile, alpha=0.3, color='gold', label='PV generation')
            ax1.plot(x, pv_generation_profile, color='orange', linewidth=2, label='Generation')
            ax1.fill_between(x, 0, pv_self_consumption_profile, alpha=0.5, color='green', label='Self-consumption')
            ax1.fill_between(x, pv_self_consumption_profile,
                           [pv_self_consumption_profile[t] + pv_to_storage_profile[t] for t in range(TIME_INTERVALS)],
                           alpha=0.5, color='blue', label='Into storage')
            ax1.fill_between(x,
                           [pv_self_consumption_profile[t] + pv_to_storage_profile[t] for t in range(TIME_INTERVALS)],
                           [pv_self_consumption_profile[t] + pv_to_storage_profile[t] + pv_feed_in_profile[t] for t in range(TIME_INTERVALS)],
                           alpha=0.5, color='red', label='Feed-in')
            # Label the x-axis with times of day
            set_time_axis(ax1)
            ax1.set_xlabel('Time of day', fontsize=11)
            ax1.set_ylabel('Power (kW)', fontsize=11)
            ax1.set_title(f'PV generation and use ({pv_capacity_value:.0f} kWp)', fontsize=12, fontweight='bold')
            ax1.legend(loc='upper right', fontsize=9)
            ax1.grid(True, alpha=0.3)
            ax1.set_xlim(0, TIME_INTERVALS)

            # Plot 2: PV vs. charging load
            ax2 = axes[0, 1]
            ax2.fill_between(x, 0, grid_profile, alpha=0.3, color='red', label='Charging load')
            ax2.plot(x, grid_profile, color='darkred', linewidth=2)
            ax2.fill_between(x, 0, pv_generation_profile, alpha=0.3, color='gold', label='PV generation')
            ax2.plot(x, pv_generation_profile, color='orange', linewidth=2)
            ax2.plot(x, grid_import_profile, color='blue', linewidth=2, linestyle='--', label='Grid import')
            # Label the x-axis with times of day
            set_time_axis(ax2)
            ax2.set_xlabel('Time of day', fontsize=11)
            ax2.set_ylabel('Power (kW)', fontsize=11)
            ax2.set_title('PV generation vs. charging load and grid import', fontsize=12, fontweight='bold')
            ax2.legend(loc='upper right', fontsize=9)
            ax2.grid(True, alpha=0.3)
            ax2.set_xlim(0, TIME_INTERVALS)

            # Plot 3: energy split (pie chart)
            ax3 = axes[1, 0]
            pv_totals = [pv_self_consumption_day, pv_to_storage_day, pv_feed_in_day]
            pv_labels = [f'Self-consumption\n{pv_self_consumption_day:.1f} kWh\n({pv_self_consumption_rate:.1f}%)',
                        f'Into storage\n{pv_to_storage_day:.1f} kWh',
                        f'Feed-in\n{pv_feed_in_day:.1f} kWh']
            pv_colors = ['#2ecc71', '#3498db', '#e74c3c']
            # Show only values above zero
            pv_totals_filtered = []
            pv_labels_filtered = []
            pv_colors_filtered = []
            for s, l, c in zip(pv_totals, pv_labels, pv_colors):
                if s > 0.01:
                    pv_totals_filtered.append(s)
                    pv_labels_filtered.append(l)
                    pv_colors_filtered.append(c)
            if pv_totals_filtered:
                ax3.pie(pv_totals_filtered, labels=pv_labels_filtered, colors=pv_colors_filtered,
                       autopct='', startangle=90, explode=[0.02]*len(pv_totals_filtered))
            ax3.set_title(f'Use of PV energy ({pv_generation_day:.1f} kWh/day)')

            # Plot 4: economics
            ax4 = axes[1, 1]
            ax4.axis('off')
            economics_text = f"""
╔══════════════════════════════════════════════════════════════╗
║                   SOLAR PLANT - ECONOMICS                    ║
╠══════════════════════════════════════════════════════════════╣
║  PLANT:                                                      ║
║    Installed capacity:        {pv_capacity_value:>8.1f} kWp                   ║
║    Estimated roof area:       {'~' + f'{pv_capacity_value * 7:.0f}':>8} m²                    ║
║    Specific yield:            {PV_YIELD_KWH_PER_KWP:>8.0f} kWh/kWp/year          ║
╠══════════════════════════════════════════════════════════════╣
║  ENERGY (per day):                                           ║
║    Generation:                {pv_generation_day:>8.1f} kWh                   ║
║    Self-consumption:          {pv_self_consumption_day:>8.1f} kWh {f'({pv_self_consumption_rate:.1f}%)':<8}          ║
║    Feed-in:                   {pv_feed_in_day:>8.1f} kWh                   ║
╠══════════════════════════════════════════════════════════════╣
║  FINANCES (per year):                                        ║
║    PV cost (annuity + OPEX):  {pv_cost_total:>8,.0f} EUR                   ║
║    Feed-in revenue:           {pv_feed_in_revenue:>8,.0f} EUR                   ║
║    Self-consumption savings:  {pv_self_consumption_savings:>8,.0f} EUR                   ║
║    ─────────────────────────────────────────                 ║
║    NET SAVINGS:               {pv_net_savings:>+8,.0f} EUR                   ║
╚══════════════════════════════════════════════════════════════╝
"""
            ax4.text(0.5, 0.5, economics_text, transform=ax4.transAxes,
                    fontsize=10, verticalalignment='center', horizontalalignment='center',
                    fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

            plt.suptitle(f'Dashboard 38: Solar plant ({pv_capacity_value:.0f} kWp)', fontsize=14, fontweight='bold', y=0.98)
            # No tight_layout here because subplots_adjust sets the spacing
            plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_38_solar_power.png'), dpi=150, bbox_inches='tight')
            plt.close(fig)
            print(f"  Dashboard 38: Solar power analysis created ({pv_capacity_value:.0f} kWp)")
        else:
            # No PV - dashboard with a note
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.axis('off')
            note = """
╔══════════════════════════════════════════════════════════════════════════════╗
║                          DASHBOARD 38: SOLAR PLANT                           ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║                           NO SOLAR PLANT INSTALLED                           ║
║                                                                              ║
║  The optimizer decided that a solar plant is not economical with the         ║
║  current configuration.                                                      ║
║                                                                              ║
║  Possible reasons:                                                           ║
║  • Charging mostly at night (no self-consumption possible)                   ║
║  • Low feed-in tariff                                                        ║
║  • High investment cost                                                      ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
            ax.text(0.5, 0.5, note, transform=ax.transAxes,
                   fontsize=11, verticalalignment='center', horizontalalignment='center',
                   fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
            ax.set_title('Dashboard 38: Solar power analysis', fontsize=14, fontweight='bold')
            plt.savefig(os.path.join(DASHBOARD_DIR, 'dashboard_38_solar_power.png'), dpi=150, bbox_inches='tight')
            plt.close(fig)
            print("  Dashboard 38: NO SOLAR PLANT - dashboard with a note created")
    except Exception as e:
        dashboard_errors.append(('Dashboard 38', str(e)))
        print(f"  Dashboard 38: ERROR - {e}")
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

    return dashboard_errors
