
from shyft.hydrology import (
    HbvSnowCalculator,
    HbvSnowParameter,
    HbvSnowResponse,
    HbvSnowState,
)
from shyft.time_series import Calendar

parameter = HbvSnowParameter()
state = HbvSnowState()
state.distribute(parameter)
response = HbvSnowResponse()
calculator = HbvSnowCalculator(parameter)

start = Calendar().time(2025, 1, 1)
seconds_per_day = 24 * 60 * 60

# 每一对数字是当天的降水量（mm）和气温（°C）
weather = [(12.0, -5.0), (0.0, -3.0), (0.0, -1.0), (0.0, 8.0)]

for day, (precip_mm, temp_c) in enumerate(weather):
    t0 = start + day * seconds_per_day
    t1 = t0 + seconds_per_day

    calculator.step(state, response, t0, t1, precip_mm / 24, temp_c)

    print(
        f"Day {day + 1}: SWE = {state.swe:.2f} mm, "
        f"outflow = {response.outflow * 24:.2f} mm"
    )