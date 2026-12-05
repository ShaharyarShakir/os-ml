# Post-hoc checks: final-01

## Mean forward pass: median across runs [lowest, highest], ns

| environment | mean |
|---|---|
| native | 1331 [1330, 1401] |
| guest | 1369 [1333, 1590] |
| bare | 1341 [1337, 1431] |

## Slow passes: median across runs

Excess: for passes slower than 2 us, the time above the run's median, divided by all passes. Rate: passes slower than 5 us per second of timed work.

| environment | excess ns per pass | per second |
|---|---|---|
| native | 2.43 | 75.1 |
| guest | 37 | 2.62e+03 |
| bare | 6.14 | 149 |

## Without rounds [3, 8, 13, 18, 23, 28] (idle power above 5.0 W)

| pair | value | difference | 95% interval | p |
|---|---|---|---|---|
| bare - guest | forward_median_ns | +2.717 | [+1.812, +2.717] | 0.0036 |
| bare - guest | forward_p99_ns | -0.4484 | [-60.23, +9.52] | 0.8565 |
| bare - guest | loop_s_inside | -0.04926 | [-0.05205, -0.04689] | 0.0001 |
| bare - guest | package_energy_per_inference_uj | +0.9017 | [+0.4126, +1.224] | 0.0003 |
| guest - native | forward_median_ns | +2.717 | [+2.717, +4.076] | 0.2430 |
| guest - native | forward_p99_ns | +13.59 | [+4.986, +73.37] | 0.0318 |
| guest - native | loop_s_inside | +0.07144 | [+0.06928, +0.07479] | 0.0001 |
| guest - native | package_energy_per_inference_uj | +0.8431 | [+0.518, +1.303] | 0.0004 |
| bare - native | forward_median_ns | +5.435 | [+5.435, +6.341] | 0.0155 |
| bare - native | forward_p99_ns | +13.14 | [+10.42, +18.13] | 0.0009 |
| bare - native | loop_s_inside | +0.02217 | [+0.02015, +0.02528] | 0.0001 |
| bare - native | package_energy_per_inference_uj | +1.745 | [+1.519, +1.952] | 0.0001 |
