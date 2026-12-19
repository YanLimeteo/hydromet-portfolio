import matplotlib.pyplot as plt
import pandas as pd

weather = pd.read_csv("weather_daily.csv", parse_dates=["date"])
discharge = pd.read_csv("discharge_daily.csv", parse_dates=["date"])

daily = (
    weather.merge(discharge, on="date", how="outer", validate="one_to_one")
    .set_index("date")
    .sort_index()
    .asfreq("D")
)

print(daily.head())
print("\nMissing days per variable:")
print(daily.isna().sum())

rain_columns = []

for lag in range(4):
    column = f"rain_lag_{lag}"
    daily[column] = daily["precip_mm"].shift(lag)
    rain_columns.append(column)

# 让四个相关系数使用同一组日期
comparison = daily[["discharge_m3s", *rain_columns]].dropna()
correlations = comparison[rain_columns].corrwith(
    comparison["discharge_m3s"]
)

print(f"参与比较的天数：{len(comparison)}")
print(correlations.round(3))

best_column = correlations.idxmax()
best_lag = int(best_column.split("_")[-1])

print(f"最大相关系数：{correlations.max():.3f}，滞后天数：{best_lag}")

fig, (ax_rain, ax_flow) = plt.subplots(
    2, 1, sharex=True, figsize=(10, 6), constrained_layout=True
)

ax_rain.bar(daily.index, daily["precip_mm"])
ax_rain.set_ylabel("Precipitation (mm)")

ax_flow.plot(daily.index, daily["discharge_m3s"])
ax_flow.set_ylabel("Discharge (m³/s)")
ax_flow.set_xlabel("Date")

plt.show()