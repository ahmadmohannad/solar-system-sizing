"""
Advanced Solar PV + Battery Sizing Optimizer

Uses limited short-term load data, monthly utility bills, and actual yearly
measurements to estimate and validate optimal PV and battery sizes.

Key Features:
- Naïve baseline sizing from utility bills
- Load profile reconstruction from 3-week sample
- Synthetic yearly data generation with variability
- Grid search optimization with Pareto analysis
- Validation against real yearly data
- Comprehensive visualization

Author: Advanced Solar Sizing Implementation
Date: October 23, 2025
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# ============================================================
# CONSTANTS
# ============================================================
ETA_PV = 0.8        # PV system efficiency
ETA_BATT = 0.9      # Battery round-trip efficiency
DOD = 0.8           # Depth of discharge
F_NIGHT = 0.5       # Fraction of daily energy used at night
ALPHA = 100         # Weight for unmet energy in objective function

# ============================================================
# STAGE 1: NAÏVE BASELINE
# ============================================================
def compute_baseline_sizing(bills_df):
    """
    Compute initial PV and battery sizes from utility bills.
    
    Args:
        bills_df: DataFrame with columns [month, total_kWh, days_in_month, avg_PSH]
    
    Returns:
        tuple: (P_pv0, E_batt0, E_day, avg_PSH)
    """
    print("\n" + "="*60)
    print("STAGE 1: NAÏVE BASELINE SIZING")
    print("="*60)
    
    # Add missing columns if not present
    if 'days_in_month' not in bills_df.columns:
        # Extract days from month column or use standard days
        bills_df['days_in_month'] = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    
    if 'avg_PSH' not in bills_df.columns:
        # Use typical PSH values for Lebanon by month
        bills_df['avg_PSH'] = [4.2, 4.8, 5.5, 6.2, 6.8, 7.0, 7.2, 6.8, 6.0, 5.2, 4.5, 4.0]
    
    # Calculate average daily energy from bills
    bills_df['E_day'] = bills_df['total_kWh'] / bills_df['days_in_month']
    E_day = bills_df['E_day'].mean()
    avg_PSH = bills_df['avg_PSH'].mean()
    
    print(f"\nAverage daily energy: {E_day:.2f} kWh/day")
    print(f"Average peak sun hours: {avg_PSH:.2f} hours")
    
    # Initial PV size
    P_pv0 = E_day / (avg_PSH * ETA_PV)
    print(f"\nInitial PV size (P_pv0): {P_pv0:.2f} kW")
    
    # Initial battery size
    E_batt0 = (E_day * F_NIGHT) / (ETA_BATT * DOD)
    print(f"Initial battery size (E_batt0): {E_batt0:.2f} kWh")
    
    return P_pv0, E_batt0, E_day, avg_PSH


# ============================================================
# STAGE 2: LOAD PROFILE EXTRACTION
# ============================================================
def extract_load_profiles(short_term_df):
    """
    Extract weekday and weekend 24-hour normalized load profiles from 3-week data.
    
    Args:
        short_term_df: DataFrame with [timestamp, load_kW]
    
    Returns:
        tuple: (weekday_profile, weekend_profile, weekday_residuals, weekend_residuals)
    """
    print("\n" + "="*60)
    print("STAGE 2: LOAD PROFILE EXTRACTION")
    print("="*60)
    
    # Ensure timestamp is datetime
    short_term_df['timestamp'] = pd.to_datetime(short_term_df['timestamp'])
    short_term_df['hour'] = short_term_df['timestamp'].dt.hour
    short_term_df['dayofweek'] = short_term_df['timestamp'].dt.dayofweek
    short_term_df['date'] = short_term_df['timestamp'].dt.date
    
    # Separate weekday (0-4) and weekend (5-6)
    weekday_data = short_term_df[short_term_df['dayofweek'] < 5].copy()
    weekend_data = short_term_df[short_term_df['dayofweek'] >= 5].copy()
    
    # Compute daily totals for normalization
    weekday_daily = weekday_data.groupby('date')['load_kW'].sum()
    weekend_daily = weekend_data.groupby('date')['load_kW'].sum()
    
    # Normalize each day to sum = 24 (average hourly fraction)
    weekday_data['normalized'] = 0.0
    weekend_data['normalized'] = 0.0
    
    for date in weekday_data['date'].unique():
        mask = weekday_data['date'] == date
        daily_total = weekday_data.loc[mask, 'load_kW'].sum()
        if daily_total > 0:
            weekday_data.loc[mask, 'normalized'] = (weekday_data.loc[mask, 'load_kW'] / daily_total) * 24
    
    for date in weekend_data['date'].unique():
        mask = weekend_data['date'] == date
        daily_total = weekend_data.loc[mask, 'load_kW'].sum()
        if daily_total > 0:
            weekend_data.loc[mask, 'normalized'] = (weekend_data.loc[mask, 'load_kW'] / daily_total) * 24
    
    # Average normalized profile by hour
    weekday_profile = weekday_data.groupby('hour')['normalized'].mean().values
    weekend_profile = weekend_data.groupby('hour')['normalized'].mean().values
    
    # Ensure profiles sum to 24
    weekday_profile = weekday_profile * (24 / weekday_profile.sum())
    weekend_profile = weekend_profile * (24 / weekend_profile.sum())
    
    # Calculate residuals (deviations from profile)
    weekday_residuals = []
    for date in weekday_data['date'].unique():
        mask = weekday_data['date'] == date
        day_data = weekday_data.loc[mask].sort_values('hour')
        if len(day_data) == 24:
            residuals = day_data['normalized'].values - weekday_profile
            weekday_residuals.append(residuals)
    
    weekend_residuals = []
    for date in weekend_data['date'].unique():
        mask = weekend_data['date'] == date
        day_data = weekend_data.loc[mask].sort_values('hour')
        if len(day_data) == 24:
            residuals = day_data['normalized'].values - weekend_profile
            weekend_residuals.append(residuals)
    
    weekday_residuals = np.array(weekday_residuals)
    weekend_residuals = np.array(weekend_residuals)
    
    print(f"\nWeekday profile extracted from {len(weekday_residuals)} days")
    print(f"Weekend profile extracted from {len(weekend_residuals)} days")
    print(f"Weekday profile sum: {weekday_profile.sum():.2f} (should be 24)")
    print(f"Weekend profile sum: {weekend_profile.sum():.2f} (should be 24)")
    
    return weekday_profile, weekend_profile, weekday_residuals, weekend_residuals


# ============================================================
# STAGE 2: SYNTHETIC YEAR RECONSTRUCTION
# ============================================================
def reconstruct_synthetic_year(bills_df, weekday_profile, weekend_profile, 
                               weekday_residuals, weekend_residuals):
    """
    Rebuild full-year hourly load data using profiles and bills.
    
    Args:
        bills_df: Monthly utility bills
        weekday_profile, weekend_profile: 24-hour normalized profiles
        weekday_residuals, weekend_residuals: Variability matrices
    
    Returns:
        DataFrame: Synthetic 8760-hour load data
    """
    print("\n" + "="*60)
    print("RECONSTRUCTING SYNTHETIC YEAR")
    print("="*60)
    
    synthetic_data = []
    start_date = datetime(2024, 1, 1)
    
    for _, row in bills_df.iterrows():
        # Handle month column - could be int or datetime string
        if isinstance(row['month'], str):
            month = int(row['month'].split('-')[1])  # Extract month from '2024-01'
        else:
            month = int(row['month'])
        total_kWh = row['total_kWh']
        days = int(row['days_in_month'])
        
        # Generate dates for this month
        month_start = datetime(2024, month, 1)
        
        for day in range(days):
            current_date = month_start + timedelta(days=day)
            is_weekend = current_date.weekday() >= 5
            
            # Select profile and residuals
            if is_weekend:
                profile = weekend_profile
                residuals = weekend_residuals
            else:
                profile = weekday_profile
                residuals = weekday_residuals
            
            # Random residual sample
            if len(residuals) > 0:
                random_residual = residuals[np.random.randint(0, len(residuals))]
            else:
                random_residual = np.zeros(24)
            
            # Apply profile with residuals
            day_profile = profile + random_residual
            day_profile = np.maximum(day_profile, 0.1)  # Ensure positive
            
            # Normalize back to 24
            day_profile = day_profile * (24 / day_profile.sum())
            
            # Scale to match monthly energy budget
            daily_budget = total_kWh / days
            hourly_load = day_profile * (daily_budget / 24)
            
            # Add to synthetic data
            for hour in range(24):
                timestamp = current_date + timedelta(hours=hour)
                synthetic_data.append({
                    'timestamp': timestamp,
                    'load_kW': hourly_load[hour]
                })
    
    synthetic_df = pd.DataFrame(synthetic_data)
    print(f"\nGenerated {len(synthetic_df)} hourly records")
    print(f"Total synthetic energy: {synthetic_df['load_kW'].sum():.2f} kWh")
    print(f"Target from bills: {bills_df['total_kWh'].sum():.2f} kWh")
    
    return synthetic_df


# ============================================================
# STAGE 2: SYNTHETIC IRRADIANCE GENERATION
# ============================================================
def generate_synthetic_irradiance(bills_df, n_hours=8760):
    """
    Generate hourly irradiance using cosine clear-sky model with variability.
    
    Args:
        bills_df: Bills with avg_PSH per month
        n_hours: Total hours (default 8760)
    
    Returns:
        ndarray: Hourly GHI values (W/m²)
    """
    print("\n" + "="*60)
    print("GENERATING SYNTHETIC IRRADIANCE")
    print("="*60)
    
    irradiance = np.zeros(n_hours)
    hour_idx = 0
    start_date = datetime(2024, 1, 1)
    
    for _, row in bills_df.iterrows():
        # Handle month column - could be int or datetime string
        if isinstance(row['month'], str):
            month = int(row['month'].split('-')[1])  # Extract month from '2024-01'
        else:
            month = int(row['month'])
        days = int(row['days_in_month'])
        avg_PSH = row['avg_PSH']
        
        for day in range(days):
            current_date = start_date + timedelta(days=hour_idx//24)
            
            # Daily cloudiness factor (±10% variation)
            cloud_factor = 1.0 + np.random.uniform(-0.1, 0.1)
            
            for hour in range(24):
                # Cosine curve: peak at noon, zero at night
                # PSH defines the width of the curve
                hour_angle = (hour - 12) / 12  # -1 to +1, centered at noon
                
                if abs(hour_angle) < 0.7:  # Daylight hours
                    # Cosine curve scaled by PSH
                    ghi = 1000 * np.cos(hour_angle * np.pi / 2) * cloud_factor
                    ghi = ghi * (avg_PSH / 5.0)  # Scale by PSH ratio
                    irradiance[hour_idx] = max(0, ghi)
                else:
                    irradiance[hour_idx] = 0
                
                hour_idx += 1
                if hour_idx >= n_hours:
                    break
            if hour_idx >= n_hours:
                break
        if hour_idx >= n_hours:
            break
    
    print(f"Generated {n_hours} hours of irradiance data")
    print(f"Average daily peak equivalent: {irradiance.sum() / n_hours * 24 / 1000:.2f} PSH")
    
    return irradiance


# ============================================================
# STAGE 2: GRID SEARCH OPTIMIZATION
# ============================================================
def simulate_energy_system(load_kW, irradiance_Wm2, P_pv, E_batt):
    """
    Simulate hourly energy system operation.
    
    Returns:
        tuple: (HUE, EEL, total_pv_generated)
    """
    n_hours = len(load_kW)
    SOC_min = E_batt * (1 - DOD)
    SOC_max = E_batt
    
    soc = SOC_max
    HUE = 0
    EEL = 0.0
    total_pv = 0.0
    
    for t in range(n_hours):
        # PV generation
        pv_gen = P_pv * (irradiance_Wm2[t] / 1000.0)
        total_pv += pv_gen
        
        # Net power
        net = pv_gen - load_kW[t]
        
        if net > 0:
            # Charge battery
            charge = net * ETA_BATT
            new_soc = soc + charge
            if new_soc > SOC_max:
                EEL += (new_soc - SOC_max)
                soc = SOC_max
            else:
                soc = new_soc
        else:
            # Discharge battery
            discharge = -net / ETA_BATT
            new_soc = soc - discharge
            if new_soc < SOC_min:
                HUE += 1
                soc = SOC_min
            else:
                soc = new_soc
    
    return HUE, EEL, total_pv


def optimize_system(synthetic_df, irradiance, P_pv0, E_batt0):
    """
    Grid search optimization over PV and battery sizes.
    
    Returns:
        DataFrame: Results for all tested configurations
    """
    print("\n" + "="*60)
    print("STAGE 2: OPTIMIZATION (Grid Search)")
    print("="*60)
    
    # Define search grid
    pv_range = np.linspace(0.7 * P_pv0, 1.3 * P_pv0, 11)
    batt_range = np.linspace(0.7 * E_batt0, 1.3 * E_batt0, 11)
    
    print(f"\nPV range: {pv_range[0]:.2f} - {pv_range[-1]:.2f} kW (11 values)")
    print(f"Battery range: {batt_range[0]:.2f} - {batt_range[-1]:.2f} kWh (11 values)")
    print(f"Total configurations: {len(pv_range) * len(batt_range)}")
    
    load_kW = synthetic_df['load_kW'].values
    n_hours = len(load_kW)
    
    results = []
    
    print("\nRunning simulations...")
    for i, P_pv in enumerate(pv_range):
        for j, E_batt in enumerate(batt_range):
            HUE, EEL, total_pv = simulate_energy_system(load_kW, irradiance, P_pv, E_batt)
            
            # Normalized metrics
            H = HUE / n_hours
            W = EEL / total_pv if total_pv > 0 else 0
            J = ALPHA * H + W
            
            results.append({
                'P_pv': P_pv,
                'E_batt': E_batt,
                'HUE': HUE,
                'EEL': EEL,
                'H': H,
                'W': W,
                'J': J
            })
        
        if (i + 1) % 3 == 0:
            print(f"  Progress: {(i+1)*len(batt_range)}/{len(pv_range)*len(batt_range)} configurations")
    
    results_df = pd.DataFrame(results)
    
    # Find optimal (min J)
    optimal_idx = results_df['J'].idxmin()
    optimal = results_df.loc[optimal_idx]
    
    # Find Pareto knee (closest to origin in H-W space)
    distances = np.sqrt(results_df['H']**2 + results_df['W']**2)
    knee_idx = distances.idxmin()
    knee = results_df.loc[knee_idx]
    
    print("\n" + "="*60)
    print("OPTIMAL DESIGN (Min Objective J):")
    print(f"  PV: {optimal['P_pv']:.2f} kW")
    print(f"  Battery: {optimal['E_batt']:.2f} kWh")
    print(f"  HUE: {optimal['HUE']:.0f} hours ({optimal['H']*100:.2f}%)")
    print(f"  EEL: {optimal['EEL']:.2f} kWh ({optimal['W']*100:.2f}%)")
    print(f"  J: {optimal['J']:.4f}")
    
    print("\nPARETO KNEE (Closest to origin):")
    print(f"  PV: {knee['P_pv']:.2f} kW")
    print(f"  Battery: {knee['E_batt']:.2f} kWh")
    print(f"  Distance: {distances[knee_idx]:.4f}")
    
    return results_df, optimal, knee


# ============================================================
# STAGE 3: VALIDATION
# ============================================================
def validate_against_real(real_df, irradiance_real, optimal_pv, optimal_batt):
    """
    Validate optimal design against real yearly data.
    
    Returns:
        dict: Real metrics
    """
    print("\n" + "="*60)
    print("STAGE 3: VALIDATION AGAINST REAL DATA")
    print("="*60)
    
    load_kW = real_df['load_kW'].values
    
    HUE_real, EEL_real, total_pv_real = simulate_energy_system(
        load_kW, irradiance_real, optimal_pv, optimal_batt
    )
    
    n_hours = len(load_kW)
    H_real = HUE_real / n_hours
    W_real = EEL_real / total_pv_real if total_pv_real > 0 else 0
    
    print(f"\nReal data metrics:")
    print(f"  HUE: {HUE_real:.0f} hours ({H_real*100:.2f}%)")
    print(f"  EEL: {EEL_real:.2f} kWh ({W_real*100:.2f}%)")
    
    return {
        'HUE_real': HUE_real,
        'EEL_real': EEL_real,
        'H_real': H_real,
        'W_real': W_real
    }


# ============================================================
# VISUALIZATION
# ============================================================
def create_visualizations(results_df, optimal, knee, synthetic_df, real_df, bills_df):
    """
    Generate three visualization plots.
    """
    print("\n" + "="*60)
    print("GENERATING VISUALIZATIONS")
    print("="*60)
    
    # Plot 1: Pareto Front
    plt.figure(figsize=(10, 6))
    scatter = plt.scatter(results_df['H']*100, results_df['W']*100, 
                         c=results_df['J'], cmap='viridis', s=100, alpha=0.6)
    plt.colorbar(scatter, label='Objective J')
    plt.scatter(optimal['H']*100, optimal['W']*100, 
               color='red', s=300, marker='*', label='Optimal (Min J)', zorder=5)
    plt.scatter(knee['H']*100, knee['W']*100, 
               color='orange', s=300, marker='D', label='Pareto Knee', zorder=5)
    plt.xlabel('Normalized Unmet Hours (H) [%]', fontsize=12)
    plt.ylabel('Normalized Excess Energy (W) [%]', fontsize=12)
    plt.title('Pareto Front: Unmet Energy vs Excess Energy', fontsize=14, fontweight='bold')
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig('pareto_curve.png', dpi=150)
    print("✓ Saved: pareto_curve.png")
    
    # Plot 2: Synthetic vs Real Load (random month)
    synthetic_df['timestamp'] = pd.to_datetime(synthetic_df['timestamp'])
    real_df['timestamp'] = pd.to_datetime(real_df['timestamp'])
    
    synthetic_df['month'] = synthetic_df['timestamp'].dt.month
    real_df['month'] = real_df['timestamp'].dt.month
    synthetic_df['day'] = synthetic_df['timestamp'].dt.day
    real_df['day'] = real_df['timestamp'].dt.day
    
    sample_month = 6  # June
    syn_month = synthetic_df[synthetic_df['month'] == sample_month].copy()
    real_month = real_df[real_df['month'] == sample_month].copy()
    
    syn_daily = syn_month.groupby('day')['load_kW'].mean()
    real_daily = real_month.groupby('day')['load_kW'].mean()
    
    plt.figure(figsize=(12, 6))
    days = np.arange(1, len(syn_daily) + 1)
    plt.plot(days, syn_daily.values, 'b-', linewidth=2, label='Synthetic Load', alpha=0.7)
    plt.plot(days, real_daily.values, 'r--', linewidth=2, label='Real Load')
    
    # Uncertainty band
    syn_upper = syn_daily.values * 1.1
    syn_lower = syn_daily.values * 0.9
    plt.fill_between(days, syn_lower, syn_upper, alpha=0.2, color='blue', 
                     label='±10% Synthetic Uncertainty')
    
    plt.xlabel('Day of Month', fontsize=12)
    plt.ylabel('Average Hourly Load (kW)', fontsize=12)
    plt.title(f'Load Comparison: June (Synthetic vs Real)', fontsize=14, fontweight='bold')
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig('load_overlay.png', dpi=150)
    print("✓ Saved: load_overlay.png")
    
    # Plot 3: Annual Monthly Totals
    syn_monthly = synthetic_df.groupby('month')['load_kW'].sum()
    real_monthly = real_df.groupby('month')['load_kW'].sum()
    
    plt.figure(figsize=(12, 6))
    months = np.arange(1, 13)
    x = np.arange(len(months))
    width = 0.35
    
    plt.bar(x - width/2, syn_monthly.values, width, label='Synthetic', alpha=0.8, color='#3498db')
    plt.bar(x + width/2, real_monthly.values, width, label='Real', alpha=0.8, color='#e74c3c')
    
    plt.xlabel('Month', fontsize=12)
    plt.ylabel('Total Energy (kWh)', fontsize=12)
    plt.title('Annual Energy Comparison: Monthly Totals', fontsize=14, fontweight='bold')
    plt.xticks(x, ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                   'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
    plt.legend()
    plt.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig('annual_totals.png', dpi=150)
    print("✓ Saved: annual_totals.png")
    
    plt.close('all')


# ============================================================
# MAIN EXECUTION
# ============================================================
def main():
    print("="*60)
    print("ADVANCED SOLAR PV + BATTERY SIZING OPTIMIZER")
    print("="*60)
    print("\nLoading input files...")
    
    # Load input files
    try:
        bills_df = pd.read_excel('simulated_utility_bill_data_lebanon_2024.xlsx')
        short_term_df = pd.read_excel('short_term_load_3weeks.xlsx')
        real_df = pd.read_excel('synthetic_residential_load_lb_2024_hourly.xlsx')
        irradiance_df = pd.read_excel('synthetic_irradiance_lebanon_hourly_2024 (2).xlsx')
        
        print("✓ All files loaded successfully")
    except FileNotFoundError as e:
        print(f"✗ Error loading files: {e}")
        print("\nRequired files:")
        print("  - simulated_utility_bill_data_lebanon_2024.xlsx")
        print("  - short_term_load_3weeks.xlsx")
        print("  - synthetic_residential_load_lb_2024_hourly.xlsx")
        print("  - synthetic_irradiance_lebanon_hourly_2024 (2).xlsx")
        return
    
    # Stage 1: Baseline sizing
    P_pv0, E_batt0, E_day, avg_PSH = compute_baseline_sizing(bills_df)
    
    # Stage 2a: Extract load profiles
    weekday_profile, weekend_profile, weekday_residuals, weekend_residuals = \
        extract_load_profiles(short_term_df)
    
    # Stage 2b: Reconstruct synthetic year
    synthetic_df = reconstruct_synthetic_year(
        bills_df, weekday_profile, weekend_profile, 
        weekday_residuals, weekend_residuals
    )
    
    # Stage 2c: Generate synthetic irradiance
    irradiance_synthetic = generate_synthetic_irradiance(bills_df)
    
    # Stage 2d: Optimization
    results_df, optimal, knee = optimize_system(
        synthetic_df, irradiance_synthetic, P_pv0, E_batt0
    )
    
    # Save results
    results_df.to_csv('results.csv', index=False)
    print("\n✓ Saved: results.csv")
    
    # Stage 3: Validation
    # Prepare real irradiance
    irr_col = [col for col in irradiance_df.columns if 'ghi' in col.lower() or 'irradiance' in col.lower()]
    if irr_col:
        irradiance_real = irradiance_df[irr_col[0]].values
    else:
        irradiance_real = irradiance_df.iloc[:, 1].values
    
    # Ensure matching lengths
    n_real = min(len(real_df), len(irradiance_real), 8760)
    real_df_trimmed = real_df.head(n_real).copy()
    irradiance_real_trimmed = irradiance_real[:n_real]
    
    real_metrics = validate_against_real(
        real_df_trimmed, irradiance_real_trimmed, optimal['P_pv'], optimal['E_batt']
    )
    
    # Compare synthetic vs real
    print("\n" + "="*60)
    print("COMPARISON: Synthetic vs Real")
    print("="*60)
    hue_diff = ((real_metrics['HUE_real'] - optimal['HUE']) / optimal['HUE']) * 100
    eel_diff = ((real_metrics['EEL_real'] - optimal['EEL']) / optimal['EEL']) * 100 if optimal['EEL'] > 0 else 0
    
    print(f"\nHUE difference: {hue_diff:+.1f}%")
    print(f"EEL difference: {eel_diff:+.1f}%")
    
    if hue_diff > 10:
        print("⚠ Synthetic data UNDERESTIMATED unmet energy (system less reliable than predicted)")
    elif hue_diff < -10:
        print("✓ Synthetic data OVERESTIMATED unmet energy (system more reliable than predicted)")
    else:
        print("✓ Good agreement between synthetic and real data")
    
    # Stage 4: Visualization
    create_visualizations(results_df, optimal, knee, synthetic_df, real_df, bills_df)
    
    print("\n" + "="*60)
    print("✓ ANALYSIS COMPLETE")
    print("="*60)
    print("\nOutputs:")
    print("  - results.csv (all PV/Battery combinations)")
    print("  - pareto_curve.png (Pareto front visualization)")
    print("  - load_overlay.png (Synthetic vs Real load comparison)")
    print("  - annual_totals.png (Monthly energy comparison)")


if __name__ == "__main__":
    import time
    start_time = time.time()
    main()
    elapsed = time.time() - start_time
    print(f"\nTotal runtime: {elapsed:.2f} seconds")
