"""
Detailed comparison: Real Irradiance Optimization vs Validation
"""

import pandas as pd
import numpy as np

# Constants
ETA_PV = 0.8
ETA_BATT = 0.9
DOD = 0.8

# Load results
df = pd.read_csv('results_MC.csv')
opt_idx = df['J_mean'].idxmin()
optimal = df.loc[opt_idx]

# Load real data
real_df = pd.read_excel('synthetic_residential_load_lb_2024_hourly.xlsx')
irradiance_df = pd.read_excel('synthetic_irradiance_lebanon_hourly_2024 (2).xlsx')

# Get irradiance column
irr_col = [col for col in irradiance_df.columns if 'ghi' in col.lower() or 'irradiance' in col.lower()]
if irr_col:
    irradiance_real = irradiance_df[irr_col[0]].values
else:
    irradiance_real = irradiance_df.iloc[:, 1].values

# Trim to match
n_real = min(len(real_df), len(irradiance_real), 8760)
load_kW = real_df['load_kW'].values[:n_real]

# Simulate with real data
SOC_min = optimal['E_batt'] * (1 - DOD)
SOC_max = optimal['E_batt']
soc = SOC_max
HUE_real = 0
EEL_real = 0.0
total_pv_real = 0.0

for t in range(n_real):
    pv_gen = optimal['P_pv'] * (irradiance_real[t] / 1000.0)
    total_pv_real += pv_gen
    net = pv_gen - load_kW[t]
    if net > 0:
        charge = net * ETA_BATT
        new_soc = soc + charge
        if new_soc > SOC_max:
            EEL_real += (new_soc - SOC_max)
            soc = SOC_max
        else:
            soc = new_soc
    else:
        discharge = -net / ETA_BATT
        new_soc = soc - discharge
        if new_soc < SOC_min:
            HUE_real += 1
            soc = SOC_min
        else:
            soc = new_soc

H_real = HUE_real / n_real
W_real = EEL_real / total_pv_real if total_pv_real > 0 else 0

# Calculate total load
total_load = load_kW.sum()

# Print detailed analysis
print('='*80)
print('DETAILED ANALYSIS: Optimizer with Real Irradiance + 3-Week Load Sample')
print('='*80)

print('\n' + '='*80)
print('STEP 1: OPTIMIZATION INPUTS')
print('='*80)
print('\n✓ IRRADIANCE: Real 8760-hour irradiance data')
print('✓ LOAD: Reconstructed from 3-week sample (weekday/weekend profiles)')
print('✓ UNCERTAINTY: ±5% hourly perturbations (20 MC scenarios)')
print('✓ GRID SEARCH: 121 PV/Battery combinations')

print('\n' + '='*80)
print('STEP 2: OPTIMAL DESIGN (minimizing J = 100·H + W)')
print('='*80)
print(f'\n  PV Array Size:      {optimal["P_pv"]:.2f} kW')
print(f'  Battery Capacity:   {optimal["E_batt"]:.2f} kWh')
print(f'  Usable Capacity:    {optimal["E_batt"]*DOD:.2f} kWh (DOD={DOD*100:.0f}%)')

print('\n' + '='*80)
print('STEP 3: PREDICTED PERFORMANCE (from MC simulation)')
print('='*80)
print(f'\n  Unmet Energy (H):')
print(f'    Mean:             {optimal["H_mean"]*100:.3f}%')
print(f'    Std Dev:          {optimal["H_std"]*100:.3f}%')
print(f'    95% CI:           [{(optimal["H_mean"]-2*optimal["H_std"])*100:.3f}%, {(optimal["H_mean"]+2*optimal["H_std"])*100:.3f}%]')
print(f'    Hours (mean):     ~{optimal["H_mean"]*8760:.0f} hours/year')
print(f'\n  Excess Energy (W):')
print(f'    Mean:             {optimal["W_mean"]*100:.3f}%')
print(f'    Std Dev:          {optimal["W_std"]*100:.3f}%')
print(f'    95% CI:           [{(optimal["W_mean"]-2*optimal["W_std"])*100:.3f}%, {(optimal["W_mean"]+2*optimal["W_std"])*100:.3f}%]')
print(f'\n  Objective (J):      {optimal["J_mean"]:.4f}')

print('\n' + '='*80)
print('STEP 4: ACTUAL PERFORMANCE (validation with real load data)')
print('='*80)
print(f'\n  Total Load:         {total_load:.2f} kWh/year')
print(f'  Total PV Generated: {total_pv_real:.2f} kWh/year')
print(f'  Self-Sufficiency:   {(1-H_real)*100:.2f}%')
print(f'\n  Unmet Energy (H):   {H_real*100:.3f}% ({HUE_real:.0f} hours)')
print(f'  Excess Energy (W):  {W_real*100:.3f}% ({EEL_real:.2f} kWh)')

print('\n' + '='*80)
print('STEP 5: PREDICTION ACCURACY')
print('='*80)

h_diff = H_real - optimal['H_mean']
h_diff_pct = (h_diff / max(optimal['H_mean'], 1e-6)) * 100
w_diff = W_real - optimal['W_mean']
w_diff_pct = (w_diff / max(optimal['W_mean'], 1e-6)) * 100

print(f'\n  Unmet Energy Error:')
print(f'    Absolute:         {h_diff*100:+.3f} percentage points')
print(f'    Relative:         {h_diff_pct:+.1f}%')
print(f'    Within 2σ?        {(optimal["H_mean"]-2*optimal["H_std"] <= H_real <= optimal["H_mean"]+2*optimal["H_std"])}')

print(f'\n  Excess Energy Error:')
print(f'    Absolute:         {w_diff*100:+.3f} percentage points')
print(f'    Relative:         {w_diff_pct:+.1f}%')
print(f'    Within 2σ?        {(optimal["W_mean"]-2*optimal["W_std"] <= W_real <= optimal["W_mean"]+2*optimal["W_std"])}')

print('\n' + '='*80)
print('CONCLUSION')
print('='*80)

if abs(h_diff_pct) < 5 and abs(w_diff_pct) < 10:
    print('\n✓ EXCELLENT ACCURACY!')
    print('  The optimizer successfully designed a system using only 3 weeks of load data.')
    print('  Predictions match real performance within acceptable margins.')
    print(f'  H error: {abs(h_diff_pct):.1f}% | W error: {abs(w_diff_pct):.1f}%')
elif abs(h_diff_pct) < 10 and abs(w_diff_pct) < 20:
    print('\n✓ GOOD ACCURACY')
    print('  The optimizer performed well with limited load data.')
    print('  Minor discrepancies are within expected uncertainty.')
    print(f'  H error: {abs(h_diff_pct):.1f}% | W error: {abs(w_diff_pct):.1f}%')
else:
    print('\n⚠ MODERATE ACCURACY')
    print('  The 3-week load sample may not fully capture yearly variations.')
    print('  Consider collecting more load data for better predictions.')
    print(f'  H error: {abs(h_diff_pct):.1f}% | W error: {abs(w_diff_pct):.1f}%')

print('\n' + '='*80)
