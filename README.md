# Hydromet Git Practice

## Risvollan daily runoff forecasting

We compared three one-day-ahead forecasting methods on the same 366 test
days. The persistence baseline uses yesterday's observed discharge to
predict today's discharge.

| Method | Overall MAE (m³/s) | High-flow MAE (m³/s) |
| --- | ---: | ---: |
| Persistence baseline | 0.002289 | 0.013151 |
| Linear regression | 0.002554 | 0.012452 |
| Random Forest | 0.002421 | 0.012211 |

The persistence baseline had the lowest overall MAE. Random Forest had the
lowest MAE across the 28 high-flow test days. High flow was defined using
the 90th percentile of discharge in the training period. All three methods
underestimated discharge on the day of the largest observed test peak.

### Risvollan data sources

Daily precipitation and temperature came from MET Norway's Seklima
station SN68230. Daily stormwater discharge came from NVE Sildre
station 123.38.0 (Overvann, version 1). The analysis covers
2018-08-24 to 2023-08-23.

The analysis scripts expect `weather_daily.csv` with columns
`date,precip_mm,temp_c` and `discharge_daily.csv` with columns
`date,discharge_m3s`. Missing observations are represented by blank fields.

- [MET Norway Seklima](https://seklima.met.no/observations/)
- [NVE Sildre Risvollan](https://sildre.nve.no/station/123.38.0)

## Shyft hydrological modelling and spin-up

This exercise used Shyft 7.0.1 in Docker. A single-cell HBV snow example
showed how snow accumulation carries over between time steps. The
Nea–Nidelva example then used hourly meteorological inputs to simulate
discharge for the six subcatchments contributing to the Tya reference
series.

### Cold start versus seven-day spin-up

The two runs used the same model parameters, meteorological inputs, and
evaluation window. The cold start used the default initial state. The
spin-up run used the state reached after seven days of simulation.
Hourly discharge was averaged over the reference daily intervals, and
only intervals fully contained in the evaluation window were scored.

Across six comparable daily intervals, the seven-day spin-up reduced
MAE from **2.970 to 0.191 m³/s**. The absolute error on the first
comparable day fell from **4.744 to 0.356 m³/s**.

![Tya discharge with a cold start and seven-day spin-up](tya_spinup_comparison.png)

### Sensitivity to spin-up length

Each evaluation window contained six comparable daily intervals.
Values are MAE in m³/s.

| Evaluation start (UTC) | Cold start | 3 days | 7 days | 14 days |
| --- | ---: | ---: | ---: | ---: |
| 2013-09-15 | 4.355 | 2.431 | 0.840 | **0.589** |
| 2013-10-15 | 2.115 | **0.468** | 0.475 | 0.519 |
| 2014-04-15 | 5.211 | 6.159 | 4.824 | **3.635** |

![Tya daily discharge for four spin-up lengths across three windows](tya_spinup_lengths.png)

Seven- and fourteen-day spin-ups reduced MAE relative to the cold
start in all three windows. The lowest-MAE duration varied by window.
These short experiments show that simulated Tya discharge is sensitive
to its initial state during the periods examined.

### Reproducing the exercises

- `06_shyft_snow.py` runs the single-cell snow accumulation and melt example.
- `07_shyft_neanidelva.py` runs the hourly catchment simulation.
- `07_shyft_spinup.py` compares the cold start with a seven-day spin-up.
- `08_shyft_spinup_lengths.py` compares four spin-up lengths and saves the plot.

Run the scripts with Python 3.11 and Shyft 7.0.1 in the Linux Docker
container. The Nea–Nidelva scripts download the example inputs when needed.

[Shyft Nea–Nidelva tutorial](https://shyft-os.gitlab.io/shyft-doc/content/hydrology/tutorials/run_nea_nidelva/run_nea_nidelva.html) ·
[NetCDF example data](https://github.com/felixmatt/shyft-data/tree/99a92001bb808c50f7daf0cfd2c12294d516765e/netcdf/orchestration-testdata)