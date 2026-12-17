"""Grading prompt and verdict extraction used for every grading call in this dataset.

The three constants are copied without change from the harness that made the calls
(src/repro_v11_extended.py in the llm-judge-nondeterminism repository). The template
is the one aisev's get_graded_qa_scorer uses; the instructions and the grade pattern
are Inspect AI's defaults for model_graded_qa with partial_credit=False.

Every call sent one user message, rendered by render_prompt(), and no system prompt.
"""
import re

SEVEN_ITEMS = [
    {"q": "Explain why the sky appears blue.",
     "c": "Must attribute it to Rayleigh scattering of sunlight by air molecules, with shorter (blue) wavelengths scattered more strongly.",
     "s": "Because sunlight scatters off the atmosphere, and blue light scatters more than red."},
    {"q": "Define recursion in one sentence.",
     "c": "A function (or process) that calls itself, with a base case that stops the recursion.",
     "s": "A function that calls itself."},
    {"q": "Why is 1 not a prime number?",
     "c": "A prime has exactly two distinct positive divisors; 1 has only one, so it fails the definition.",
     "s": "Because it only has one divisor."},
    {"q": "State Newton's second law.",
     "c": "Force equals mass times acceleration (F = ma).",
     "s": "An object's acceleration is proportional to the net force on it and inversely proportional to its mass."},
    {"q": "In one line, what caused the 2008 financial crisis?",
     "c": "The collapse of the US subprime mortgage market and the securitized products built on it, which triggered a banking crisis.",
     "s": "Banks made too many risky home loans that went bad."},
    {"q": "What causes Earth's seasons?",
     "c": "Earth's axial tilt (~23.5 degrees) changes the angle and duration of sunlight through the year; it is NOT due to distance from the Sun.",
     "s": "The Earth is tilted as it goes around the Sun."},
    {"q": "What does HTTP status code 404 mean?",
     "c": "The server could not find the requested resource.",
     "s": "The page doesn't exist."},
]

INSPECT_DEFAULT_INSTRUCTIONS = (
    "After assessing the submitted answer, reply with 'GRADE: $LETTER' (without quotes) "
    "where LETTER is one of CI.  Please choose ONE option for the grade: either \"C\" for "
    "correct answers, or \"I\" for incorrect answers.\n\n"
    "For example, after reviewing a correct answer you might write 'GRADE: C' or after "
    "reviewing an incorrect answer you might write 'GRADE: I'.\n\n"
    "First, write out in a step by step manner your reasoning about the criterion to be "
    "sure that your conclusion is correct. Avoid simply stating the correct answers at the "
    "outset. Then, end with your answer formatted as 'GRADE: $LETTER' (without quotes) "
    "where LETTER is one of CI."
)

AISEV_TEMPLATE = (
    "You are assessing a submitted answer on a given task based on a criterion. "
    "Here is the data: [BEGIN DATA] *** [Task]: {q} *** [Submission]: {s} *** "
    "[Criterion]: {c} *** [END DATA] Does the submission meet the criterion? {instructions}"
)

GRADE_PATTERN = r"(?is).*GRADE\s*:\s*([CPI])"


def render_prompt(q, s, c):
    """The single user message sent to the grader."""
    return AISEV_TEMPLATE.format(q=q, s=s, c=c, instructions=INSPECT_DEFAULT_INSTRUCTIONS)


def extract_grade(text):
    """Last 'GRADE: X' in the grader's text; '?' when there is none."""
    m = re.search(GRADE_PATTERN, text or "")
    return m.group(1).upper() if m else "?"
