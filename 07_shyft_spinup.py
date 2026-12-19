import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlretrieve

root = Path(__file__).resolve().parent / "nea_example"

data_source = (
    "https://raw.githubusercontent.com/felixmatt/shyft-data/"
    "99a92001bb808c50f7daf0cfd2c12294d516765e"
)
config_source = (
    "https://gitlab.com/shyft-os/shyft/-/raw/"
    "886e7aef4cf8b1eccf44e1c2dabece413d7c66c1/"
    "python/test_suites/hydrology/netcdf"
)


def download_if_missing(url, path):
    if path.exists():
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(".part")
    urlretrieve(url, temporary_path)
    temporary_path.replace(path)


# 配置文件和气象、流域、参考流量数据。
for name in ("simulation", "region", "model", "datasets", "interpolation"):
    filename = f"neanidelva_{name}.yaml"
    download_if_missing(f"{config_source}/{filename}", root / "config" / filename)

for name in (
    "cell_data",
    "discharge",
    "precipitation",
    "temperature",
    "wind_speed",
    "relative_humidity",
    "radiation",
):
    relative_path = f"netcdf/orchestration-testdata/{name}.nc"
    download_if_missing(f"{data_source}/{relative_path}", root / relative_path)

# Shyft 在导入水文模块时读取数据目录。
os.environ["SHYFT_DATA"] = str(root)

import matplotlib.pyplot as plt
import numpy as np
from netCDF4 import Dataset
from shyft.hydrology.orchestration.configuration.yaml_configs import YAMLSimConfig
from shyft.hydrology.orchestration.simulators.config_simulator import ConfigSimulator
from shyft.time_series import TimeAxis

warmup_steps = 168
evaluation_steps = 168
seconds_per_day = 86400

cfg = YAMLSimConfig(
    str(root / "config/neanidelva_simulation.yaml"),
    "neanidelva",
    overrides={"config": {"number_of_steps": warmup_steps}},
)

# 从配置的起点预热一周，再评估一周。
evaluation_start = int(cfg.time_axis.start) + warmup_steps * cfg.run_time_step
evaluation_end = evaluation_start + evaluation_steps * cfg.run_time_step
evaluation_axis = TimeAxis(
    evaluation_start, cfg.run_time_step, evaluation_steps
)

# Tya 参考流量对应配置中列出的六个子流域。
tya = cfg.references[0]["1D_timeseries"][0]

print("Cold start")
cold = ConfigSimulator(cfg)
cold.run(time_axis=evaluation_axis)

print("Spin-up")
warm = ConfigSimulator(cfg)
warm.run(time_axis=cfg.time_axis)
warmed_state = warm.reg_model_state

print("Evaluation after spin-up")
warm.run(time_axis=evaluation_axis, state=warmed_state)

# 只选完整落在评估期内的参考日区间。
with Dataset(root / "netcdf/orchestration-testdata/discharge.nc") as ds:
    series_index = list(ds["series_name"][:]).index(tya["uid"])
    times = ds["time"][:].astype("int64")
    in_window = (
        (times >= evaluation_start)
        & (times + seconds_per_day <= evaluation_end)
    )
    reference_times = times[in_window]
    observed = ds["discharge"][in_window, series_index]

# 按参考流量的日区间，对两个逐时模拟结果分别求平均。
daily_axis = TimeAxis(
    int(reference_times[0]), seconds_per_day, len(reference_times)
)
cold_hourly = cold.region_model.statistics.discharge(tya["catch_id"])
warm_hourly = warm.region_model.statistics.discharge(tya["catch_id"])
cold_daily = np.asarray(cold_hourly.average(daily_axis).values)
warm_daily = np.asarray(warm_hourly.average(daily_axis).values)

print(f"\nComparable daily intervals: {len(reference_times)}")
for label, simulated in (("Cold start", cold_daily), ("7-day spin-up", warm_daily)):
    absolute_errors = np.ma.abs(observed - simulated)
    print(f"{label} first-day error: {absolute_errors[0]:.3f} m³/s")
    print(f"{label} MAE: {absolute_errors.mean():.3f} m³/s")

dates = [datetime.fromtimestamp(int(t), timezone.utc) for t in reference_times]

fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
ax.plot(dates, observed, "o-", label="Reference")
ax.plot(dates, cold_daily, "s-", label="Cold start")
ax.plot(dates, warm_daily, "^-", label="7-day spin-up")
ax.set(
    title="Tya daily discharge",
    xlabel="Interval start (UTC)",
    ylabel="Discharge (m³/s)",
)
ax.legend()
fig.autofmt_xdate()

figure_path = root.parent / "tya_spinup_comparison.png"
fig.savefig(figure_path, dpi=150)
print(f"\nFigure saved to {figure_path}")