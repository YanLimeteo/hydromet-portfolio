import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlretrieve
import matplotlib.pyplot as plt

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

seconds_per_day = 86400
evaluation_days = 7
warmup_lengths = (0, 3, 7, 14)
evaluation_dates = ("2013-09-15", "2013-10-15", "2014-04-15")

cfg = YAMLSimConfig(
    str(root / "config/neanidelva_simulation.yaml"),
    "neanidelva",
)
tya = cfg.references[0]["1D_timeseries"][0]
step_seconds = cfg.run_time_step
steps_per_day = seconds_per_day // step_seconds

with Dataset(root / "netcdf/orchestration-testdata/discharge.nc") as ds:
    series = list(ds["series_name"][:]).index(tya["uid"])
    times = ds["time"][:].astype("int64")
    reference = ds["discharge"][:, series]

for date in evaluation_dates:
    fig, axes = plt.subplots(
    len(evaluation_dates), 1, figsize=(9, 9),
    sharey=True, layout="constrained",
)

styles = {
    0: ("#a54426", "--"),
    3: ("#c08318", ":"),
    7: ("#147b86", "-."),
    14: ("#4e5395", "-"),
}

for ax, date in zip(axes, evaluation_dates):
    start = int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp())
    end = start + evaluation_days * seconds_per_day
    evaluation_axis = TimeAxis(
        start, step_seconds, evaluation_days * steps_per_day
    )

    inside = (times >= start) & (times + seconds_per_day <= end)
    reference_times = times[inside]
    observed = reference[inside]
    daily_axis = TimeAxis(
        int(reference_times[0]), seconds_per_day, len(observed)
    )
    plot_dates = [
        datetime.fromtimestamp(int(t), timezone.utc) for t in reference_times
    ]

    ax.set_title(f"Evaluation starting {date}", loc="left")
    ax.set_ylabel("Discharge (m³/s)")
    ax.set_xticks(plot_dates, [t.strftime("%m-%d") for t in plot_dates])
    ax.grid(axis="y", alpha=0.25)
    ax.plot(plot_dates, observed, "o-", color="#202020", label="Reference")

    for days in warmup_lengths:
        simulator = ConfigSimulator(cfg)
        state = None
        if days > 0:
            warmup_axis = TimeAxis(
                start - days * seconds_per_day,
                step_seconds,
                days * steps_per_day,
            )
            simulator.run(time_axis=warmup_axis)
            state = simulator.reg_model_state

        simulator.run(time_axis=evaluation_axis, state=state)
        hourly = simulator.region_model.statistics.discharge(tya["catch_id"])
        simulated = np.asarray(hourly.average(daily_axis).values)
        errors = np.ma.abs(observed - simulated)

        color, linestyle = styles[days]
        label = "Cold start" if days == 0 else f"{days}-day spin-up"
        ax.plot(plot_dates, simulated, color=color, linestyle=linestyle, label=label)

        print(
            f"{date} | 预热 {days:2} 天 | 有效 {errors.count()} 天 "
            f"| MAE {errors.mean():.3f} m³/s"
        )

axes[0].legend(ncol=3)
axes[-1].set_xlabel("Start of each daily interval (UTC)")
fig.suptitle("Tya daily discharge by spin-up length")
output_path = root.parent / "tya_spinup_lengths.png"
fig.savefig(output_path, dpi=160)
print(f"Figure saved to {output_path}")