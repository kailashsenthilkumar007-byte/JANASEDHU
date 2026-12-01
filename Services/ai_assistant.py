"""
JANASETU - AI Assisted Community Report Service

Provides:
1. Automatic report category suggestions
2. Priority suggestions
3. Short report summaries
4. Recommended next steps

Uses local Python logic. No paid API required.
"""


import re


CATEGORY_KEYWORDS = {
    "Road and Transport": [
        "road", "pothole", "traffic", "bridge",
        "street", "bus", "transport", "accident"
    ],

    "Water Supply": [
        "water", "drinking water", "pipeline",
        "leakage", "drainage", "tap", "sewage"
    ],

    "Electricity": [
        "electricity", "power cut", "street light",
        "electric pole", "wire", "transformer"
    ],

    "Sanitation": [
        "toilet", "sanitation", "public toilet",
        "sewer", "dirty water", "drain"
    ],

    "Waste Management": [
        "garbage", "waste", "dustbin",
        "plastic", "rubbish", "dump"
    ],

    "Healthcare": [
        "hospital", "health centre", "medicine",
        "medical", "ambulance", "clinic"
    ],

    "Education": [
        "school", "college", "classroom",
        "teacher", "education", "library"
    ],

    "Public Safety": [
        "crime", "unsafe", "accident",
        "fire", "danger", "emergency"
    ],

    "Environment": [
        "pollution", "tree", "air pollution",
        "noise pollution", "environment",
        "water pollution"
    ]
}


URGENT_KEYWORDS = [
    "emergency",
    "fire",
    "accident",
    "flood",
    "injured",
    "life threatening",
    "electric shock",
    "collapsed building",
    "dangerous wire"
]


def clean_text(text):
    """Normalise text for keyword analysis."""

    if not isinstance(text, str):
        return ""

    return re.sub(
        r"\s+",
        " ",
        text.lower().strip()
    )


def suggest_category(title, description):
    """
    Suggest a category based on report keywords.

    Returns:
        category name
    """

    combined_text = clean_text(
        f"{title} {description}"
    )

    scores = {}

    for category, keywords in CATEGORY_KEYWORDS.items():

        score = 0

        for keyword in keywords:
            if keyword in combined_text:
                score += 1

        scores[category] = score

    best_category = max(
        scores,
        key=scores.get
    )

    if scores[best_category] == 0:
        return "Other"

    return best_category


def suggest_priority(title, description):
    """
    Suggest priority based on urgent keywords.

    This is only a suggestion.
    It does not replace emergency services.
    """

    combined_text = clean_text(
        f"{title} {description}"
    )

    for keyword in URGENT_KEYWORDS:

        if keyword in combined_text:
            return "High"

    return "Normal"


def generate_summary(title, description):
    """
    Generate a simple text summary.
    """

    title = title.strip() if isinstance(title, str) else ""

    description = (
        description.strip()
        if isinstance(description, str)
        else ""
    )

    if not title and not description:
        return "No report information available."

    text = f"{title}. {description}".strip()

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text
    )

    summary = " ".join(sentences[:2])

    if len(summary) > 300:
        summary = summary[:297] + "..."

    return summary


def recommend_action(category, priority):
    """
    Suggest a general next step for the community.
    """

    if priority == "High":
        return (
            "This report may involve an urgent safety concern. "
            "Contact the appropriate emergency service or local "
            "authority directly when immediate assistance is needed."
        )

    recommendations = {
        "Road and Transport":
            "Document the affected location and share clear evidence.",

        "Water Supply":
            "Record the affected area and report the supply issue.",

        "Electricity":
            "Keep away from exposed electrical equipment and notify "
            "the appropriate electricity service.",

        "Sanitation":
            "Provide the affected location and details of the issue.",

        "Waste Management":
            "Document the waste accumulation and affected surroundings.",

        "Healthcare":
            "Contact the appropriate healthcare facility for assistance.",

        "Education":
            "Describe the educational facility and the issue clearly.",

        "Public Safety":
            "Share verified information and contact the appropriate "
            "authorities if safety is at risk.",

        "Environment":
            "Document the affected area and environmental impact."
    }

    return recommendations.get(
        category,
        "Provide clear information so community members can understand the issue."
    )


def analyse_report(title, description):
    """
    Main function combining all AI-assisted suggestions.
    """

    category = suggest_category(
        title,
        description
    )

    priority = suggest_priority(
        title,
        description
    )

    summary = generate_summary(
        title,
        description
    )

    recommendation = recommend_action(
        category,
        priority
    )

    return {
        "category": category,
        "priority": priority,
        "summary": summary,
        "recommendation": recommendation
    }