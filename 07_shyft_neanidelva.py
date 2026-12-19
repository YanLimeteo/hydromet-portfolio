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


def download(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".part")
        urlretrieve(url, temporary)
        temporary.replace(path)


for name in ("simulation", "region", "model", "datasets", "interpolation"):
    filename = f"neanidelva_{name}.yaml"
    download(f"{config_source}/{filename}", root / "config" / filename)

for name in ("cell_data", "discharge", "precipitation", "temperature",
             "wind_speed", "relative_humidity", "radiation"):
    filename = f"netcdf/orchestration-testdata/{name}.nc"
    download(f"{data_source}/{filename}", root / filename)

# Set the data path before importing Shyft.
os.environ["SHYFT_DATA"] = str(root)

import matplotlib.pyplot as plt
import numpy as np
from netCDF4 import Dataset
from shyft.hydrology.orchestration.configuration.yaml_configs import YAMLSimConfig
from shyft.hydrology.orchestration.simulators.config_simulator import ConfigSimulator
from shyft.time_series import TimeAxis

steps = 168
cfg = YAMLSimConfig(
    str(root / "config/neanidelva_simulation.yaml"),
    "neanidelva",
    overrides={"config": {"number_of_steps": steps}},
)
simulator = ConfigSimulator(cfg)
simulator.run()

# Use all six subcatchments listed for Tya.
tya = cfg.references[0]["1D_timeseries"][0]
hourly = simulator.region_model.statistics.discharge(tya["catch_id"])

start = int(cfg.time_axis.start)
end = start + steps * cfg.run_time_step
day = 86400

with Dataset(root / "netcdf/orchestration-testdata/discharge.nc") as ds:
    series = list(ds["series_name"][:]).index(tya["uid"])
    times = ds["time"][:].astype("int64")
    inside = (times >= start) & (times + day <= end)
    reference_times = times[inside]
    observed = ds["discharge"][inside, series]

daily_axis = TimeAxis(int(reference_times[0]), day, len(reference_times))
simulated = np.asarray(hourly.average(daily_axis).values)
dates = [datetime.fromtimestamp(int(t), timezone.utc) for t in reference_times]

print(f"Hourly simulation steps: {len(hourly.values)}")
print(f"Comparable daily intervals: {len(dates)}")
print(f"MAE: {np.ma.mean(np.ma.abs(observed - simulated)):.3f} m³/s")

fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
ax.plot(dates, observed, "o-", label="Reference")
ax.plot(dates, simulated, "s-", label="Shyft")
ax.set(title="Tya daily discharge", xlabel="Interval start (UTC)",
       ylabel="Discharge (m³/s)")
ax.legend()
fig.autofmt_xdate()
fig.savefig(root.parent / "tya_discharge.png", dpi=150)