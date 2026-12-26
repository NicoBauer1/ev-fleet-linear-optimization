<img src=".github/header.svg" width="100%" alt="EV Fleet Linear Optimization. Nico Bauer, Baden-Wuerttemberg Cooperative State University Stuttgart">

**Nico Bauer** · Baden-Wuerttemberg Cooperative State University Stuttgart · January to February 2026

Optimization of the fleet mix, charging infrastructure and charging schedule of a truck depot with a mixed-integer
linear program (MILP), written in Python and solved with Gurobi.

[![Release: v1.0.0](https://img.shields.io/badge/Release-v1.0.0-143C6B?style=flat-square)](https://github.com/NicoBauer1/ev-fleet-linear-optimization/releases/tag/v1.0.0)
[![Python 3](https://img.shields.io/badge/Python-3-143C6B?style=flat-square&logo=python&logoColor=white)](requirements.txt)
[![Solver: Gurobi](https://img.shields.io/badge/Solver-Gurobi-143C6B?style=flat-square)](#getting-started)
[![Model: MILP](https://img.shields.io/badge/Model-MILP-143C6B?style=flat-square)](docs/model.md)
[![Variables: 61,279](https://img.shields.io/badge/Variables-61%2C279-143C6B?style=flat-square)](docs/model.md#size)
[![Constraints: 179,118](https://img.shields.io/badge/Constraints-179%2C118-143C6B?style=flat-square)](docs/model.md#constraints)

![Daily schedule of the depot: 14 trucks with their 20 tours, and the grid import of up to 179 kW compared with the 500
kW grid connection](docs/figures/day-plan.svg)

## Table of contents

- [Overview](#overview)
- [Demo](#demo)
- [Core outcome](#core-outcome)
- [Results](#results)
- [Core functions](#core-functions)
- [Linear optimization](#linear-optimization)
- [Getting started](#getting-started)
- [Scenarios](#scenarios)
- [How it works](#how-it-works)
- [Dashboards](#dashboards)
- [Data](#data)
- [Project structure](#project-structure)
- [Versioning](#versioning)
- [Contact](#contact)

## Overview

Case study on the electrification of a truck depot with 20 tours per day. The model minimizes the total cost of
ownership (TCO) per year and determines:

- number and type of trucks: diesel, or electric with a 414 or 621 kWh battery
- number and type of chargers: 50, 200 or 400 kW
- assignment of trucks to tours
- charging schedule in 15-minute steps
- optional grid upgrade, battery storage and solar plant

Electric trucks have a higher purchase cost than diesel trucks, but pay no toll and need less energy: €26 instead of €42
per 100 km.

## Demo

Video (4:45 min, no sound): case study, input data, objective function, tour chaining, solution method, daily schedule
and results of the five scenarios.

<details>
<summary><b>Show video</b></summary>

https://github.com/user-attachments/assets/0094b69f-ed2a-42f3-bb07-3933198ef6f3

</details>

Video file: [docs/demo/ev-fleet-linear-optimization-demo.mp4](docs/demo/ev-fleet-linear-optimization-demo.mp4)

## Core outcome

Result of scenario 5, the [integrated version](5_integrated_version/): 6 electric trucks, 8 diesel trucks and 3 chargers
for 20 tours per day.

| Metric | Value |
|---|---|
| Total cost | €898,773 per year |
| Savings vs. 14 diesel trucks | €71,386 per year (7.4%) |
| Savings vs. 20 diesel trucks | €254,722 per year (22.1%) |
| CO₂ savings | 175.9 t per year (29.4%) |
| Peak load | 179 kW of 500 kW |
| MIP gap | 4.18% |

With a day/night tariff and a solar plant (scenario 4), the total cost is €848,466 per year.

## Results

| | [1 Base](1_base_model/) | [2 Comfort, CO₂](2_charging_comfort_and_co2/) | [3 Day/night](3_day_night_tariffs/) | [4 Solar](4_solar_power/) | [5 Integrated](5_integrated_version/) |
|---|---:|---:|---:|---:|---:|
| **Total cost per year** | **€898,773** | **€898,773** | **€873,577** | **€848,466** | **€898,773** |
| Savings vs. 20 diesel trucks | €254,722<br>22.1% | €254,722<br>22.1% | €279,919<br>24.3% | €305,030<br>26.4% | €254,722<br>22.1% |
| Savings vs. 14 diesel trucks | €71,386<br>7.4% | €71,386<br>7.4% | €96,583<br>10.0% | €121,694<br>12.5% | €71,386<br>7.4% |
| Trucks: BET-414 + diesel | 6 + 8 | 6 + 8 | 6 + 8 | 6 + 8 | 6 + 8 |
| Chargers: DC-50 + DC-200 | 2 + 1 | 2 + 1 | 2 + 1 | 2 + 1 | 2 + 1 |
| Peak load | 179 kW | 179 kW | 196 kW | 177 kW | 179 kW |
| MIP gap | 3.99% | 3.97% | 3.55% | 3.85% | 4.18% |
| Runtime | 20 min | 15 min | 3 min | 1 min | 11 min |

MIP gap and runtime are the values reported by Gurobi for the stored runs (February 2026, see
`export_17_optimization_statistics.csv`). The runtime depends on the hardware.

Diesel-only fleets used for comparison:

- **20 diesel trucks**, one per tour: €1,153,496 per year (`export_13_diesel_vs_electric.csv`,
  `export_18_management_summary.csv`)
- **14 diesel trucks**, with a second tour in the evening for 6 of them: €970,160 per year
  (`dashboard_30_diesel_vs_electric.png`)

Main findings:

- All scenarios result in the same fleet: 6 electric and 8 diesel trucks.
- The 621 kWh truck, the 400 kW charger, the battery storage and the grid upgrade are not selected in any scenario.
- All 6 electric trucks drive two tours per day. With only one tour per day, an electric truck is more expensive than a
  diesel truck (at €0.25/kWh).
- The peak load is between 177 and 196 kW. The existing 500 kW grid connection is sufficient.
- The day/night tariff and the solar plant each save about €25,000 per year. These values are estimates, because the
  MIP gap of 4% corresponds to €31,000 to €38,000 per year.

## Core functions

| Function | Description | Constraints |
|---|---|---|
| **Fleet sizing** | number of diesel and electric trucks | [C1](docs/model.md#c1-tour-assignment), [C3](docs/model.md#c3-fleet-size) |
| **Tour assignment** | assignment of tours to trucks, up to two tours per truck and day | [C2](docs/model.md#c2-chaining), [C6](docs/model.md#c6-tours-of-a-chain) |
| **Charger planning** | up to 3 chargers with 50, 200 or 400 kW and two charging spots each | [C4](docs/model.md#c4-charging-infrastructure), [C9](docs/model.md#c9-chargers-and-charging-spots) |
| **Smart charging** | charging spot, time and power per truck in 15-minute steps; power sharing between two spots; no re-plugging at night | [C8](docs/model.md#c8-state-of-charge), [C10](docs/model.md#c10-night-rule), [C11](docs/model.md#c11-power-sharing) |
| **Peak load management** | limit of the grid connection, demand charge, optional grid upgrade and battery storage | [C13](docs/model.md#c13-grid-connection), [C14](docs/model.md#c14-battery-storage) |
| **Day/night tariff** | charging at the lower night rate (scenarios 3 and 4) | [Objective](docs/model.md#daynight-prices) |
| **Solar plant** | plant size, self-consumption, storage and feed-in (scenario 4) | [C15](docs/model.md#solar-power) |
| **CO₂ calculation** | emissions compared with a diesel-only fleet (scenarios 2 to 5) | – |
| **Export** | 60 to 62 dashboards (PNG) and 16 to 19 tables (CSV) per scenario | – |

**Tech stack:** Python, Gurobi (`gurobipy`), pandas, NumPy, Matplotlib

## Linear optimization

| Property | Value |
|---|---|
| **Problem type** | mixed-integer linear program (MILP) |
| **Variables** | 61,279 (43,504 binary, 6 integer, 17,769 continuous) |
| **Constraints** | 179,118 in 14 groups, plus one group for the solar plant |
| **Objective** | minimize total cost per year |
| **Linearization** | products of two variables are replaced by three linear constraints each |
| **Solver** | Gurobi, branch and cut |
| **Stopping criterion** | MIP gap of 4% (scenario 5: 4.2%) or 30 minutes |

![Flow chart of the solver: LP relaxation, branch and cut, and a check of the MIP gap against 4%](docs/figures/solver.svg)

**Objective function**

```math
\min Z = \underbrace{\sum_{v} c^{\mathrm{truck}}_{v} N_v}_{\text{trucks}}
  + \underbrace{\sum_{i} \sum_{v} c^{\mathrm{tour}}_{iv} w_{iv}}_{\text{energy and toll}}
  + \underbrace{\sum_{c} c^{\mathrm{charger}}_{c} z_c}_{\text{chargers}}
  + \underbrace{1000 + 150 \, P_{\mathrm{peak}}}_{\text{base fee, peak load}}
  + \underbrace{10000 \, g}_{\text{grid upgrade}}
  + \underbrace{1.02 \, (30 \, P_{\mathrm{st}} + 350 \, E_{\mathrm{st}})}_{\text{battery storage}}
```

**Main constraints**

| Constraint | Formula |
|---|---|
| Each tour is assigned to one truck type | $\sum_{v} w_{iv} = 1$ |
| Battery balance | $\ell_{i,t+1} = \ell_{it} + \Delta P_{it} - u_{it}$ |
| Sufficient energy at departure | $\ell_{i,t_j} \ge E_{je} h_{ije}$ |
| Charging only at a charging spot | $P_{it} \le 500 \sum_{s} a_{ist}$ |
| Limit of the grid connection | $L_t \le 500 + 500 g$ |
| Peak load | $P_{\mathrm{peak}} \ge L_t$ |

**Symbols**

- $N_v$, $z_c$: number of trucks of type $v$ and chargers of type $c$
- $w_{iv}$: 1 if tour $i$ is driven by truck type $v$
- $a_{ist}$: 1 if truck $i$ is connected to spot $s$ in time step $t$
- $P_{it}$, $\ell_{it}$, $u_{it}$: charging power, battery level and energy use of truck $i$
- $L_t$: grid import, $g$: grid upgrade

Complete formulation: [docs/model.md](docs/model.md)

## Getting started

### Requirements

- Python 3
- Gurobi license without size limit. The license included in `pip install gurobipy` only covers small models. Students
  can use the [free academic license](https://www.gurobi.com/academia/academic-program-and-licenses/).

### Installation

```bash
git clone https://github.com/NicoBauer1/ev-fleet-linear-optimization.git
cd ev-fleet-linear-optimization
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Run

```bash
python 5_integrated_version/optimize.py
```

The script prints the results and saves the tables in `csv_exports/` and the dashboards in `dashboards/`.

- Runtime of the stored runs: 1 to 20 minutes, depending on the scenario
- Existing files with the same name are overwritten
- Delete the files in `dashboards/` before a new run. The file names contain the slot number of the truck, so files of
  the previous run may remain.

### View the results without Gurobi

The results of all five scenarios are included in the repository. The most important tables are:

- `export_01_executive_summary.csv`: key figures
- `export_12_tour_chains.csv`: tours per truck
- `export_02_time_series.csv`: charging power and grid import per time step

## Scenarios

Each folder contains one scenario with its own scripts, input data and results. Scenarios 1 to 4 build on each other.
Scenario 5 combines scenarios 1 and 2 in one script.

![Bar chart of the savings per year compared with 14 diesel trucks: €71,386 in scenarios 1, 2 and 5, €96,583 in scenario
3, €121,694 in scenario 4](docs/figures/savings.svg)

### 1. Base model

Folder: [`1_base_model`](1_base_model/)

- Constant electricity price of €0.25/kWh
- [`optimize.py`](1_base_model/optimize.py): model with all exports
- [`optimize_minimal.py`](1_base_model/optimize_minimal.py): model only

![Cost comparison of the optimized fleet (€898,773 per year) and 14 diesel trucks (€970,160 per
year)](1_base_model/dashboards/dashboard_30_diesel_vs_electric.png)

### 2. Charging comfort and CO₂

Folder: [`2_charging_comfort_and_co2`](2_charging_comfort_and_co2/)

- Additional constraint: parked trucks do not switch between the two spots of a charger. This reduces the switches from
  8 to 0 per day at the same cost.
- CO₂ calculation with 2.65 kg per liter of diesel and 0.40 kg per kWh of electricity
- Result: 175.9 t less CO₂ per year (29.4%)

![CO₂ emissions per year: 421.5 t for the optimized fleet and 597.4 t for a diesel-only
fleet](2_charging_comfort_and_co2/dashboards/dashboard_31_co2_savings.png)

### 3. Day/night tariff

Folder: [`3_day_night_tariffs`](3_day_night_tariffs/)

- Electricity price: €0.25/kWh during the day, €0.18/kWh from 22:00 to 06:00
- 59.7% of the energy is charged at the night rate (54.2% with a constant price)
- Result: €25,196 less per year than scenario 2

The following chart uses 18:00 to 06:00 as night (65.8% of the energy).

![Energy charged by day and by night, and charging load over 24
hours](3_day_night_tariffs/dashboards/dashboard_17_day_night.png)

### 4. Solar power

Folder: [`4_solar_power`](4_solar_power/)

- Optional solar plant with up to 500 kWp on the roof of the depot
- Solar power can be used for charging, stored or fed into the grid
- Result: 500 kWp, 28.8% self-consumption, net savings of the plant of €26,984 per year
- Total cost: €25,111 less per year than scenario 3

![Solar plant with 500 kWp: generation, self-consumption, feed-in, cost and
savings](4_solar_power/dashboards/dashboard_38_solar_power.png)

### 5. Integrated version

Folder: [`5_integrated_version`](5_integrated_version/)

- Base model, comfort constraint and CO₂ calculation in one script
- Used for the final figures of the project

![State of charge, charging power and grid load of the six electric trucks over one
day](5_integrated_version/dashboards/dashboard_35_integrated.png)

## How it works

![Data flow: input tables, optimize.py with data preparation, model and solver, tables and
dashboards](docs/figures/pipeline.svg)

- **Time horizon:** one typical day with 96 steps of 15 minutes, multiplied by 260 operating days per year
- **Cyclic state of charge:** the battery level at the end of the day equals the level at the start
- **Tour chains:** the model links consecutive tours instead of numbering the trucks. This avoids symmetric solutions
  and reduces the runtime.
- **Charging rules:** two spots share the power of one charger, no re-plugging between 18:00 and 06:00, demand charge of
  €150 per kW
- **MIP gap:** the solver stops at 4%, because the runtime increases strongly for smaller gaps
- **Export:** `create_dashboards.py` and `create_csv_exports.py` create the dashboards and tables (scenario 5: included
  in `optimize.py`)

Example: battery level and charging power of one electric truck in scenario 5

![Battery level and charging power of one electric truck over 24 hours with a day tour of 250 km and an evening tour of
180 km](docs/figures/truck-day.svg)

## Dashboards

Examples from the [integrated version](5_integrated_version/dashboards/):

<details>
<summary><b>Fleet and tours</b></summary>

![Overview of the fleet, chargers and costs](5_integrated_version/dashboards/dashboard_14_kpis.png)

![Assignment of 20 tours to 14 trucks](5_integrated_version/dashboards/dashboard_15_tour_matrix.png)

![Energy consumption per tour](5_integrated_version/dashboards/dashboard_16_tour_energy.png)

</details>

<details>
<summary><b>Charging schedule</b></summary>

![State of charge and charging power of electric truck
3](5_integrated_version/dashboards/dashboard_05_3_combined_slot2.png)

![State of charge of all electric trucks](5_integrated_version/dashboards/dashboard_06_depot_all_soc.png)

![Occupancy of the six charging spots](5_integrated_version/dashboards/dashboard_08_depot_spots_timeline.png)

![Heatmap of the charging power per truck and time](5_integrated_version/dashboards/dashboard_21_power_heatmap.png)

</details>

<details>
<summary><b>Chargers and grid</b></summary>

![Charging power at the two spots of the DC-200](5_integrated_version/dashboards/dashboard_09_charger_1.png)

![Utilization of the three chargers](5_integrated_version/dashboards/dashboard_18_charger_utilization.png)

![Charging load and limit of the grid connection](5_integrated_version/dashboards/dashboard_10_peak_analysis.png)

</details>

<details>
<summary><b>Cost</b></summary>

![Cost components per year](5_integrated_version/dashboards/dashboard_13_cost_bars.png)

![Cost per electric truck and year](5_integrated_version/dashboards/dashboard_26_cost_per_truck.png)

</details>

## Data

The input data is stored in `raw_data/` in each scenario folder (CSV, semicolon-separated).

**Trucks** (`electric_trucks.csv`, `diesel_trucks.csv`)

| | Diesel-40t | BET-414 | BET-621 |
|---|---:|---:|---:|
| Battery capacity | – | 414 kWh | 621 kWh |
| Max. charging power | – | 400 kW | 400 kW |
| Consumption per 100 km | 26 L | 105 kWh | 110 kWh |
| Purchase per year | €24,000 | €50,000 | €60,000 |
| Maintenance per year | €6,000 | €5,000 | €6,000 |
| Vehicle tax per year | €556 | – | – |
| GHG quota credit per year | – | −€1,000 | −€1,000 |

**Chargers** (`chargers.csv`)

| | DC-50 | DC-200 | DC-400 |
|---|---:|---:|---:|
| Power (two spots) | 50 kW | 200 kW | 400 kW |
| Purchase per year | €3,000 | €10,000 | €16,000 |
| Maintenance per year | €1,000 | €1,500 | €2,000 |

**Tours** (`routes.csv`): 20 tours, 3,335 km per day, 2,055 km of them with toll

<details>
<summary><b>List of tours</b></summary>

| Tour | Name | Distance | Toll distance | Departure | Return |
|---|---|---:|---:|:---:|:---:|
| `t-4` | Short-Haul | 250 km | 150 km | 06:45 | 17:15 |
| `t-5` | Short-Haul | 250 km | 150 km | 06:30 | 17:00 |
| `t-6` | Short-Haul | 250 km | 150 km | 06:00 | 16:30 |
| `s-1` | Location A | 120 km | 32 km | 05:30 | 15:30 |
| `s-2` | Location A | 120 km | 32 km | 06:00 | 16:00 |
| `s-3` | Location A | 120 km | 32 km | 09:00 | 16:00 |
| `s-4` | Location A | 120 km | 32 km | 06:30 | 16:30 |
| `w1` | Location A | 100 km | 32 km | 05:30 | 15:30 |
| `w2` | Location A | 100 km | 32 km | 08:00 | 18:00 |
| `w3` | Location A | 100 km | 32 km | 06:45 | 16:45 |
| `w4` | Location A | 100 km | 32 km | 06:00 | 16:00 |
| `w5` | Location A | 100 km | 32 km | 07:00 | 17:00 |
| `w6` | Location A | 100 km | 32 km | 05:30 | 15:30 |
| `w7` | Location A | 100 km | 32 km | 07:15 | 17:15 |
| `r1` | Multi-Stop | 285 km | 259 km | 18:00 | 22:30 |
| `r2` | Multi-Stop | 250 km | 220 km | 16:30 | 21:45 |
| `r3` | Location B | 235 km | 219 km | 17:45 | 21:30 |
| `h3` | Location C | 180 km | 160 km | 18:45 | 22:45 |
| `h4` | Location C | 180 km | 160 km | 18:30 | 22:30 |
| `k1` | Location D | 275 km | 235 km | 16:30 | 22:30 |

</details>

Prices, grid connection, storage and solar parameters are defined as constants at the top of each script (list:
[docs/model.md](docs/model.md#time-prices-and-site)).

Data sources:

- Tours, trucks, chargers and prices: planning data provided by the university for the case study
- Solar parameters (yield, investment, lifetime, feed-in tariff): assumptions based on typical average values

## Project structure

```text
ev-fleet-linear-optimization/
├── 1_base_model/
├── 2_charging_comfort_and_co2/
├── 3_day_night_tariffs/
├── 4_solar_power/
├── 5_integrated_version/
├── docs/
│   ├── model.md                   mathematical model
│   ├── demo/                      demo video (MP4)
│   └── figures/
├── CHANGELOG.md                   version history
├── requirements.txt
└── README.md
```

Files in each scenario folder:

```text
├── optimize.py                    data preparation, model, solver
├── optimize_minimal.py            model only (1_base_model)
├── create_dashboards.py           dashboards (scenarios 1 to 4)
├── create_csv_exports.py          tables (scenarios 1 to 4)
├── raw_data/                      input data
├── csv_exports/                   result tables
└── dashboards/                    charts (PNG)
```

## Versioning

The project uses [Semantic Versioning](https://semver.org/). Releases are tagged as `vMAJOR.MINOR.PATCH` and listed under
[Releases](https://github.com/NicoBauer1/ev-fleet-linear-optimization/releases). Changes are documented in the
[changelog](CHANGELOG.md).

| Version | Date | Content |
|---|---|---|
| [v1.0.0](https://github.com/NicoBauer1/ev-fleet-linear-optimization/releases/tag/v1.0.0) | 2026-12-26 | Five scenarios, model documentation, demo video |

## Contact

Nico Bauer, Baden-Wuerttemberg Cooperative State University Stuttgart

Questions: [code@nico-bauer.com](mailto:code@nico-bauer.com)

<img src=".github/footer.svg" width="100%" alt="Nico Bauer, Baden-Wuerttemberg Cooperative State University Stuttgart, code@nico-bauer.com">
