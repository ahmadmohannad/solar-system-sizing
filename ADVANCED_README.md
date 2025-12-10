# 🚀 Advanced Solar PV + Battery Sizing Optimizer

## Overview

This advanced optimizer uses **limited short-term load data** (2-3 weeks), **monthly utility bills**, and **actual yearly measurements** to estimate and validate optimal PV and battery sizes through:

1. **Naïve baseline** from utility bills
2. **Load profile reconstruction** from short-term samples
3. **Synthetic yearly data generation** with realistic variability
4. **Grid search optimization** with Pareto analysis
5. **Validation** against real yearly data
6. **Comprehensive visualization**

---

## 📊 Algorithm Stages

### Stage 1: Naïve Baseline
- Computes average daily energy from utility bills
- Estimates initial PV and battery sizes as search center
- Formula: `P_pv0 = E_day / (PSH × η_pv)`
- Formula: `E_batt0 = (E_day × f_night) / (η_batt × DOD)`

### Stage 2: Refined Annual Reconstruction

**A. Load Profile Extraction**
- Extracts weekday and weekend 24-hour normalized profiles from 3-week data
- Captures hourly residuals (variability around profiles)
- Profiles sum to 24 (represents hourly distribution)

**B. Synthetic Year Reconstruction**
- For each month, scales profiles to match utility bill totals
- Randomly resamples residuals to add realistic daily variability
- Generates 8760-hour synthetic load dataset

**C. Synthetic Irradiance Generation**
- Creates cosine clear-sky curves scaled to monthly PSH
- Applies ±10% random cloudiness multipliers for weather variation
- Peak at noon, zero at night

**D. Grid Search Optimization**
- Tests PV ∈ [0.7, 1.3] × P_pv0 (11 values)
- Tests Battery ∈ [0.7, 1.3] × E_batt0 (11 values)
- Total: **121 configurations**

**For each configuration:**
1. Simulates hourly PV output
2. Updates battery SoC with efficiency and DoD constraints
3. Counts HUE (hours of unmet energy) and EEL (excess energy lost)
4. Computes normalized metrics: H = HUE/8760, W = EEL/E_PV
5. Calculates objective: **J = α × H + W** (α = 100)

**Identifies:**
- **Optimal design** = min J
- **Pareto knee** = closest to origin in (H, W) space

### Stage 3: Validation
- Re-runs simulation with **real yearly load data** using optimal (PV*, Batt*)
- Computes real metrics (HUE_real, EEL_real)
- Compares with synthetic predictions
- Reports % difference to assess reconstruction quality

### Stage 4: Visualization
Generates 3 plots:
1. **Pareto front** (H vs W): all designs color-coded by J
2. **Load overlay** (June): synthetic vs real daily averages with ±10% band
3. **Annual totals**: monthly bar chart comparing synthetic vs real

---

## 📥 Required Input Files

### 1. Utility Bills: `simulated_utility_bill_data_lebanon_2024.xlsx`
**Columns:**
- `month` - Month number (1-12)
- `total_kWh` - Total energy consumption for the month
- `days_in_month` - Number of days (28-31)
- `avg_PSH` - Average peak sun hours for the month

**Example:**
```
month | total_kWh | days_in_month | avg_PSH
------|-----------|---------------|--------
1     | 750.5     | 31            | 4.2
2     | 680.2     | 28            | 4.8
...
```

### 2. Short-Term Load: `short_term_load_3weeks.xlsx`
**Columns:**
- `timestamp` - Date and time (hourly, 504 rows for 3 weeks)
- `load_kW` - Electricity demand in kW

**Example:**
```
timestamp           | load_kW
--------------------|--------
2024-01-01 00:00:00 | 0.85
2024-01-01 01:00:00 | 0.72
...
```

### 3. Real Yearly Load: `synthetic_residential_load_lb_2024_hourly.xlsx`
**Columns:**
- `timestamp` - Date and time (hourly, 8760-8784 rows)
- `load_kW` - Actual electricity demand for validation

### 4. Irradiance Data: `synthetic_irradiance_lebanon_hourly_2024 (2).xlsx`
**Columns:**
- `timestamp` - Date and time (hourly)
- `GHI_Wm2` - Global Horizontal Irradiance (W/m²)

---

## 🚀 Usage

### Installation
```powershell
# Navigate to STEM folder
cd "path\to\STEM"

# Install dependencies (if not already installed)
pip install pandas numpy matplotlib openpyxl
```

### Running the Optimizer
```powershell
python advanced_solar_optimizer.py
```

**Expected Runtime:** ~3-5 seconds for 121 configurations

---

## 📊 Outputs

### 1. Console Output
Detailed progress through all stages:
- Baseline sizing calculations
- Load profile statistics
- Synthetic data generation summary
- Optimization progress
- Optimal and Pareto knee designs
- Validation comparison

### 2. Results CSV: `results.csv`
All 121 tested configurations with columns:
- `P_pv` - PV size (kW)
- `E_batt` - Battery size (kWh)
- `HUE` - Hours of unmet energy
- `EEL` - Excess energy lost (kWh)
- `H` - Normalized unmet hours (0-1)
- `W` - Normalized excess energy (0-1)
- `J` - Objective function value

### 3. Visualizations

**pareto_curve.png**
- X-axis: Normalized unmet hours (H) [%]
- Y-axis: Normalized excess energy (W) [%]
- Color: Objective J (viridis colormap)
- Red star ⭐: Optimal design (min J)
- Orange diamond 🔶: Pareto knee

**load_overlay.png**
- Compares synthetic vs real average daily load for June
- Blue line: Synthetic load
- Red dashed: Real load
- Blue shading: ±10% uncertainty band

