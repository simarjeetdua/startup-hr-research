"""Read the resume PDF and return the skills it literally names."""
import re
from pypdf import PdfReader

# skill -> (matching bucket, regex). Skills absent from the resume are listed too, so gaps count against a job.
TAXONOMY = {
    # bucket "stack": MERN / full stack
    "JavaScript": ("stack", r"javascript"), "TypeScript": ("stack", r"typescript"), "React": ("stack", r"react(?!\s*native)"),
    "Next.js": ("stack", r"next\.?js"), "Redux/Zustand": ("stack", r"redux|zustand"), "HTML/CSS": ("stack", r"html|css"),
    "Tailwind": ("stack", r"tailwind"), "MongoDB": ("stack", r"mongo"), "Express": ("stack", r"express"),
    "React Native": ("stack", r"react native"), "Flutter": ("stack", r"flutter"), "Angular": ("stack", r"angular"), "PHP": ("stack", r"\bphp\b"),
    # bucket "backend"
    "Node.js": ("backend", r"node"), "REST API": ("backend", r"rest(ful)?\b|\bapis?\b"), "Python": ("backend", r"python"),
    "FastAPI/Flask": ("backend", r"fastapi|flask"), "Django": ("backend", r"django"), "SQL": ("backend", r"sql"), "PostgreSQL": ("backend", r"postgres|supabase"),
    "Authentication": ("backend", r"jwt|rbac|authenti|clerk"), "Java": ("backend", r"\bjava\b"), "Go": ("backend", r"golang"),
    "OOP/DSA": ("backend", r"oop|object.oriented|data structures"), "System Design": ("backend", r"system design"),
    "Payments": ("backend", r"razorpay|payment"), "Queues/Caching": ("backend", r"redis|rabbitmq|kafka"),
    # bucket "ai"
    "LLM": ("ai", r"\bllms?\b|large language"), "Generative AI": ("ai", r"generative|gen\s?ai"), "Agentic AI": ("ai", r"agentic|multi-agent"),
    "LangChain": ("ai", r"langchain"), "LangGraph": ("ai", r"langgraph"), "MCP": ("ai", r"\bmcp\b"), "RAG": ("ai", r"\brag\b|retrieval.augmented"),
    "Prompt Engineering": ("ai", r"prompt (engineer|design)|prompts"), "Vector DB": ("ai", r"pinecone|vector|faiss|qdrant"), "AI coding tools": ("ai", r"claude code|cursor|codex"),
    "Classical ML": ("ai", r"scikit|machine learning"), "Deep Learning": ("ai", r"tensorflow|pytorch|deep learning"),
    "Computer Vision": ("ai", r"computer vision|opencv"),
    # bucket "cloud"
    "AWS": ("cloud", r"\baws\b|ec2"), "GCP": ("cloud", r"\bgcp\b|google cloud"), "Docker": ("cloud", r"docker"), "CI/CD": ("cloud", r"ci/?\s?cd"),
    "Kubernetes": ("cloud", r"kubernetes|k8s"), "Git": ("cloud", r"\bgit\b|github"),
}


def resume_text(path):
    return "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)


def resume_skills(path):
    text = resume_text(path)
    return {name for name, (_, rx) in TAXONOMY.items() if re.search(rx, text, re.I)}
