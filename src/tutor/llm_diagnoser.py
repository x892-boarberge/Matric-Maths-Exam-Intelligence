import os
from dotenv import load_dotenv
from openai import OpenAI
from typing import Optional

# Load the API key from the .env file
load_dotenv()

def diagnose_unknown(skill_id: str, learner_text: str, expected_answer: str) -> Optional[str]:
    """
    Uses the LLM to diagnose a misconception when deterministic rules fail.
    Returns a string like 'M_SIGN_ERROR' or None.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("  [LLM Fallback]: No API key found.")
        return None
        
    client = OpenAI(api_key=api_key)
    
    prompt = f"""
    You are an expert South African mathematics tutor.
    The learner is working on skill: {skill_id}.
    The expected answer is: {expected_answer}.
    
    The learner wrote:
    {learner_text}
    
    The learner made a mistake. Based on their working, identify the specific mathematical misconception.
    Return ONLY a short snake_case identifier starting with M_ (e.g., M_SIGN_ERROR, M_ADDED_INSTEAD_OF_MULTIPLIED). 
    If you cannot determine a specific misconception, return "M_UNKNOWN".
    """
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=20
        )
        misconception = response.choices[0].message.content.strip()
        
        # Clean up the response in case the LLM adds formatting
        misconception = misconception.replace("`", "").replace(".", "").strip()
        
        if misconception.startswith("M_") and misconception != "M_UNKNOWN":
            return misconception
        return None
    except Exception as e:
        print(f"  [LLM Diagnoser Error: {e}]")
        return None