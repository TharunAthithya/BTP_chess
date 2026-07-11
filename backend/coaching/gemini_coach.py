import os
import json
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

from coaching.schemas import CoachingExplanation
from coaching.prompt_builder import build_coaching_prompt

# Resolve the path to the backend/.env file and load it
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BACKEND_DIR / ".env")


def generate_coaching_explanation(analysis: dict) -> dict:
    """
    Generates a structured coaching explanation for the provided move analysis
    using the official Google GenAI SDK.
    """
    # 1. Verify GEMINI_API_KEY
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is missing from the environment/dotenv.")

    # 2. Get the model configuration
    # Default to gemini-3.5-flash as it's the recommended model in the current environment
    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")

    # 3. Configure temperature
    # We choose 0.2 to keep the explanation highly grounded and minimize creative fabrications.
    temperature = 0.2

    # Initialize the GenAI Client
    try:
        client = genai.Client(api_key=api_key)
    except Exception as e:
        raise RuntimeError(f"Failed to initialize the Google GenAI Client: {e}")

    from coaching.validator import GroundingValidator

    attempts = 3
    feedback = ""
    coaching_dict = None
    validation_issues = []

    for attempt in range(attempts):
        # Build the coaching prompt with feedback if any
        prompt = build_coaching_prompt(analysis, feedback)

        # 4. Generate the structured content from Gemini
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CoachingExplanation,
                    temperature=temperature,
                ),
            )
        except Exception as api_err:
            err_msg = str(api_err)
            # If the primary model is experiencing 503 or overload, try the stable gemini-3.1-flash-lite fallback
            if ("503" in err_msg or "unavailable" in err_msg.lower() or "overloaded" in err_msg.lower() or "high demand" in err_msg.lower()) and model_name != "gemini-3.1-flash-lite":
                fallback_model = "gemini-3.1-flash-lite"
                try:
                    response = client.models.generate_content(
                        model=fallback_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=CoachingExplanation,
                            temperature=temperature,
                        ),
                    )
                except Exception as fallback_err:
                    raise RuntimeError(f"Gemini API failure on primary and fallback: {fallback_err}")
            else:
                if "API_KEY_INVALID" in err_msg or "invalid API key" in err_msg.lower():
                    raise RuntimeError(f"Gemini API authentication failed: {api_err}")
                elif "RESOURCE_EXHAUSTED" in err_msg or "quota" in err_msg.lower():
                    raise RuntimeError(f"Gemini API quota/rate-limit reached: {api_err}")
                elif "not found" in err_msg.lower() or "404" in err_msg:
                    raise RuntimeError(f"Gemini model '{model_name}' not found: {api_err}")
                else:
                    raise RuntimeError(f"Gemini API failure: {api_err}")

        # Check for empty model response
        if not response or not response.text:
            raise ValueError("Received empty response from the Gemini API.")

        # 5. Parse and validate the response against Pydantic schema
        try:
            coaching_data = json.loads(response.text)
        except json.JSONDecodeError as json_err:
            raise ValueError(f"Failed to parse response as JSON: {json_err}. Raw text: {response.text}")

        try:
            validated_explanation = CoachingExplanation(**coaching_data)
            coaching_dict = validated_explanation.model_dump()
        except Exception as pydantic_err:
            raise ValueError(f"Structured-output parsing/validation failed against Pydantic schema: {pydantic_err}")

        # Grounding validation check
        validation_report = GroundingValidator.validate(analysis, coaching_dict)
        if validation_report["is_valid"]:
            # Optionally add a validation metadata flag to response
            coaching_dict["validation_passed"] = True
            coaching_dict["validation_attempts"] = attempt + 1
            return coaching_dict
        else:
            validation_issues = validation_report["issues"]
            feedback = "\n".join(f"- {issue}" for issue in validation_issues)

    # If all attempts failed validation, perform safe degradation
    degraded_dict = GroundingValidator.degrade_explanation(analysis, coaching_dict, validation_issues)
    degraded_dict["validation_passed"] = False
    degraded_dict["validation_attempts"] = attempts
    degraded_dict["validation_issues"] = validation_issues
    return degraded_dict

