# Attestation Protocol — TypeScript Example

```typescript
/** Attestation Protocol v1.0.0 — TypeScript Reference Implementation */
class Client {
  constructor(private api: string = "https://workswithagents.dev") {}
  private async post<T>(path: string, body: Record<string,unknown>): Promise<T> {
    const r = await fetch(`${this.api}${path}`, {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    if(!r.ok) throw new Error(`Error ${r.status}`);
    return r.json() as Promise<T>;
  }
  async generate_attestation(body: Record<string, unknown>) { return this.post("/v1/attestation/generate-attestation", body); }
  async verify_attestation(body: Record<string, unknown>) { return this.post("/v1/attestation/verify-attestation", body); }
  async get_chain(body: Record<string, unknown>) { return this.post("/v1/attestation/get-chain", body); }
}

(async () => {
  console.log("===Attestation Protocol v1.0.0 ===\n");
  const c = new Client();
  const ops = ['generate_attestation', 'verify_attestation', 'get_chain'];
  console.log(`${ops.length} operations: ${ops.join(", ")}`);
  console.log("\n=== Complete ===");
})();
```
