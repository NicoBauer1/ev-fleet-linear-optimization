# Mathematical model

Mixed-integer linear program (MILP) for the investment decisions and the daily operation of a truck depot. The time
horizon is one typical day with 96 time steps of 15 minutes and cyclic boundary conditions. One year has 260 operating
days. All scenarios use the same model with the following extensions:

| Scenario | Script | No spot switch, C9.6 | [Day/night prices](#daynight-prices) | [Solar plant, C15](#solar-power) |
|---|---|:---:|:---:|:---:|
| 1 Base model | [`optimize.py`](../1_base_model/optimize.py), [`optimize_minimal.py`](../1_base_model/optimize_minimal.py) | – | – | – |
| 2 Charging comfort and CO₂ | [`optimize.py`](../2_charging_comfort_and_co2/optimize.py) | yes | – | – |
| 3 Day/night tariffs | [`optimize.py`](../3_day_night_tariffs/optimize.py) | yes | yes | – |
| 4 Solar power | [`optimize.py`](../4_solar_power/optimize.py) | yes | yes | yes |
| 5 Integrated version | [`optimize.py`](../5_integrated_version/optimize.py) | yes | – | – |

In the scripts of scenarios 1 to 4, the constraint names start with the group number, for example `C2_max_succ_0`. The
integrated version uses the same constraints without numbers.

**Contents:** [Tour chains](#tour-chains) · [Sets](#sets) · [Parameters](#parameters) ·
[Preprocessing](#preprocessing) · [Decision variables](#decision-variables) · [Objective](#objective) ·
[Constraints](#constraints) · [Day/night prices](#daynight-prices) · [Solar power](#solar-power) ·
[Linearization](#linearization) · [Size](#size) · [Solver settings](#solver-settings)

## Tour chains

The model does not contain an index for individual trucks. The binary variable $x_{ij}$ links tour $j$ to its
predecessor $i$ if the departure and return times are compatible. Linked tours form a chain, and each chain is driven by
one truck. A chain is identified by its first tour.

This formulation avoids symmetric solutions. Trucks of the same type are interchangeable, so an index per truck would
result in many equivalent solutions.

In the result files, a chain is called slot. Tours are numbered from 0 in the order of `routes.csv`. Example: slot 2 is
the truck that starts with tour 2 (`t-6`).

## Sets

| Symbol | Index in the scripts | Meaning | Size |
|---|---|---|---:|
| $I$ | `i`, `j`, `k` | tours; $i$ also stands for the chain that starts with tour $i$ | 20 |
| $T$ | `t` | steps of 15 minutes; step 0 starts at 00:00, step 95 is followed by step 0 | 96 |
| $V$ | `t` | truck types, index $v$: `Diesel`, `BET-414`, `BET-621` | 3 |
| $V_E$ | `et` | electric truck types, index $e$: `BET-414`, `BET-621` | 2 |
| $C$ | `ct` | charger types, index $c$: `DC-50`, `DC-200`, `DC-400` | 3 |
| $Q$ | `k` | positions for chargers at the depot, index $q$ | 3 |
| $S$ | `s` | charging spots; $S_q$ is the pair of spots at position $q$ | 6 |
| $A$ | keys of `x` | pairs of tours $i$, $j$ that one truck can drive one after the other | 71 |
| $I_t$ | `tour_active` | tours that are on the road in step $t$ | 0 to 14 |
| $T_N$ | `night_intervals` | steps $t$ for which $t$ and the next step both lie between 18:00 and 06:00 | 47 |

## Parameters

Tours, trucks and chargers are read from the CSV files in `raw_data/`. All other values are constants at the top of each
script.

### Trucks

| | Diesel-40t | BET-414 | BET-621 |
|---|---:|---:|---:|
| Purchase, € per year | 24,000 | 50,000 | 60,000 |
| Maintenance, € per year | 6,000 | 5,000 | 6,000 |
| Vehicle tax, € per year | 556 | 0 | 0 |
| GHG quota credit, € per year | 0 | −1,000 | −1,000 |
| **Fixed cost per truck, € per year** | **30,556** | **54,000** | **65,000** |
| Consumption per 100 km | 26 L | 105 kWh | 110 kWh |
| Battery $B_e$, kWh | | 414 | 621 |
| Highest charging power $\hat P_e$, kW | | 400 | 400 |

### Chargers

| | DC-50 | DC-200 | DC-400 |
|---|---:|---:|---:|
| Power $R_c$, shared by two spots, kW | 50 | 200 | 400 |
| Purchase, € per year | 3,000 | 10,000 | 16,000 |
| Maintenance, € per year | 1,000 | 1,500 | 2,000 |
| **Cost per charger, € per year** | **4,000** | **11,500** | **18,000** |

### Time, prices and site

| Parameter | Constant | Value |
|---|---|---:|
| Operating days | `OPERATING_DAYS` | 260 per year |
| Length of a step $\Delta$ | `INTERVAL_HOURS` | 0.25 h |
| Diesel | `DIESEL_PRICE` | 1.60 €/L |
| Toll, diesel trucks only | `TOLL_RATE` | 0.34 €/km |
| Energy price | `ELECTRICITY_ENERGY_PRICE` | 0.25 €/kWh |
| Base fee | `ELECTRICITY_BASE_FEE` | €1,000 per year |
| Demand charge for the peak grid import | `ELECTRICITY_DEMAND_CHARGE` | 150 €/kW per year |
| Positions for chargers | `MAX_CHARGERS` | 3 |
| Spots per charger | `CHARGING_SPOTS_PER_CHARGER` | 2 |
| Grid connection | `GRID_MAX_POWER_BASE` | 500 kW |
| Grid upgrade, optional | `GRID_UPGRADE_POWER`, `GRID_UPGRADE_COST` | 500 kW for €10,000 per year |
| Storage power, optional, up to 500 kW | `STORAGE_CAPEX_POWER` | 30 €/kW per year |
| Storage capacity, optional, up to 1,000 kWh | `STORAGE_CAPEX_CAPACITY` | 350 €/kWh per year |
| Storage maintenance | `STORAGE_OPEX_RATE` | 2% of the two items above |
| Storage efficiency $\eta$, charge and discharge together | `STORAGE_EFFICIENCY` | 98% |
| Usable share of the storage capacity | `STORAGE_DOD` | 97.5% |

## Preprocessing

Values calculated before the optimization:

- **Time steps:** departure and return times are converted to time steps (06:45 = step 27). A tour is active from the
  step of departure to the step before the return. $t_j$ is the departure step of tour $j$.
- **Energy demand:** $E_{je}$ is the distance of tour $j$ multiplied by the consumption of truck type $e$. The energy is
  distributed evenly over the time steps of the tour ($\bar E_{je}$ kWh per step).
- **Feasibility:** $w_{ie}$ is set to 0 if a tour needs more energy than the battery capacity. In this data set, all tours
  are feasible for both electric trucks. The longest tour (`r1`, 285 km) needs 299 kWh with a BET-414 and 314 kWh with a
  BET-621.
- **Compatible pairs:** tour $j$ can follow tour $i$ if it departs at or after the return of tour $i$. All 71 pairs
  consist of a day tour and an evening tour, so each truck drives a maximum of two tours per day.
- **Tour cost:** fuel and toll for diesel trucks, electricity for electric trucks, multiplied by 260 days.

Lower bound for the fleet size: 14 trucks, because all 14 day tours are active between 09:00 and 15:30.

## Decision variables

The first table contains the decision variables, the second one the dependent variables. Truck $i$ is the truck that
drives chain $i$. All continuous variables are non-negative.

| Symbol | Name in the scripts | Type | Number | Meaning |
|---|---|---|---:|---|
| $N_v$ | `num_trucks_type` | integer | 3 | trucks of type $v$ |
| $z_c$ | `z` | integer, 0 to 3 | 3 | chargers of type $c$ |
| $b_{qc}$ | `charger_type_at_pos` | binary | 9 | charger of type $c$ stands at position $q$ |
| $g$ | `grid_upgrade` | binary | 1 | the grid connection is upgraded |
| $P_{\mathrm{st}}$ | `storage_power` | continuous | 1 | power of the storage in kW, at most 500 |
| $E_{\mathrm{st}}$ | `storage_capacity` | continuous | 1 | capacity of the storage in kWh, at most 1,000 |
| $w_{iv}$ | `w` | binary | 60 | tour $i$ is driven by truck type $v$ |
| $x_{ij}$ | `x` | binary | 71 | tour $j$ is the next tour after tour $i$ |
| $y_i$ | `y` | binary | 20 | tour $i$ is the start of a chain |
| $a_{ist}$ | `at_spot` | binary | 11,520 | truck $i$ is plugged in at spot $s$ |
| $P_{it}$ | `power` | continuous | 1,920 | charging power of truck $i$ in kW |
| $P_t^+$ | `storage_charge` | continuous | 96 | power into the storage in kW |
| $P_t^-$ | `storage_discharge` | continuous | 96 | power out of the storage in kW |
| $m_t$ | `storage_mode` | binary | 96 | the storage may charge (1) or discharge (0) |

| Symbol | Name in the scripts | Type | Number | Meaning |
|---|---|---|---:|---|
| $n_{iv}$ | `start_type` | binary | 60 | chain $i$ is driven by truck type $v$ |
| $\varepsilon_i$ | `etruck_active` | binary | 20 | chain $i$ has an electric truck |
| $\tau_{ie}$ | `etruck_type` | binary | 40 | chain $i$ has an electric truck of type $e$ |
| $\kappa_{ij}$ | `tour_in_chain` | binary | 400 | tour $j$ belongs to electric chain $i$ |
| $o_{it}$ | `on_any_tour` | binary | 1,920 | truck $i$ is on tour |
| $d_{it}$ | `at_depot` | binary | 1,920 | truck $i$ is at the depot |
| $\ell_{it}$ | `soc` | continuous | 1,920 | state of charge in kWh at the start of the step |
| $u_{it}$ | `energy_use` | continuous | 1,920 | energy used for driving in kWh |
| $h_{ijet}$ | `aux` | binary | 26,560 | product of $\kappa_{ij}$ and $\tau_{ie}$, one per step $t$ |
| $h_{ije}$ | `aux_min` | binary | 800 | product of $\kappa_{ij}$ and $\tau_{ie}$ |
| $\delta_s$ | `spot_active` | binary | 6 | spot $s$ exists |
| $R_s$ | `spot_charger_power` | continuous | 6 | power of the charger at spot $s$ in kW |
| $p_{ist}$ | `aux_ps` | continuous | 11,520 | charging power of truck $i$ at spot $s$ in kW |
| $\beta$ | `uses_etruck` | binary | 1 | there is at least one electric truck |
| $G_t$ | `grid_load` | continuous | 96 | charging power of all trucks in kW |
| $L_t$ | `grid_import` | continuous | 96 | grid import in kW |
| $P_{\mathrm{peak}}$ | `peak_grid_import` | continuous | 1 | highest grid import in kW |
| $E_t$ | `storage_soc` | continuous | 96 | energy in the storage in kWh |

## Objective

Minimization of the total cost per year. With a constant electricity price, the electricity cost is included in the tour
cost, because each truck charges exactly the energy used by its tours.

```math
\min Z = Z_{\mathrm{trucks}} + Z_{\mathrm{tours}} + Z_{\mathrm{chargers}}
       + Z_{\mathrm{power}} + Z_{\mathrm{upgrade}} + Z_{\mathrm{storage}}
```

```math
\begin{aligned}
Z_{\mathrm{trucks}} &= \textstyle\sum_{v} c^{\mathrm{truck}}_{v} \, N_v
  && \text{purchase, maintenance, vehicle tax, minus GHG quota credit} \\
Z_{\mathrm{tours}} &= \textstyle\sum_{i} \sum_{v} c^{\mathrm{tour}}_{iv} \, w_{iv}
  && \text{fuel and toll, or energy} \\
Z_{\mathrm{chargers}} &= \textstyle\sum_{c} c^{\mathrm{charger}}_{c} \, z_c
  && \text{purchase and maintenance} \\
Z_{\mathrm{power}} &= 1000 + 150 \, P_{\mathrm{peak}}
  && \text{base fee and demand charge} \\
Z_{\mathrm{upgrade}} &= 10000 \, g
  && \text{grid upgrade} \\
Z_{\mathrm{storage}} &= 1.02 \, (30 \, P_{\mathrm{st}} + 350 \, E_{\mathrm{st}})
  && \text{power, capacity and their maintenance}
\end{aligned}
```

## Constraints

The constraints are divided into 15 groups:

![Overview of the 15 groups of constraints in three blocks: trucks and tours (C1, C2, C3, C5, C6), charging at the depot
(C4, C7 to C11) and energy (C12 to C15)](figures/constraint-groups.svg)

Products of two variables are implemented as three linear constraints (see [Linearization](#linearization)). Time step 95
is followed by time step 0.

### C1 Tour assignment

Each tour is driven by exactly one truck type.

```math
\text{C1.1} \quad \sum_{v \in V} w_{iv} = 1 \qquad \forall i \in I
```

### C2 Chaining

Each tour has a maximum of one successor. It is either the start of a chain or has exactly one predecessor. Linked tours
use the same truck type.

```math
\begin{aligned}
\text{C2.1} \quad & \sum_{j : (i,j) \in A} x_{ij} \le 1 && \forall i \in I \\
\text{C2.2} \quad & y_j + \sum_{i : (i,j) \in A} x_{ij} = 1 && \forall j \in I \\
\text{C2.3a} \quad & x_{ij} \le 1 + w_{iv} - w_{jv} && \forall (i,j) \in A, \; v \in V \\
\text{C2.3b} \quad & x_{ij} \le 1 - w_{iv} + w_{jv} && \forall (i,j) \in A, \; v \in V
\end{aligned}
```

### C3 Fleet size

Each chain requires one truck of its type.

```math
\begin{aligned}
\text{C3.1} \quad & n_{iv} = y_i \cdot w_{iv} && \forall i \in I, \; v \in V \\
\text{C3.2} \quad & N_v \ge \sum_{i \in I} n_{iv} && \forall v \in V
\end{aligned}
```

### C4 Charging infrastructure

The number of chargers is limited to three. At least one charger is required if the fleet contains electric trucks.

```math
\begin{aligned}
\text{C4.1} \quad & \sum_{c \in C} z_c \le 3 \\
\text{C4.2a} \quad & \beta \ge N_e / 100 && \forall e \in V_E \\
\text{C4.2b} \quad & \sum_{c \in C} z_c \ge \beta
\end{aligned}
```

### C5 Electric chains

A chain is electric if its first tour is driven by an electric truck. Each electric chain has exactly one truck type.

```math
\begin{aligned}
\text{C5.1} \quad & \varepsilon_i = y_i \cdot \sum_{e \in V_E} w_{ie} && \forall i \in I \\
\text{C5.2} \quad & \tau_{ie} = \varepsilon_i \cdot w_{ie} && \forall i \in I, \; e \in V_E \\
\text{C5.3} \quad & \sum_{e \in V_E} \tau_{ie} = \varepsilon_i && \forall i \in I
\end{aligned}
```

### C6 Tours of a chain

A tour belongs to the same chain as its predecessor. Each electric tour belongs to exactly one electric chain.

```math
\begin{aligned}
\text{C6.1} \quad & \kappa_{ii} = \varepsilon_i && \forall i \in I \\
\text{C6.2a} \quad & \kappa_{ij} \le \varepsilon_i && \forall i \ne j \\
\text{C6.2b} \quad & \kappa_{ij} \ge \kappa_{ik} + x_{kj} - 1 && \forall i \ne j, \; (k,j) \in A \\
\text{C6.3} \quad & \sum_{i \in I} \kappa_{ij} = \sum_{e \in V_E} w_{je} && \forall j \in I
\end{aligned}
```

### C7 Presence at the depot

An electric truck is at the depot if none of its tours is active.

```math
\begin{aligned}
\text{C7.1a} \quad & o_{it} \le \sum_{j \in I_t} \kappa_{ij} && \forall i \in I, \; t \in T \\
\text{C7.1b} \quad & o_{it} \ge \kappa_{ij} && \forall i \in I, \; t \in T, \; j \in I_t \\
\text{C7.1c} \quad & o_{it} = 0 && \forall i \in I, \; t \in T \text{ without tours on the road} \\
\text{C7.2} \quad & d_{it} = \varepsilon_i \cdot (1 - o_{it}) && \forall i \in I, \; t \in T
\end{aligned}
```

### C8 State of charge

The state of charge results from charging and driving, is limited by the battery capacity and is cyclic over one day. It
must cover the energy demand of the tour at departure. Charging is only possible at the depot.

```math
\begin{aligned}
\text{C8.1} \quad & u_{it} = \sum_{e \in V_E} \sum_{j \in I_t} \bar E_{je} \, h_{ijet},
  \quad h_{ijet} = \kappa_{ij} \cdot \tau_{ie} && \forall i \in I, \; t \in T \\
\text{C8.2a} \quad & \ell_{it} \le \sum_{e \in V_E} B_e \, \tau_{ie} && \forall i \in I, \; t \in T \\
\text{C8.2b} \quad & \ell_{it} \le 700 \, \varepsilon_i && \forall i \in I, \; t \in T \\
\text{C8.3} \quad & \ell_{i,t+1} = \ell_{it} + \Delta \, P_{it} - u_{it}
  && \forall i \in I, \; t = 0, \dots, 94 \\
\text{C8.4} \quad & \ell_{i,0} = \ell_{i,95} + \Delta \, P_{i,95} - u_{i,95} && \forall i \in I \\
\text{C8.5} \quad & \ell_{i,t_j} \ge E_{je} \, h_{ije},
  \quad h_{ije} = \kappa_{ij} \cdot \tau_{ie} && \forall i, j \in I, \; e \in V_E \\
\text{C8.6} \quad & P_{it} \le \Bigl( \sum_{e \in V_E} \hat P_e \, \tau_{ie} \Bigr) \cdot d_{it}
  && \forall i \in I, \; t \in T
\end{aligned}
```

### C9 Chargers and charging spots

Each position has a maximum of one charger. A spot is used by one truck at a time, and a truck uses one spot at a time.
Charging requires a connection to a spot.

```math
\begin{aligned}
\text{C9.1} \quad & \sum_{c \in C} b_{qc} \le 1 && \forall q \in Q \\
\text{C9.2} \quad & \sum_{q \in Q} b_{qc} = z_c && \forall c \in C \\
\text{C9.3a} \quad & R_s = \sum_{c \in C} R_c \, b_{qc} && \forall q \in Q, \; s \in S_q \\
\text{C9.3b} \quad & \delta_s = \sum_{c \in C} b_{qc} && \forall q \in Q, \; s \in S_q \\
\text{C9.4} \quad & \sum_{i \in I} a_{ist} \le \delta_s && \forall s \in S, \; t \in T \\
\text{C9.5} \quad & \sum_{s \in S} a_{ist} \le d_{it} && \forall i \in I, \; t \in T \\
\text{C9.6} \quad & a_{ist} + a_{i,s',t+1} + d_{i,t+1} \le 2
  && \forall i \in I, \; t \in T, \; q \in Q, \; s, s' \in S_q, \; s \ne s' \\
\text{C9.7} \quad & P_{it} \le 500 \sum_{s \in S} a_{ist} && \forall i \in I, \; t \in T
\end{aligned}
```

**C9.6** is the comfort constraint of scenarios 2 to 5. A truck that stays at the depot does not switch to the other spot
of the same charger. Without this constraint such switches can occur, because they have no cost in the model. In the
comments of the base model, C9.7 has the number C9.6.

### C10 Night rule

No staff is available between 18:00 and 06:00. Trucks are only connected when they return from a tour and disconnected
when they depart.

```math
\begin{aligned}
\text{C10.1a} \quad & a_{ist} \le a_{i,s,t+1} + o_{i,t+1} && \forall i \in I, \; s \in S, \; t \in T_N \\
\text{C10.1b} \quad & a_{i,s,t+1} \le a_{ist} + o_{it} && \forall i \in I, \; s \in S, \; t \in T_N
\end{aligned}
```

The last time step of the night is excluded, because staff is available from 06:00.

### C11 Power sharing

The two spots of a charger share its power.

```math
\begin{aligned}
\text{C11.1a} \quad & p_{ist} = P_{it} \cdot a_{ist} && \forall i \in I, \; s \in S, \; t \in T \\
\text{C11.1b} \quad & \sum_{i \in I} \sum_{s \in S_q} p_{ist} \le R_{s'}
  && \forall q \in Q, \; t \in T, \; s' \text{ the first spot in } S_q
\end{aligned}
```

### C12 Grid load

The grid load is the sum of the charging power of all trucks.

```math
\text{C12.1} \quad G_t = \sum_{i \in I} P_{it} \qquad \forall t \in T
```

### C13 Grid connection

The grid import covers the charging load and the battery storage. It is limited by the grid connection, which can be
extended by the optional upgrade. The highest grid import is the peak load used for the demand charge.

```math
\begin{aligned}
\text{C13.1} \quad & L_t = G_t + P_t^+ - P_t^- && \forall t \in T \\
\text{C13.2} \quad & L_t \le 500 + 500 \, g && \forall t \in T \\
\text{C13.3} \quad & P_{\mathrm{peak}} \ge L_t && \forall t \in T
\end{aligned}
```

### C14 Battery storage

Charging and discharging are limited by the storage power. The usable capacity is 97.5%, and the state of charge is
cyclic over one day. Simultaneous charging and discharging is excluded.

```math
\begin{aligned}
\text{C14.1a, b} \quad & P_t^+ \le P_{\mathrm{st}}, \quad P_t^- \le P_{\mathrm{st}} && \forall t \in T \\
\text{C14.2} \quad & E_t \le 0.975 \, E_{\mathrm{st}} && \forall t \in T \\
\text{C14.3} \quad & E_{t+1} = E_t + \Delta \sqrt{\eta} \, P_t^+ - \frac{\Delta}{\sqrt{\eta}} \, P_t^-
  && t = 0, \dots, 94 \\
\text{C14.4} \quad & E_0 = E_{95} + \Delta \sqrt{\eta} \, P_{95}^+ - \frac{\Delta}{\sqrt{\eta}} \, P_{95}^- \\
\text{C14.5a, b} \quad & P_t^+ \le P_{\mathrm{st}} \cdot m_t, \quad P_t^- \le P_{\mathrm{st}} \cdot (1 - m_t)
  && \forall t \in T
\end{aligned}
```

## Day/night prices

Scenarios 3 and 4 use two electricity prices:

| Time of day | Constant | Price $\pi_t$ |
|---|---|---:|
| 06:00 to 22:00, daytime electricity | `ELECTRICITY_ENERGY_PRICE_DAY` | 0.25 €/kWh |
| 22:00 to 06:00, night-rate electricity | `ELECTRICITY_ENERGY_PRICE_NIGHT` | 0.18 €/kWh |

The electricity cost depends on the time of charging and is calculated from the grid import. The tour cost of electric
trucks in $Z_{\mathrm{tours}}$ is set to 0, and the following term is added to the objective function:

```math
Z_{\mathrm{energy}} = 260 \, \Delta \sum_{t \in T} \pi_t \, L_t
```

Storage losses and self-consumed solar power are included, because the price applies to the grid import. The night rate
starts at 22:00, the night rule (C10) at 18:00.

## Solar power

Scenario 4 includes an optional solar plant (PV) with up to 500 kWp on the roof of the depot.

| Parameter | Constant | Value |
|---|---|---:|
| Purchase | `PV_CAPEX_PER_KWP` | 950 €/kWp |
| Lifetime and interest rate | `PV_LIFETIME`, `PV_INTEREST_RATE` | 25 years, 4% |
| Annuity factor $\alpha$ | `PV_ANNUITY_FACTOR` | 0.0640 |
| Maintenance | `PV_OPEX_RATE` | 1.5% on top of the annuity |
| Yield | `PV_YIELD_KWH_PER_KWP` | 950 kWh/kWp per year |
| Daily profile $\varphi_t$ | `PV_DAILY_PROFILE_NORMALIZED` | 96 values, above 0 from 06:00 to 19:15 |
| Feed-in tariff | `PV_FEED_IN_TARIFF` | 0.07 €/kWh |

| Symbol | Name in the script | Type | Number | Meaning |
|---|---|---|---:|---|
| $K$ | `pv_capacity` | continuous, 0 to 500 | 1 | size of the solar plant in kWp |
| $F_t$ | `pv_generation` | continuous | 96 | generation in kW |
| $F_t^{\mathrm{self}}$ | `pv_self_consumption` | continuous | 96 | solar power that charges trucks directly, in kW |
| $F_t^{\mathrm{st}}$ | `pv_to_storage` | continuous | 96 | solar power into the storage in kW |
| $F_t^{\mathrm{feed}}$ | `pv_feed_in` | continuous | 96 | feed-in in kW |

The yearly yield is distributed over the 260 operating days (3.65 kWh per kWp and day) and over the time steps of the day.
The result is the generation in kW per installed kWp (`pv_output_factor`):

```math
f_t = \frac{\varphi_t}{\sum_{r \in T} \varphi_r} \cdot \frac{950}{260} \cdot \frac{1}{\Delta}
```

The maximum value is 0.448 around noon. A plant with 500 kWp generates up to 224 kW.

### C15 Solar plant

Solar power is used for charging, stored or fed into the grid. Self-consumption is limited by the charging load.

```math
\begin{aligned}
\text{C15.1} \quad & F_t = f_t \, K && \forall t \in T \\
\text{C15.2} \quad & F_t = F_t^{\mathrm{self}} + F_t^{\mathrm{st}} + F_t^{\mathrm{feed}} && \forall t \in T \\
\text{C15.3} \quad & F_t^{\mathrm{self}} \le G_t && \forall t \in T \\
\text{C15.4} \quad & F_t^{\mathrm{st}} \le P_{\mathrm{st}} && \forall t \in T \\
\text{C15.6} \quad & P_t^+ \ge F_t^{\mathrm{st}} && \forall t \in T
\end{aligned}
```

C15.5 is only a comment in the script. In C13.1, the solar power is subtracted from the grid import:

```math
\text{C13.1} \quad L_t = G_t + (P_t^+ - F_t^{\mathrm{st}}) - P_t^- - F_t^{\mathrm{self}} \qquad \forall t \in T
```

The yearly cost of the plant minus the feed-in revenue is added to the objective function:

```math
Z_{\mathrm{pv}} = 1.015 \cdot 950 \, \alpha \, K - 260 \, \Delta \cdot 0.07 \sum_{t \in T} F_t^{\mathrm{feed}},
\qquad \alpha = \frac{0.04 \cdot 1.04^{25}}{1.04^{25} - 1}
```

## Linearization

**Product of two binary variables** (C3.1, C5.1, C5.2, C7.2, C8.1, C8.5): $f = f_1 \cdot f_2$ is replaced by three
inequalities:

```math
f \le f_1, \qquad f \le f_2, \qquad f \ge f_1 + f_2 - 1
```

**Product of a continuous and a binary variable** (C11.1a), with an upper bound of 500 kW for the charging power:

```math
p_{ist} \le P_{it}, \qquad p_{ist} \le 500 \, a_{ist}, \qquad p_{ist} \ge P_{it} - 500 \, (1 - a_{ist})
```

**Products linearized by Gurobi** (C8.6, C14.5): these constraints are written as products in the scripts. Each product
contains a binary variable, so Gurobi can replace it by linear constraints.

**Big-M constants:** the constants for energy and power are based on the physical limits. Small values result in a
tighter LP relaxation.

| Constant | Used in | Limit it stands for |
|---:|---|---|
| 700 kWh, `BIG_M_SOC` | C8.2b | largest truck battery, 621 kWh |
| 500 kW, `BIG_M_POWER` | C9.7, C11.1a | highest charging power of a truck, 400 kW |
| 100 | C4.2a | number of trucks of one type, at most 20 |

## Size

| Variables | Scenarios 1, 2, 3 and 5 | Scenario 4 |
|---|---:|---:|
| binary | 43,504 | 43,504 |
| integer | 6 | 6 |
| continuous | 17,769 | 18,154 |
| **total** | **61,279** | **61,664** |

| Group | Constraints | Group | Constraints |
|---|---:|---|---:|
| C1 Tour assignment | 20 | C9 Chargers and charging spots | 15,954 |
| C2 Chaining | 460 | C10 Night rule | 11,280 |
| C3 Fleet size | 183 | C11 Power sharing | 34,848 |
| C4 Charging infrastructure | 4 | C12 Grid load | 96 |
| C5 Electric chains | 200 | C13 Grid connection | 288 |
| C6 Tours of a chain | 1,769 | C14 Battery storage | 576 |
| C7 Presence at the depot | 20,960 | **total, scenarios 2, 3 and 5** | **179,118** |
| C8 State of charge | 92,480 | C15 Solar plant, only scenario 4 | 480 |

- Scenario 1 does not contain C9.6 (11,520 constraints) and has 167,598 constraints.
- The result files show 2,112 constraints less per scenario, because Gurobi counts the products in C8.6 and C14.5
  separately: 165,486 in scenario 1, 177,006 in scenarios 2, 3 and 5, 177,486 in scenario 4.
- Largest group of decision variables: assignment of trucks to charging spots with 20 chains × 6 spots × 96 time steps =
  11,520 binary variables.

## Solver settings

Gurobi parameters in the scripts (default values for all others):

| Setting | Parameter | Value |
|---|---|---|
| MIP gap | `MIPGap` | 4% in scenarios 1 to 4, 4.2% in the integrated version |
| Time limit | `TimeLimit` | 1,800 s |
| Threads | `Threads` | 0 (all available threads) |

The MIP gap is the relative difference between the best solution and the lower bound. A new run can return a different
solution, because the solver stops at the first solution within the gap.

[Back to the README](../README.md)
