import os
import time

import httpx

url = os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
headers = {"Authorization": "Bearer " + os.environ["LLM_API_KEY"]}
tool = [{
    "type": "function",
    "function": {
        "name": "lookup_order",
        "description": "Look up an order",
        "parameters": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
}]


def run(name, model, **extra):
    body = {"model": model, "messages": [{"role": "user", "content": "Refund order A100"}], **extra}
    start = time.time()
    try:
        r = httpx.post(url, json=body, headers=headers, timeout=45)
        print(f"{name:34} status {r.status_code}  {round(time.time() - start, 1)}s")
    except Exception as e:
        print(f"{name:34} {type(e).__name__}  {round(time.time() - start, 1)}s")


model = os.environ["LLM_MODEL"]
run("A plain", model, max_tokens=200)
run("B plain + reasoning_effort low", model, max_tokens=1024, reasoning_effort="low")
run("C tools only", model, max_tokens=200, tools=tool)
run("D tools + reasoning low", model, max_tokens=1024, tools=tool, reasoning_effort="low")
run("E tools, gemini-2.5-flash", "gemini-2.5-flash", max_tokens=1024, tools=tool)
