"""Skill catalogue + a context-aware skill extractor for job descriptions.

The extractor understands German and English postings and separates
REQUIRED skills from NICE-TO-HAVE skills ("ideally", "a plus", "von Vorteil", ...).
"""
import re

# skill name -> (category, keywords). A keyword is either a plain phrase
# (matched as a whole word, case-insensitive), a regex (starts with "re:"),
# or a CASE-SENSITIVE regex (starts with "cs:") for acronyms and words that are
# also normal English ("React" the framework vs. "react quickly").
SKILLS = {
    # Programming languages & frameworks
    "Python":          ("Programming", ["python"]),
    "Java":            ("Programming", ["java"]),
    "C":               ("Programming", [r"cs:\bC\b(?![+#])"]),
    "SQL":             ("Programming", ["sql", "sql server", "t-sql"]),
    "NoSQL":           ("Programming", ["nosql"]),
    "R":               ("Programming", [r"cs:\bR\b(?=[ ,.)]|$)"]),
    "SAS":             ("Programming", [r"cs:\bSAS\b"]),
    "PowerShell":      ("Programming", ["powershell"]),
    "TypeScript":      ("Programming", ["typescript"]),
    "Node.js":         ("Programming", ["node.js", "nodejs"]),
    "NestJS":          ("Programming", ["nestjs", "nest.js"]),
    "React":           ("Programming", ["react.js", "reactjs", r"cs:\bReact\b(?! (?:quickly|fast|schnell))"]),
    "Angular":         ("Programming", ["angular"]),
    "Spring Boot":     ("Programming", ["spring boot"]),
    "HTML/CSS":        ("Programming", ["html", "css"]),
    # Cloud & DevOps
    "Cloud":           ("Cloud & DevOps", ["cloud"]),
    "Azure":           ("Cloud & DevOps", ["azure"]),
    "AWS":             ("Cloud & DevOps", ["aws", "amazon web services"]),
    "Google Cloud":    ("Cloud & DevOps", ["google cloud", "gcp"]),
    "Kubernetes":      ("Cloud & DevOps", ["kubernetes", "aks", "k8s"]),
    "Docker":          ("Cloud & DevOps", ["docker"]),
    "Linux":           ("Cloud & DevOps", ["linux"]),
    "DevOps":          ("Cloud & DevOps", ["devops"]),
    "CI/CD":           ("Cloud & DevOps", ["ci/cd", "continuous integration"]),
    "GitHub Actions":  ("Cloud & DevOps", ["github actions"]),
    "Argo CD":         ("Cloud & DevOps", ["argo cd", "argocd"]),
    "Grafana":         ("Cloud & DevOps", ["grafana"]),
    "Prometheus":      ("Cloud & DevOps", ["prometheus"]),
    "Infrastructure as Code": ("Cloud & DevOps", ["infrastructure as code", "terraform", "bicep"]),
    "Git":             ("Cloud & DevOps", [r"re:\bgit\b"]),
    "GitHub":          ("Cloud & DevOps", [r"re:\bgithub\b(?! actions)"]),
    "GitLab":          ("Cloud & DevOps", ["gitlab"]),
    "Bitbucket":       ("Cloud & DevOps", ["bitbucket"]),
    "APIs":            ("Cloud & DevOps", [r"re:\bapis?\b", r"cs:\bREST(?:ful)?\b", "restful", "rest api", "rest-api", "schnittstellen"]),
    # Data & AI
    "Machine Learning": ("Data & AI", ["machine learning", "maschinelles lernen", "scikit-learn"]),
    "NumPy":           ("Data & AI", ["numpy"]),
    "pandas":          ("Data & AI", ["pandas"]),
    "Databricks":      ("Data & AI", ["databricks"]),
    "Airflow":         ("Data & AI", ["airflow"]),
    "dbt":             ("Data & AI", [r"re:\bdbt\b"]),
    "PostgreSQL":      ("Data & AI", ["postgresql", "postgres"]),
    "Data Warehouse":  ("Data & AI", ["data warehouse", "lakehouse", "data lake"]),
    "AI Tools":        ("Data & AI", [r"re:\b(?:ki|ai)\b", "künstliche intelligenz", "artificial intelligence"]),
    "Generative AI":   ("Data & AI", ["generative ai", "genai", "generative ki", "llm", "llms"]),
    "Agentic AI":      ("Data & AI", ["agentic", "ai agents", "ki-agenten"]),
    "LangChain":       ("Data & AI", ["langchain"]),
    "n8n":             ("Data & AI", ["n8n"]),
    "Power BI":        ("Data & AI", ["power bi", "powerbi"]),
    "Tableau":         ("Data & AI", ["tableau"]),
    "Data Analytics":  ("Data & AI", ["data analytics", "datenanalyse", "data analysis"]),
    "Databases":       ("Data & AI", ["datenbank", "datenbanken", "database", "databases", "dbms"]),
    "SAP":             ("Business Systems", [r"cs:\bSAP\b"]),
    "SAP Analytics Cloud": ("Business Systems", ["sap analytics cloud"]),
    "SAP S/4HANA":     ("Business Systems", ["s/4hana"]),
    "CRM":             ("Business Systems", [r"re:\bcrm\b"]),
    # Microsoft workplace
    "Microsoft 365":   ("Microsoft Workplace", ["microsoft 365", "ms 365", "office 365", "ms office", "ms-office"]),
    "Excel":           ("Microsoft Workplace", ["excel"]),
    "PowerPoint":      ("Microsoft Workplace", ["powerpoint"]),
    "Outlook":         ("Microsoft Workplace", ["outlook"]),
    "Teams":           ("Microsoft Workplace", ["microsoft teams", "ms teams",
                                                r"re:(?:powerpoint|excel|outlook)(?: und| and|,) teams"]),
    "SharePoint":      ("Microsoft Workplace", ["sharepoint"]),
    "Power Platform":  ("Microsoft Workplace", ["power platform"]),
    "Power Automate":  ("Microsoft Workplace", ["power automate"]),
    "Power Apps":      ("Microsoft Workplace", ["power apps"]),
    "Copilot Studio":  ("Microsoft Workplace", ["copilot studio"]),
    "Active Directory": ("Microsoft Workplace", ["active directory"]),
    "Entra ID":        ("Microsoft Workplace", ["entra id"]),
    "Exchange":        ("Microsoft Workplace", ["exchange server", "exchange online", "ms exchange", "microsoft exchange",
                                                r"re:(?:outlook|teams|active directory|microsoft 365)(?: und| and|,|/) ?exchange"]),
    # IT operations & security
    "Operating Systems": ("IT Operations", ["betriebssystem", "betriebssysteme", "operating system", "operating systems"]),
    "Networking":      ("IT Operations", ["netzwerk", "netzwerke", "network", "networks", "networking"]),
    "ITSM":            ("IT Operations", ["itsm", "it-service-management", "it service management"]),
    "Ticketing":       ("IT Operations", ["ticketsystem", "ticketing"]),
    "MDM":             ("IT Operations", [r"re:\bmdm\b", "mobile device management"]),
    "IT Architecture": ("IT Operations", ["it-architektur", "it architecture"]),
    "CrowdStrike":     ("Security", ["crowdstrike"]),
    # Tools & methods
    "Jira":            ("Tools & Methods", ["jira"]),
    "Confluence":      ("Tools & Methods", ["confluence"]),
    "Agile":           ("Tools & Methods", ["agil", "agile", "scrum"]),
    "Project Management": ("Tools & Methods", ["projektmanagement", "project management"]),
    "Canva":           ("Tools & Methods", ["canva"]),
    "Figma":           ("Tools & Methods", ["figma"]),
    "Social Media":    ("Tools & Methods", ["social media"]),
}

