
from google import genai

from app.core.config import settings


def generate_answer(prompt: str) -> str:
    """
    Send a prompt to Gemini and return its text response.

    Args:
        prompt: The prompt prepared by the backend.

    Returns:
        The generated answer as plain text.

    Raises:
        ValueError: If the prompt is empty or Gemini returns no text.
        RuntimeError: If the Gemini API key is not configured.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt must not be empty.")

    if not settings.gemini_api_key:
        raise RuntimeError("Gemini API key is not configured.")

    client = genai.Client(
        api_key=settings.gemini_api_key,
    )

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
    )

    answer = response.text

    if not answer or not answer.strip():
        raise ValueError("Gemini returned an empty response.")

    return answer.strip()
