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

from sklearn.linear_model import LinearRegression

data = daily[["discharge_m3s"]].copy()
data["q_lag1"] = daily["discharge_m3s"].shift(1)
data["rain_3d"] = daily["precip_mm"].shift(1).rolling(3).sum()
data["temp_lag1"] = daily["temp_c"].shift(1)

features = ["q_lag1", "rain_3d", "temp_lag1"]

split_date = daily.index[int(len(daily) * 0.8)]
train = data.loc[data.index < split_date].dropna()
test = data.loc[data.index >= split_date].dropna()

model = LinearRegression()
model.fit(train[features], train["discharge_m3s"])

actual = test["discharge_m3s"]
prediction = model.predict(test[features])

baseline_mae = (actual - test["q_lag1"]).abs().mean()
model_mae = (actual - prediction).abs().mean()

print(f"测试期起始日期：{split_date:%Y-%m-%d}")
print(f"有效测试天数：{len(test)}")
print(f"基线 MAE：{baseline_mae:.6f} m³/s")
print(f"线性回归 MAE：{model_mae:.6f} m³/s")

from sklearn.ensemble import RandomForestRegressor

rf_model = RandomForestRegressor(
    n_estimators=200,     # 使用 200 棵树
    min_samples_leaf=5,  # 每棵树的叶节点至少有 5 条训练记录
    random_state=42,     # 固定随机种子，便于复现
)

rf_model.fit(train[features], train["discharge_m3s"])
rf_prediction = rf_model.predict(test[features])

rf_mae = (test["discharge_m3s"] - rf_prediction).abs().mean()

print(f"基线 MAE：{baseline_mae:.6f} m³/s")
print(f"线性回归 MAE：{model_mae:.6f} m³/s")
print(f"Random Forest MAE：{rf_mae:.6f} m³/s")

import pandas as pd

results = test[["discharge_m3s"]].rename(columns={"discharge_m3s": "actual"})
results["baseline"] = test["q_lag1"]
results["linear"] = prediction
results["random_forest"] = rf_prediction

methods = ["baseline", "linear", "random_forest"]
errors = results[methods].sub(results["actual"], axis=0)

# 用训练期流量的第 90 百分位定义高流量阈值
high_threshold = train["discharge_m3s"].quantile(0.90)
high_flow = results["actual"] >= high_threshold

scores = pd.DataFrame({
    "MAE": errors.abs().mean(),
    "RMSE": (errors.pow(2).mean()).pow(0.5),
    "Bias": errors.mean(),
    "High-flow MAE": errors.loc[high_flow].abs().mean(),
})

print(f"有效测试天数：{len(results)}")
print(f"高流量测试天数：{high_flow.sum()}")
print(scores.round(6))

import matplotlib.pyplot as plt

peak_date = results["actual"].idxmax()
event = results.loc[
    peak_date - pd.Timedelta(days=7):
    peak_date + pd.Timedelta(days=7)
]

ax = event.plot(figsize=(10, 4), marker="o")
ax.set_title("Risvollan: predictions around the largest observed test peak")
ax.set_ylabel("Discharge (m³/s)")
plt.tight_layout()
plt.show()