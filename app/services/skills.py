"""Skill taxonomy and text utilities shared by resume analysis, job matching and interviews."""
import math
import re
from collections import Counter

# canonical name -> (category, aliases matched in text)
SKILLS: dict[str, tuple[str, tuple[str, ...]]] = {
    # languages
    "Python": ("language", ("python",)),
    "Java": ("language", ("java",)),
    "C": ("language", ("c programming", "c language")),
    "C++": ("language", ("c++", "cpp")),
    "C#": ("language", ("c#", "csharp")),
    "JavaScript": ("language", ("javascript", "js", "es6")),
    "TypeScript": ("language", ("typescript",)),
    "Go": ("language", ("golang",)),
    "Kotlin": ("language", ("kotlin",)),
    "Swift": ("language", ("swift",)),
    "PHP": ("language", ("php",)),
    "R": ("language", ("r programming", "rstudio")),
    "SQL": ("language", ("sql",)),
    # web
    "HTML": ("web", ("html", "html5")),
    "CSS": ("web", ("css", "css3")),
    "React": ("web", ("react", "react.js", "reactjs")),
    "Angular": ("web", ("angular",)),
    "Vue": ("web", ("vue", "vue.js", "vuejs")),
    "Next.js": ("web", ("next.js", "nextjs")),
    "Node.js": ("web", ("node.js", "nodejs", "node")),
    "Express": ("web", ("express.js", "expressjs", "express js")),
    "Django": ("web", ("django",)),
    "Flask": ("web", ("flask",)),
    "Spring Boot": ("web", ("spring boot", "springboot", "spring")),
    "FastAPI": ("web", ("fastapi",)),
    "Tailwind CSS": ("web", ("tailwind", "tailwindcss", "tailwind css")),
    "Bootstrap": ("web", ("bootstrap",)),
    "REST APIs": ("web", ("rest api", "rest apis", "restful", "rest services")),
    "GraphQL": ("web", ("graphql",)),
    # data & AI
    "Machine Learning": ("data", ("machine learning", "ml")),
    "Deep Learning": ("data", ("deep learning", "neural networks", "neural network")),
    "NLP": ("data", ("nlp", "natural language processing")),
    "Computer Vision": ("data", ("computer vision", "opencv")),
    "TensorFlow": ("data", ("tensorflow",)),
    "PyTorch": ("data", ("pytorch",)),
    "Scikit-learn": ("data", ("scikit-learn", "sklearn", "scikit learn")),
    "Pandas": ("data", ("pandas",)),
    "NumPy": ("data", ("numpy",)),
    "Data Analysis": ("data", ("data analysis", "data analytics")),
    "Data Visualization": ("data", ("data visualization", "matplotlib", "seaborn")),
    "Power BI": ("data", ("power bi", "powerbi")),
    "Tableau": ("data", ("tableau",)),
    "Excel": ("data", ("excel",)),
    "Generative AI": ("data", ("generative ai", "genai", "llm", "llms", "prompt engineering")),
    # databases
    "MySQL": ("database", ("mysql",)),
    "PostgreSQL": ("database", ("postgresql", "postgres")),
    "MongoDB": ("database", ("mongodb", "mongo")),
    "SQLite": ("database", ("sqlite",)),
    "Redis": ("database", ("redis",)),
    "Firebase": ("database", ("firebase",)),
    "Oracle": ("database", ("oracle",)),
    # cloud & devops
    "AWS": ("cloud", ("aws", "amazon web services")),
    "Azure": ("cloud", ("azure",)),
    "Google Cloud": ("cloud", ("gcp", "google cloud")),
    "Docker": ("cloud", ("docker",)),
    "Kubernetes": ("cloud", ("kubernetes", "k8s")),
    "CI/CD": ("cloud", ("ci/cd", "cicd", "jenkins", "github actions")),
    "Linux": ("cloud", ("linux", "unix")),
    "Git": ("tool", ("git", "github", "gitlab")),
    # core CS
    "Data Structures": ("core", ("data structures", "dsa", "data structures and algorithms")),
    "Algorithms": ("core", ("algorithms", "algorithm")),
    "OOP": ("core", ("oop", "oops", "object oriented", "object-oriented")),
    "DBMS": ("core", ("dbms", "database management")),
    "Operating Systems": ("core", ("operating systems", "operating system")),
    "Computer Networks": ("core", ("computer networks", "networking")),
    "System Design": ("core", ("system design",)),
    "Microservices": ("core", ("microservices", "microservice")),
    # testing & tools
    "Testing": ("tool", ("unit testing", "testing", "junit", "pytest", "selenium")),
    "Agile": ("tool", ("agile", "scrum")),
    "Jira": ("tool", ("jira",)),
    "Figma": ("tool", ("figma",)),
    "Android": ("tool", ("android",)),
    "Flutter": ("tool", ("flutter",)),
    "React Native": ("tool", ("react native",)),
    # soft
    "Communication": ("soft", ("communication",)),
    "Leadership": ("soft", ("leadership",)),
    "Teamwork": ("soft", ("teamwork", "collaboration", "team player")),
    "Problem Solving": ("soft", ("problem solving", "problem-solving")),
}

