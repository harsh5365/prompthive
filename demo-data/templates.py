"""A deterministic catalog of 100 topics × 10 formats × 10 audiences."""

from itertools import product
from random import Random

TOPICS = {
    "engineering": [
        "API pagination", "database migrations", "code review", "background jobs",
        "error handling", "cache invalidation", "integration testing", "query optimization",
        "release automation", "service monitoring",
    ],
    "design": [
        "mobile navigation", "accessible forms", "design tokens", "empty states",
        "dashboard layouts", "usability testing", "typography", "dark mode",
        "responsive tables", "checkout design",
    ],
    "marketing": [
        "newsletter growth", "product positioning", "launch campaigns", "audience research",
        "content calendars", "search intent", "brand voice", "landing pages",
        "customer stories", "community outreach",
    ],
    "product": [
        "feature prioritization", "product discovery", "onboarding flows", "user interviews",
        "roadmap planning", "churn reduction", "pilot programs", "release notes",
        "customer feedback", "product adoption",
    ],
    "analytics": [
        "survey design", "data cleaning", "cohort analysis", "retention metrics",
        "experiment design", "data visualization", "funnel analysis", "metric definitions",
        "spreadsheet audits", "trend analysis",
    ],
    "writing": [
        "technical documentation", "executive summaries", "case studies", "copy editing",
        "story structure", "blog outlines", "style guides", "interview questions",
        "presentation scripts", "plain language",
    ],
    "learning": [
        "spaced repetition", "active recall", "peer mentoring", "lesson planning",
        "note taking", "project-based learning", "reading comprehension", "practice quizzes",
        "study routines", "workshop facilitation",
    ],
    "operations": [
        "inventory planning", "vendor selection", "quality checks", "resource scheduling",
        "incident reviews", "handover notes", "process mapping", "support triage",
        "equipment tracking", "capacity planning",
    ],
    "leadership": [
        "team retrospectives", "delegation", "meeting agendas", "goal setting",
        "remote collaboration", "conflict resolution", "hiring interviews", "team onboarding",
        "decision logs", "constructive feedback",
    ],
    "creative": [
        "podcast production", "storyboarding", "character development", "photo composition",
        "short film editing", "event posters", "exhibit planning", "creative briefs",
        "world building", "visual storytelling",
    ],
}

FORMATS = {
    "Checklist": "Build a checklist in execution order. Give a pass criterion for each item.",
    "Workshop": "Plan a 45-minute session with time boxes, a group activity and a closing reflection.",
    "Field guide": "Explain the essentials, show a worked example and flag three common mistakes.",
    "Decision brief": "Compare two approaches by effort, impact and trade-offs. Recommend one.",
    "Practice quiz": "Write five scenario questions. Put answers and reasoning in a separate section.",
    "Weekly plan": "Set one outcome for each weekday. List dependencies and a Friday review.",
    "Review rubric": "Define four scoring criteria with examples of weak and strong performance.",
    "Case study": "Create a fictional situation with a constraint, a decision and a measurable outcome.",
    "FAQ": "Answer six likely questions in plain language. Include an example for the hardest one.",
    "Coaching session": "Ask one diagnostic question at a time. Wait for a reply before suggesting an exercise.",
}

AUDIENCES = {
    "new hires": "Explain unfamiliar terms and identify when to ask a teammate for help.",
    "founders": "Work within a small budget and highlight the highest-impact first step.",
    "students": "Use an example that can be reproduced in a classroom.",
    "team leads": "Include delegation choices and a way to track progress.",
    "freelancers": "Address client expectations and limits on scope.",
    "nonprofits": "Assume a mix of volunteers and staff with limited time.",
    "remote teams": "Use asynchronous methods that work across time zones.",
    "consultants": "Include a client-facing deliverable and its acceptance criteria.",
    "career changers": "Connect the concepts to transferable skills from other roles.",
    "small businesses": "Favor low-cost tools and explain ongoing maintenance.",
}


def catalog() -> list[tuple[str, str, str, str]]:
    topics = [(category, topic) for category, names in TOPICS.items() for topic in names]
    rows = [(category, topic, form, audience)
            for (category, topic), form, audience in product(topics, FORMATS, AUDIENCES)]
    Random(2026).shuffle(rows)
    return rows
