"""
Analyze adaptive optimization results
"""
import pandas as pd
import numpy as np

# Load results
df = pd.read_csv('results_MC.csv')

print('='*80)
print('ADAPTIVE OPTIMIZATION RESULTS SUMMARY')
print('='*80)

print(f'\nTotal configurations tested: {len(df)}')
print(f'Number of iterations: {int(df["iteration"].max())}')
print(f'Configurations per iteration: 121 (11×11 grid)')

print('\n' + '='*80)
print('CONFIGURATIONS BY ITERATION')
print('='*80)
for i in range(1, int(df['iteration'].max()) + 1):
    iter_df = df[df['iteration'] == i]
    min_h = iter_df['H_mean'].min()
    print(f'\nIteration {i}:')
    print(f'  Configs tested: {len(iter_df)}')
    print(f'  Best H_mean: {min_h*100:.3f}%')
    print(f'  Target (<5%): {"✓ MET" if min_h < 0.05 else "✗ NOT MET"}')

# Find global optimal
opt_idx = df['J_mean'].idxmin()
optimal = df.loc[opt_idx]

print('\n' + '='*80)
print('GLOBAL OPTIMAL DESIGN')
print('='*80)
print(f'\nPV Array: {optimal["P_pv"]:.2f} kW')
print(f'Battery: {optimal["E_batt"]:.2f} kWh')
print(f'\nPerformance (mean across 100 MC runs):')
print(f'  H_mean (Unmet Hours): {optimal["H_mean"]*100:.3f}% ± {optimal["H_std"]*100:.3f}%')
print(f'  W_mean (Excess Energy): {optimal["W_mean"]*100:.3f}% ± {optimal["W_std"]*100:.3f}%')
print(f'  J_mean (Objective): {optimal["J_mean"]:.4f}')
print(f'\nFound in iteration: {int(optimal["iteration"])}')
print(f'Target met: {"✓ YES" if optimal["H_mean"] < 0.05 else "✗ NO"}')

# Compare with first iteration best
first_iter = df[df['iteration'] == 1]
first_best_idx = first_iter['J_mean'].idxmin()
first_best = first_iter.loc[first_best_idx]

print('\n' + '='*80)
print('COMPARISON: First Iteration vs Final Optimal')
print('='*80)
print(f'\nFirst iteration best:')
print(f'  PV: {first_best["P_pv"]:.2f} kW, Battery: {first_best["E_batt"]:.2f} kWh')
print(f'  H_mean: {first_best["H_mean"]*100:.3f}%')
print(f'\nFinal optimal:')
print(f'  PV: {optimal["P_pv"]:.2f} kW, Battery: {optimal["E_batt"]:.2f} kWh')
print(f'  H_mean: {optimal["H_mean"]*100:.3f}%')
print(f'\nImprovement:')
h_improvement = (first_best["H_mean"] - optimal["H_mean"]) / first_best["H_mean"] * 100
print(f'  H_mean reduced by: {h_improvement:.1f}%')
print(f'  PV increased by: {(optimal["P_pv"]/first_best["P_pv"]-1)*100:.1f}%')
print(f'  Battery increased by: {(optimal["E_batt"]/first_best["E_batt"]-1)*100:.1f}%')

print('\n' + '='*80)
