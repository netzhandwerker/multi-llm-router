"""Example: route different tasks to different providers."""
import asyncio
from multi_llm_router import Router


async def main():
    router = Router(telemetry_file="./llm-costs.jsonl")

    code_msg = [{"role": "user", "content": "Write a Python function to reverse a string."}]
    classify_msg = [{"role": "user", "content": "Classify the sentiment: 'I love this product!'"}]

    code_resp = await router.chat(code_msg, task="code")
    cheap_resp = await router.chat(classify_msg, task="cheap", cheap=True)

    print(f"Coding task -> {code_resp.provider}/{code_resp.model}  (${code_resp.cost_usd:.6f})")
    print(f"Cheap task  -> {cheap_resp.provider}/{cheap_resp.model}  (${cheap_resp.cost_usd:.6f})")


if __name__ == "__main__":
    asyncio.run(main())