CATEGORY_ADVICE = {
    "language": "Solve 15-20 practice problems in {skill} and rebuild one of your projects with it so you can show working code.",
    "web": "Build a small end-to-end feature with {skill} (one page plus one API) and add it to your projects section.",
    "data": "Complete one guided {skill} project on a public dataset and record the metric you achieved on your resume.",
    "database": "Design a schema and write joins, indexes and aggregate queries in {skill}; mention it in a project bullet.",
    "cloud": "Deploy one existing project using {skill} and document the steps; hands-on deployment is what recruiters check.",
    "core": "Revise {skill} fundamentals and practise explaining them aloud; expect direct interview questions on it.",
    "tool": "Use {skill} in your current project workflow for two weeks so you can describe real usage, not just familiarity.",
    "soft": "Add one concrete example to your resume that demonstrates {skill}, with the outcome you produced.",
}

STOPWORDS = frozenset(
    """a an the and or but if while of at by for with about against between into through during before after above
    below to from up down in out on off over under again further then once here there when where why how all any both
    each few more most other some such no nor not only own same so than too very can will just should now is are was
    were be been being have has had do does did this that these those i you he she it we they them his her its our
    your their my me us as what which who whom would could also etc using use used work working experience role team
    job candidate ability strong good must required requirements responsibilities years year including across
    preferred looking plus skills knowledge understanding""".split()
)


def _pattern(alias: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9+#])" + re.escape(alias) + r"(?![A-Za-z0-9+#])", re.IGNORECASE)


_COMPILED = {name: [_pattern(a) for a in aliases] for name, (_cat, aliases) in SKILLS.items()}
_LOOKUP = {alias.lower(): name for name, (_cat, aliases) in SKILLS.items() for alias in aliases}
_LOOKUP.update({name.lower(): name for name in SKILLS})


def extract_skills(text: str) -> list[str]:
    """Return canonical skills mentioned in the text, in taxonomy order."""
    return [name for name, patterns in _COMPILED.items() if any(p.search(text) for p in patterns)]


def canonical(skill: str) -> str:
    """Normalise a free-typed skill ("reactjs" -> "React"); unknown skills are title-cased."""
    cleaned = " ".join(skill.split())
    return _LOOKUP.get(cleaned.lower(), cleaned)


def category(skill: str) -> str:
    return SKILLS.get(skill, ("tool", ()))[0]


def advice_for(skill: str) -> str:
    return CATEGORY_ADVICE[category(skill)].format(skill=skill)


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z][a-z0-9+#.]*", text.lower()) if t not in STOPWORDS and len(t) > 1]


def cosine_similarity(a: str, b: str) -> float:
    """Bag-of-words cosine similarity between two texts (0-1)."""
    va, vb = Counter(tokens(a)), Counter(tokens(b))
    if not va or not vb:
        return 0.0
    dot = sum(va[t] * vb[t] for t in va.keys() & vb.keys())
    norm = math.sqrt(sum(v * v for v in va.values())) * math.sqrt(sum(v * v for v in vb.values()))
    return dot / norm if norm else 0.0
