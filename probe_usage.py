import json
from pathlib import Path
from groq import Groq

env = {}
for line in Path(".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

client = Groq(api_key=env["GROQ_API_KEY"])
models = [m.id for m in client.models.list().data]
print("AVAILABLE MODELS:", models)

model = "openai/gpt-oss-20b" if "openai/gpt-oss-20b" in models else models[0]
print("USING MODEL:", model)

resp = client.chat.completions.create(
    model=model,
    messages=[{"role": "user", "content": "Say OK."}],
    max_completion_tokens=20,
)

print("USAGE FIELDS:", json.dumps(resp.usage.model_dump(), indent=2))
Path("data").mkdir(exist_ok=True)
Path("data/usage_probe.json").write_text(
    json.dumps({"model": model, "usage": resp.usage.model_dump()}, indent=2),
    encoding="utf-8",
)
print("CHECK: data/usage_probe.json written")
