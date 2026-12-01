"""
JANASETU - Content Moderation Service

Basic rule-based content moderation.
This is not an AI model or a replacement for human review.
"""

import re


# Common spam patterns
SPAM_PATTERNS = [
    r"(.)\1{8,}",                 # Excessive repeated characters
    r"(https?://\S+\s*){4,}",     # Multiple links
    r"\b(buy now|click here|free money)\b",
    r"\b(earn money instantly|guaranteed income)\b"
]


# Basic abusive-content terms.
# Extend this list carefully after reviewing local-language needs.
BLOCKED_TERMS = {
    "spamword1",
    "spamword2"
}


def moderate_content(content):
    """
    Analyse submitted text.

    Returns:
        {
            "approved": bool,
            "flags": list,
            "message": str
        }
    """

    if not isinstance(content, str):
        return {
            "approved": False,
            "flags": ["invalid_content"],
            "message": "Invalid content format."
        }

    content = content.strip()

    if not content:
        return {
            "approved": False,
            "flags": ["empty_content"],
            "message": "Content cannot be empty."
        }

    flags = []
    normalized = content.lower()

    # Check excessive length
    if len(content) > 5000:
        flags.append("content_too_long")

    # Check repeated characters
    if re.search(r"(.)\1{8,}", content):
        flags.append("repeated_characters")

    # Check spam patterns
    for pattern in SPAM_PATTERNS:
        if re.search(pattern, normalized, re.IGNORECASE):
            flags.append("possible_spam")
            break

    # Check blocked terms
    words = set(re.findall(r"\b[a-zA-Z0-9_]+\b", normalized))

    if words.intersection(BLOCKED_TERMS):
        flags.append("blocked_term")

    # Do not automatically reject uncertain content.
    # Flagged submissions should be reviewed by a moderator.
    if flags:
        return {
            "approved": False,
            "flags": flags,
            "message": "Content requires moderator review."
        }

    return {
        "approved": True,
        "flags": [],
        "message": "Content passed basic checks."
    }