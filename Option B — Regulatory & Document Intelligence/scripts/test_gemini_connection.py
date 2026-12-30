
from app.services.gemini_client import generate_answer


def main():
    prompt = (
        "Reply with exactly this text: "
        "Gemini connection successful."
    )

    try:
        answer = generate_answer(prompt)
        print("Gemini API response:")
        print(answer)
        print("GEMINI CONNECTION: SUCCESS")

    except Exception as error:
        print("GEMINI CONNECTION: FAILED")
        print(f"Error type: {type(error).__name__}")
        print(f"Error message: {error}")


if __name__ == "__main__":
    main()
