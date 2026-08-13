# WWA `llms.txt` generator

`generate-llms.py` turns the Published Specs table in [`index.md`](../../../../index.md)
into a deterministic, agent-readable catalogue. It emits to stdout, so a checkout or
CI job can generate a file without keeping a second inventory in the repository.

## Usage

From the repository root:

```bash
python reference/community/scripts/llms-generator/generate-llms.py > /tmp/llms-generated.txt
```

Useful options:

```bash
python reference/community/scripts/llms-generator/generate-llms.py \
  --index index.md \
  --base-url https://workswithagents.dev/specs/
```

Each `###` section contains the direct public URL, version, Agent OSI layer, and
status. The script validates that every indexed entry has a Markdown link and fails
with a non-zero status when the index is empty or contains duplicate titles.

The generator uses only the Python standard library and is safe to run from any
working directory when `--index` is supplied explicitly.
