# WWA handoff state viewer

`handoff-viewer.py` polls a running WWA agent and shows active handoffs in a
terminal table. It reads `/health` for the active-handoff count and peer list,
then sends an IACP query to `/iacp/message` for the task details.

## Usage

```bash
python reference/community/scripts/handoff-viewer/handoff-viewer.py
python reference/community/scripts/handoff-viewer/handoff-viewer.py \
  --agent-url http://localhost:8787 --refresh 5
```

Use `--once` for scripts or smoke tests. The viewer uses only the Python
standard library and exits cleanly with Ctrl+C.

The table includes `handoff_id`, `task_id`, `sender`, `status`, and a humanized
age. The parser accepts both the direct response shape and common `data`,
`result`, `message`, and `payload` wrappers so an agent can add envelope
metadata without breaking the display.
