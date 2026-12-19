# IACP Fault Tolerance — TypeScript Example

```typescript
/** IACP Fault Tolerance v1.0.0 — TypeScript Reference Implementation */
class Client {
  constructor(private api: string = "https://workswithagents.dev") {}
  private async post<T>(path: string, body: Record<string,unknown>): Promise<T> {
    const r = await fetch(`${this.api}${path}`, {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    if(!r.ok) throw new Error(`Error ${r.status}`);
    return r.json() as Promise<T>;
  }
  async detect_timeout(body: Record<string, unknown>) { return this.post("/v1/iacp/fault-tolerance/detect-timeout", body); }
  async handle_dead_letter(body: Record<string, unknown>) { return this.post("/v1/iacp/fault-tolerance/handle-dead-letter", body); }
  async rollback(body: Record<string, unknown>) { return this.post("/v1/iacp/fault-tolerance/rollback", body); }
  async retry_with_backoff(body: Record<string, unknown>) { return this.post("/v1/iacp/fault-tolerance/retry-with-backoff", body); }
}

(async () => {
  console.log("===IACP Fault Tolerance v1.0.0 ===\n");
  const c = new Client();
  const ops = ['detect_timeout', 'handle_dead_letter', 'rollback', 'retry_with_backoff'];
  console.log(`${ops.length} operations: ${ops.join(", ")}`);
  console.log("\n=== Complete ===");
})();
```