# Words that mark a sentence (or a section) as nice-to-have
NICE_MARKERS = [
    "nice to have", "nice-to-have", "a plus", "is a plus", "a bonus", "ideally", "preferably",
    "von vorteil", "idealerweise", "wünschenswert", "wuenschenswert", "kein muss",
    "optional", "gerne auch", "willkommen",
]
# A short line ending with ":" starts a new section (e.g. "Your profile:", "Wünschenswert:")
SECTION_HEADER = re.compile(r"^\s*[\w &/()\-äöüÄÖÜß]{2,40}:\s*$")
# Sections that describe the company or the benefits, not the candidate:
# skills mentioned there ("Linux laptop", "Python training budget") are ignored.
IGNORE_SECTIONS = [
    "benefits", "what we offer", "we offer", "our offer", "perks", "about us", "who we are",
    "wir bieten", "das bieten wir", "unser angebot", "deine vorteile", "ihre vorteile",
    "über uns", "ueber uns", "wer wir sind",
]


def category_of(skill: str) -> str:
    """Return the category of a known skill, or 'Other'."""
    return SKILLS.get(skill, ("Other", []))[0]


def _compile(skill: str, keyword: str) -> re.Pattern:
    if keyword.startswith("cs:"):
        return re.compile(keyword[3:])
    if keyword.startswith("re:"):
        return re.compile(keyword[3:], re.IGNORECASE)
    # whole word: not preceded/followed by a letter (so 'java' != 'javascript')
    return re.compile(r"(?<![a-zäöü])" + re.escape(keyword) + r"(?![a-zäöü])", re.IGNORECASE)


PATTERNS = {skill: [_compile(skill, kw) for kw in kws] for skill, (_, kws) in SKILLS.items()}


def _skills_in(text: str) -> list[str]:
    return [skill for skill, pats in PATTERNS.items() if any(p.search(text) for p in pats)]


def _is_nice(text: str) -> bool:
    low = text.lower()
    return any(m in low for m in NICE_MARKERS)


def _section_kind(line: str) -> str | None:
    """'nice' / 'ignore' / 'required' if the line is a section header, else None."""
    name = line.strip().strip("#*").strip().rstrip(":").strip().lower()
    if not SECTION_HEADER.match(line) and name not in IGNORE_SECTIONS:
        return None
    if any(name.startswith(h) for h in IGNORE_SECTIONS):
        return "ignore"
    return "nice" if _is_nice(name) else "required"


def extract_skills_detailed(text: str) -> dict[str, list[str]]:
    """Return {'required': [...], 'nice_to_have': [...]}.

    The text is split into lines and sentences. A skill counts as nice-to-have
    if its sentence contains a marker like "ideally" / "von Vorteil", or if it
    appears under a section header such as "Nice to have:" / "Wünschenswert:".
    Skills under "Benefits:" / "Wir bieten:" / "About us:" are ignored.
    If a skill is found both as required and nice-to-have, required wins.
    """
    required, nice = set(), set()
    section = "required"
    for line in text.splitlines():
        kind = _section_kind(line)
        if kind:
            section = kind
            continue
        if section == "ignore":
            continue
        in_nice_section = section == "nice"
        for sentence in re.split(r"(?<=[.!?;])\s+", line):
            found = _skills_in(sentence)
            if not found:
                continue
            (nice if in_nice_section or _is_nice(sentence) else required).update(found)
    order = list(SKILLS)
    return {
        "required": sorted(required, key=order.index),
        "nice_to_have": sorted(nice - required, key=order.index),
    }


def extract_skills(text: str) -> list[str]:
    """All skills found in the text (required + nice-to-have)."""
    d = extract_skills_detailed(text)
    return d["required"] + d["nice_to_have"]
