
from google import genai
from app.config import settings


def main():
    client = genai.Client(api_key=settings.gemini_api_key)

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents="Reply with exactly: GEMINI_CONNECTED"
    )

    print("Gemini API connection successful!")
    print("Model:", settings.gemini_model)
    print("Response:", response.text)


if __name__ == "__main__":
    main()