**annual_totals.png**
- Bar chart comparing monthly energy totals
- Blue bars: Synthetic
- Red bars: Real
- Shows how well reconstruction matches reality

---

## 🔧 Configuration

### Constants (in code, lines 18-23)
```python
ETA_PV = 0.8        # PV system efficiency
ETA_BATT = 0.9      # Battery round-trip efficiency
DOD = 0.8           # Depth of discharge
F_NIGHT = 0.5       # Fraction of energy used at night
ALPHA = 100         # Weight for unmet energy in objective
```

### Optimization Grid (in code, line 269)
```python
pv_range = np.linspace(0.7 * P_pv0, 1.3 * P_pv0, 11)
batt_range = np.linspace(0.7 * E_batt0, 1.3 * E_batt0, 11)
```

**To increase resolution:** Change `11` to `21` (will test 441 configs, ~10-15 sec)

---

## 📈 Interpreting Results

### Optimal Design Metrics

**Objective J = α × H + W**
- Lower is better
- Balances reliability (low H) and efficiency (low W)
- α = 100 means unmet energy is heavily penalized

**H (Normalized Unmet Hours)**
- H < 0.05 (5%) → Excellent reliability
- 0.05 ≤ H < 0.15 → Good
- 0.15 ≤ H < 0.30 → Moderate (consider larger system)
- H ≥ 0.30 → Poor (system significantly undersized)

**W (Normalized Excess Energy)**
- W < 0.10 → Efficient, minimal waste
- 0.10 ≤ W < 0.20 → Some excess (consider grid export)
- W ≥ 0.20 → High waste (battery too small or PV oversized)

### Validation Comparison

**HUE Difference (Real vs Synthetic):**
- **Positive** → Real had MORE unmet hours (synthetic underestimated)
- **Negative** → Real had FEWER unmet hours (synthetic overestimated)
- **±10%** → Good reconstruction
- **>20%** → Poor reconstruction, review load profiles

**EEL Difference:**
- Similar interpretation for excess energy

---

## 🎯 Workflow Example

### Step 1: Prepare Input Files
Place all 4 Excel files in the STEM folder

### Step 2: Run Optimizer
```powershell
python advanced_solar_optimizer.py
```

### Step 3: Review Console Output
```
OPTIMAL DESIGN (Min Objective J):
  PV: 6.45 kW
  Battery: 18.20 kWh
  HUE: 412 hours (4.69%)
  EEL: 125.32 kWh (1.58%)
  J: 6.2785
```

### Step 4: Analyze Pareto Front
Open `pareto_curve.png` to see trade-offs between reliability and efficiency

### Step 5: Validate Reconstruction
Open `load_overlay.png` and `annual_totals.png` to assess synthetic data quality

### Step 6: Export Results
Open `results.csv` in Excel for detailed analysis of all configurations

---

## 🔍 Key Advantages Over Naïve Method

| Feature | Naïve Method | Advanced Optimizer |
|---------|--------------|-------------------|
| **Data Requirements** | Just utility bills | Bills + 3-week sample |
| **Load Variability** | None (flat average) | Captures daily variations |
| **Optimization** | Single fixed size | 121 configurations tested |
| **Validation** | No validation | Compares synthetic vs real |
| **Metrics** | Basic HUE/EEL | Normalized H/W + objective J |
| **Output** | Console text | CSV + 3 professional plots |
| **Pareto Analysis** | No | Yes, identifies knee point |
| **Runtime** | <1 sec | 3-5 sec |

---

## 🛠️ Troubleshooting

### Error: File not found
- Ensure all 4 Excel files are in the same directory as the script
- Check file names match exactly (including spaces and parentheses)

### Error: Column not found
- Verify Excel files have correct column names
- Check for extra spaces or typos in headers

### Plots look strange
- Verify short-term data is truly 3 weeks (504 hours)
- Check utility bills cover all 12 months
- Ensure irradiance values are in W/m² (0-1200 range)

### Optimization takes too long
- Reduce grid resolution: change `11` to `7` in code
- This tests 49 configs instead of 121 (~1-2 sec)

### High validation error
- Short-term sample may not be representative
- Try different 3-week period (different season)
- Check if utility bills match real data totals

---

## 📚 Technical Details

### Load Profile Normalization
Each daily profile is normalized so ∑(profile) = 24. This represents the hourly distribution as fractions. When scaled by daily energy budget, it reconstructs hourly loads.

### Residual Resampling
Residuals capture deviations from average profile. Random resampling adds variability without overfitting to specific days in the short-term sample.

### Irradiance Model
Cosine curve: GHI(h) = 1000 × cos((h-12)/12 × π/2) × cloud_factor × (PSH/5)
- Peak 1000 W/m² at noon under clear sky
- Zero during nighttime hours
- Scaled by monthly PSH ratio

### Battery Model
- **Charging:** SOC(t+1) = SOC(t) + (PV - Load) × η_batt
- **Discharging:** SOC(t+1) = SOC(t) - (Load - PV) / η_batt
- **Constraints:** SOC_min ≤ SOC ≤ SOC_max

### Pareto Knee Detection
Finds point with minimum distance to origin in (H, W) space:
distance = √(H² + W²)

This represents the best balance without weighing one metric over the other.

---

## 🎓 Next Steps

1. **Run sensitivity analysis:** Vary α (10, 50, 100, 200) to see how weighting affects optimal design
2. **Test seasonal samples:** Compare results using winter vs summer 3-week data
3. **Economic analysis:** Add cost functions for PV and battery
4. **Grid integration:** Extend model to include grid export revenue
5. **Multi-year simulation:** Average results over 5+ years of weather data

---

## 📄 License

MIT License - Free for educational and research purposes

---

**Ready to optimize your solar system design!** ☀️🔋

*For questions or issues, review the console output and generated plots for diagnostic information.*
