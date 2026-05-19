"""Basic usage example."""
import asyncio
from multi_llm_router import Router


async def main():
    router = Router(telemetry_file="./llm-costs.jsonl")

    response = await router.chat(
        messages=[{"role": "user", "content": "What is the capital of France?"}],
        system="Answer in one word.",
    )
    print(f"Reply: {response.text}")
    print(f"Provider: {response.provider}, model: {response.model}")
    print(f"Cost: ${response.cost_usd:.6f}, latency: {response.latency_ms}ms")
    print(f"Tokens: {response.input_tokens} in, {response.output_tokens} out")


if __name__ == "__main__":
    asyncio.run(main())
