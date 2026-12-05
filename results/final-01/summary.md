# Results: final-01

TSC rate used for all environments: 2.207998 GHz
TSC rate measured inside the Linux guest: 2.207998 GHz

## Per-run values: median across runs [lowest, highest]

| value | native | guest | bare |
|---|---|---|---|
| forward_min_ns | 1298 [1297, 1300] | 1301 [1272, 1305] | 1297 [1295, 1298] |
| forward_median_ns | 1328 [1327, 1333] | 1331 [1301, 1339] | 1333 [1332, 1340] |
| forward_iqr_ns | 18.12 [17.21, 41.67] | 19.02 [18.12, 44.38] | 22.76 [21.74, 36.23] |
| forward_p90_ns | 1346 [1345, 1435] | 1351 [1319, 1533] | 1357 [1354, 1430] |
| forward_p99_ns | 1364 [1361, 1743] | 1373 [1339, 3085] | 1378 [1374, 1861] |
| forward_max_ns | 8617 [2669, 6.629e+04] | 2.241e+04 [1.616e+04, 1.921e+05] | 2.002e+04 [4173, 1.484e+05] |
| empty_min_ns | 9.058 [9.058, 9.058] | 9.058 [9.058, 9.058] | 9.058 [9.058, 9.058] |
| empty_median_ns | 9.964 [9.964, 10.87] | 10.87 [9.964, 10.87] | 10.87 [9.964, 10.87] |
| empty_iqr_ns | 0.9058 [0.9058, 0.9058] | 0.9058 [0.9058, 0.9058] | 0.9058 [0, 0.9058] |
| empty_p90_ns | 10.87 [10.87, 10.87] | 10.87 [10.87, 10.87] | 10.87 [10.87, 10.87] |
| empty_p99_ns | 10.87 [10.87, 10.87] | 10.87 [10.87, 47.1] | 11.78 [10.87, 11.78] |
| empty_max_ns | 11.78 [11.78, 3367] | 11.78 [10.87, 1.898e+04] | 11.78 [11.78, 2.094e+04] |
| parse_us | 0.08696 [0.07246, 0.3913] | 0.1064 [0.08696, 0.3225] | 0.49 [0.4085, 0.8976] |
| load_us | 18.55 [17.43, 30.48] | 17.1 [16.46, 39.37] | not measured |
| peak_rss_kib | 1160 [1160, 1160] | 1120 [1120, 1128] | not measured |
| migrated | 0 [0, 0] | 0 [0, 0] | not measured |
| loop_s_inside | 2.626 [2.621, 2.759] | 2.697 [2.681, 2.759] | 2.648 [2.642, 2.665] |
| loop_s_host | 2.626 [2.621, 2.759] | 2.697 [2.682, 2.759] | 2.649 [2.643, 2.666] |
| cpu_utilisation_percent | 99.88 [99.32, 100.1] | 99.46 [99.18, 99.83] | 99.77 [99.61, 100] |
| package_power_w | 14.69 [13.83, 22.2] | 14.86 [13.21, 16.36] | 15.92 [14.73, 16.78] |
| package_energy_per_inference_uj | 19.27 [18.16, 30.61] | 20.03 [17.83, 22.57] | 21.07 [19.49, 22.33] |
| core_power_w | 13.08 [12.22, 15.97] | 13.21 [11.66, 14.4] | 14.28 [13.11, 15.15] |
| core_energy_per_inference_uj | 17.17 [16.05, 22.03] | 17.83 [15.73, 19.82] | 18.9 [17.35, 20.16] |
| cpu_mhz | 4300 [4265, 4300] | 4300 [4217, 4400] | 4300 [4265, 4300] |
| boot_ms | not measured | 1819 [1792, 1945] | 337.1 [313.6, 353.3] |
| runs | 30 | 30 | 30 |

## Differences (second minus first)

| pair | value | difference (units of value) | relative | 95% interval | p |
|---|---|---|---|---|---|
| bare - guest | forward_median_ns | +2.717 | +0.2% | [+2.264, +2.717] | 0.0020 |
| bare - guest | forward_p99_ns | +4.982 | +0.4% | [-55.7, +12.24] | 0.2930 |
| bare - guest | loop_s_inside | -0.04851 | -1.8% | [-0.05066, -0.0468] | 0.0001 |
| bare - guest | cpu_utilisation_percent | +0.3121 | +0.3% | [+0.1883, +0.4161] | 0.0001 |
| bare - guest | package_energy_per_inference_uj | +1.042 | +5.2% | [+0.6597, +1.288] | 0.0001 |
| guest - native | forward_median_ns | +2.717 | +0.2% | [+2.717, +3.623] | 0.2839 |
| guest - native | forward_p99_ns | +8.605 | +0.6% | [+4.538, +69.29] | 0.0252 |
| guest - native | loop_s_inside | +0.07123 | +2.7% | [+0.06941, +0.07385] | 0.0001 |
| guest - native | cpu_utilisation_percent | -0.4223 | -0.4% | [-0.5387, -0.2945] | 0.0001 |
| guest - native | package_energy_per_inference_uj | +0.7577 | +3.9% | [+0.487, +1.134] | 0.0003 |
| bare - native | forward_median_ns | +5.435 | +0.4% | [+5.435, +6.341] | 0.0555 |
| bare - native | forward_p99_ns | +13.59 | +1.0% | [+10.88, +19.93] | 0.0015 |
| bare - native | loop_s_inside | +0.02272 | +0.9% | [+0.02063, +0.0251] | 0.0001 |
| bare - native | cpu_utilisation_percent | -0.1102 | -0.1% | [-0.178, -0.03701] | 0.0024 |
| bare - native | package_energy_per_inference_uj | +1.799 | +9.3% | [+1.556, +2.009] | 0.0001 |

## Output consistency

| environment | output hash | correct | differ from PyTorch | max difference (1e-9) | MXCSR settings |
|---|---|---|---|---|---|
| native | 1153929475 | 351 | 0 | 7629 | 0x1f80 |
| guest | 1153929475 | 351 | 0 | 7629 | 0x1f80 |
| bare | 1153929475 | 351 | 0 | 7629 | 0x1f80 |

## Conditions

Idle processor power before each round: median 2.55 W, range 2.3 to 7.1 W.

Host load average at the start of each round: median 0.93, highest 1.55. On mains power: True.

## Memory and size

- Linux guest, memory in use before the benchmark (MemTotal - MemAvailable): median 41108 KiB
- Linux guest kernel image: 13910528 bytes; startup file system (compressed): 1277717 bytes
- Bare-metal kernel file: 14720 bytes
- Model file: 9660 bytes; test file: 108020 bytes

Bare-metal kernel sections in memory (bytes). The bss column includes 160,000 bytes of timing results:

```
text	   data	    bss	    dec	    hex	filename
   4491	    144	 162048	 166683	  28b1b	/home/shaharyar/01__git_repos/ai-engineering/01__ml-projects/os-ml/baremetal/.crux/build/release/os-ml-kernel
```
