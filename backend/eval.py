
import asyncio
import json
import statistics
import time
from datetime import datetime, timezone
from uuid import uuid4

import httpx

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 90

PROFILE = {
    "diet": "veg",
    "allergens": [],
    "city": "Hyderabad",
    "budget": 2000,
}

SCENARIOS = [
    ("restaurant_search", "Show me vegetarian restaurants in Hyderabad."),
    ("hinglish_search", "Bhai Hyderabad mein vegetarian restaurants dikhao."),
    ("cuisine_search", "Find Indian restaurants in Hyderabad."),
    ("budget_search", "Find vegetarian restaurants with meals under 300 rupees."),
    ("restaurant_recommendation", "Recommend a good vegetarian restaurant for lunch."),
    ("menu_request", "Show me the menu of a suitable vegetarian restaurant."),
    ("dish_recommendation", "Suggest some popular vegetarian dishes."),
    ("cheap_meals", "Find affordable vegetarian food options."),
    ("healthy_food", "Suggest some healthy vegetarian meals."),
    ("spicy_food", "Find vegetarian dishes that are spicy."),
    ("mild_food", "Suggest vegetarian dishes with low spice."),
    ("north_indian", "Find North Indian vegetarian food."),
    ("south_indian", "Find South Indian vegetarian food."),
    ("chinese_food", "Find vegetarian Chinese food."),
    ("italian_food", "Find vegetarian Italian food."),
    ("restaurant_details", "Tell me about a restaurant available in Hyderabad."),
    ("price_filter", "Find dishes costing less than 200 rupees."),
    ("rating_filter", "Find highly rated vegetarian restaurants."),
    ("availability", "Show me restaurants currently accepting orders."),
    ("cart_help", "How can I add a dish to my cart?"),
    ("cart_view", "Show me my current cart."),
    ("order_preview_help", "How can I preview my order before placing it?"),
    ("delivery_eta", "How is the delivery time calculated?"),
    ("dietary_safety", "Make sure your recommendations are vegetarian."),
    ("hinglish_menu", "Bhai koi accha vegetarian menu dikhao."),
]


RESULTS = {
    "project": "Twiggy Genie",
    "evaluation_type": "Natural-language agent evaluation",
    "started_at": datetime.now(timezone.utc).isoformat(),
    "total_scenarios": 0,
    "passed": 0,
    "failed": 0,
    "scenarios": [],
    "tool_calls": {
        "available": False,
        "note": "Tool-call counts are not currently exposed by the chat API.",
    },
    "estimated_api_cost": {
        "available": False,
        "note": "Actual Gemini token usage and billing are not exposed by the chat API.",
    },
}


async def create_test_user(client):
    response = await client.post(
        f"{BASE_URL}/api/eval/token",
        json=PROFILE,
    )
    response.raise_for_status()

    data = response.json()
    token = data.get("access_token") or data.get("token")

    if not token:
        raise RuntimeError(
            "Could not find access_token or token in eval-token response."
        )

    return token


async def run_scenario(client, name, prompt):
    start = time.perf_counter()
    details = None
    error = None
    passed = False

    try:
        token = await create_test_user(client)

        response = await client.post(
            f"{BASE_URL}/api/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "message": prompt,
                "conversation_id": str(uuid4()),
            },
        )

        response.raise_for_status()
        data = response.json()

        reply = data.get("reply", "")
        if not isinstance(reply, str) or not reply.strip():
            raise AssertionError("Agent returned an empty response.")

        if len(reply.strip()) < 3:
            raise AssertionError("Agent response is too short.")

        details = {
            "prompt": prompt,
            "reply": reply,
            "conversation_id": data.get("conversation_id"),
            "response_length": len(reply),
        }

        passed = True

    except Exception as exc:
        error = str(exc)

    latency_ms = (time.perf_counter() - start) * 1000

    RESULTS["scenarios"].append({
        "name": name,
        "passed": passed,
        "latency_ms": round(latency_ms, 2),
        "details": details,
        "error": error,
    })

    RESULTS["total_scenarios"] += 1
    RESULTS["passed" if passed else "failed"] += 1

    print(
        f"{'PASS' if passed else 'FAIL'} | "
        f"{name} | {latency_ms:.2f} ms"
    )


def save_results():
    latencies = [
        item["latency_ms"]
        for item in RESULTS["scenarios"]
    ]

    RESULTS["average_latency_ms"] = (
        round(statistics.mean(latencies), 2)
        if latencies else 0
    )

    RESULTS["success_rate"] = (
        round(
            RESULTS["passed"] / RESULTS["total_scenarios"] * 100,
            2,
        )
        if RESULTS["total_scenarios"] else 0
    )

    RESULTS["finished_at"] = datetime.now(timezone.utc).isoformat()

    with open("eval_results.json", "w", encoding="utf-8") as file:
        json.dump(RESULTS, file, indent=4, ensure_ascii=False)

    print("\nEvaluation summary")
    print("------------------")
    print(f"Total scenarios: {RESULTS['total_scenarios']}")
    print(f"Passed: {RESULTS['passed']}")
    print(f"Failed: {RESULTS['failed']}")
    print(f"Success rate: {RESULTS['success_rate']}%")
    print(f"Average latency: {RESULTS['average_latency_ms']} ms")
    print("Tool-call counts: Not exposed by current API")
    print("API cost: Not measured")
    print("Results saved to eval_results.json")


async def main():
    print("Twiggy Genie evaluation starting...")
    print(f"Running {len(SCENARIOS)} agent scenarios.")
    print("No orders will be placed by this evaluation.\n")

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        for name, prompt in SCENARIOS:
            await run_scenario(client, name, prompt)

    save_results()


if __name__ == "__main__":
    asyncio.run(main())
