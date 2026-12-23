# Run files

- Files in this folder: the published M1 runs, 3 repeats per setup and arrival mode.
- `superseded/`: the first single runs of 20 December, not used for the capacity numbers.
- `slot-test/`: the test behind "The slowdown at partial load" in the report. Each folder holds 2 users, 32 users, 2 users, in that order, on one server. `-cool` folders are the second trial, which waited for the GPU to reach 70 °C before each step.

**Wrong field in two folders:** the servers of `slot-test/kv-unified/` and `slot-test/kv-unified-cool/` ran with `--kv-unified`, but their `target.server_cmd` lacks it, because the flag was passed by hand and that field is copied from `targets.toml`.
