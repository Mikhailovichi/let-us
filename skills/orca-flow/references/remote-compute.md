# SSH compute with local Orca control

Use when a worker needs an SSH-only host such as `compute.example.org`. Add the host, mirror, assigned device and ports, wrapper command, pool paths and cleanup owner to the affected brief only.

- Edit only the local Git worktree. Sync one way via `rsync` before running remotely. Give each concurrent executor and reviewer a separate `~/remote-ws/<project>/<slug>/` mirror. Reuse the lane's mirror for related steps.
- Keep shared read-only caches and isolated test environments such as `~/remote-ws/<project>/.venv-test` above mirrors. On Chinese data-center hosts prefer domestic PyPI mirrors or resumable transfers. Keep datasets, models and training runs in remote storage pools. Retrieve compact metrics or failing log excerpts only.
- Assign ports and `CUDA_VISIBLE_DEVICES` or `ASCEND_RT_VISIBLE_DEVICES` explicitly. Serialize competing jobs via dependencies or defer heavy runs to acceptance or integration.
- Prefer the project wrapper based on [remote-run.sh](remote-run.sh). Use noninteractive SSH with `-o BatchMode=yes -o ControlMaster=no -o ControlPath=none`. Example invocation follows.

```sh
./scripts/remote-run.sh --host compute.example.org --project <project> --slug <slug> --npu 0 -- "<check>"
```

Run short checks synchronously. For fast CPU checks under a minute, apply the three-fix same-error limit. For jobs over two minutes, run the blocking wrapper in an Orca terminal and wait once with `orca terminal wait --terminal <handle> --for exit --timeout-ms <ms> --json`. Alternatively submit to a scheduler, confirm startup, and inspect final artifacts on completion notification. Never poll.

After merge or abort, verify the dedicated mirror path, clean it with the wrapper's `--cleanup`, and confirm assigned processes and ports are released. Preserve shared environments and storage pools.
