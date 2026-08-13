# WWA registry heartbeat monitor

`monitor.py` reads the WWA registry identity listing and probes each advertised
agent's `/health` endpoint. A failed or missing endpoint is reported as `dead` or
`unknown`; one unavailable agent does not abort the rest of the report.

## Usage

```bash
python reference/community/scripts/registry-monitor/monitor.py \
  --registry https://registry.workswithagents.dev
```

The default output is a compact table with agent ID, status, capabilities, and
load. Use `--json` for automation and `--timeout` to set the per-request timeout:

```bash
python reference/community/scripts/registry-monitor/monitor.py --json --timeout 3
```

The monitor uses only the Python standard library. The registry URL is an explicit
command-line input, and health probes are sent only to endpoints advertised by the
registry response.
