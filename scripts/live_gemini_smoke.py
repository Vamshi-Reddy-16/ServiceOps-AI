"""Run one bounded synthetic Gemini extraction only when explicitly configured."""

from serviceops_api.ai import extract_with_gemini, gemini_available


def main() -> None:
    if not gemini_available():
        print("LIVE_SMOKE_PENDING: AI_MODE=gemini and GOOGLE_API_KEY are required; no call made.")
        return
    result, metadata = extract_with_gemini(
        message="My refrigerator is not cooling near Metro station at 11:00.", language="en"
    )
    print({"model": metadata.get("model"), "status": "success", "fields": result.model_dump()})


if __name__ == "__main__":
    main()
