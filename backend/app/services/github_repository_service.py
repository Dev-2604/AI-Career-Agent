
import asyncio
import base64
import json
import re
import tomllib
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import GitHubRepository
from app.services.github_account_service import (
    get_github_account,
    get_valid_github_access_token,
)


GITHUB_API = "https://api.github.com"
MAX_CONCURRENT_REPOSITORIES = 5
MAX_MANIFESTS_PER_REPOSITORY = 4

MANIFEST_FILES = {
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "pubspec.yaml",
    "cargo.toml",
    "go.mod",
    "gemfile",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
}

PACKAGE_ALIASES = {
    "fastapi": "FastAPI",
    "flask": "Flask",
    "django": "Django",
    "langchain": "LangChain",
    "langchain-community": "LangChain",
    "langgraph": "LangGraph",
    "llama-index": "LlamaIndex",
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "transformers": "Hugging Face Transformers",
    "torch": "PyTorch",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "scikit-learn": "Scikit-learn",
    "sklearn": "Scikit-learn",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "opencv-python": "OpenCV",
    "opencv-python-headless": "OpenCV",
    "mediapipe": "MediaPipe",
    "streamlit": "Streamlit",
    "gradio": "Gradio",
    "chromadb": "ChromaDB",
    "faiss-cpu": "FAISS",
    "faiss-gpu": "FAISS",
    "pgvector": "pgvector",
    "psycopg": "PostgreSQL",
    "psycopg2": "PostgreSQL",
    "sqlalchemy": "SQLAlchemy",
    "alembic": "Alembic",
    "redis": "Redis",
    "celery": "Celery",
    "react": "React",
    "next": "Next.js",
    "next.js": "Next.js",
    "vue": "Vue.js",
    "angular": "Angular",
    "express": "Express.js",
    "tailwindcss": "Tailwind CSS",
    "flutter": "Flutter",
    "firebase": "Firebase",
    "supabase": "Supabase",
    "pydantic": "Pydantic",
    "httpx": "HTTPX",
    "pytest": "Pytest",
    "docker": "Docker",
}

README_ALIASES = {
    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "Django": ["django"],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "RAG": ["retrieval augmented generation", "rag"],
    "LLM": ["large language model", "llm"],
    "Generative AI": ["generative ai", "genai"],
    "Agentic AI": ["agentic ai", "ai agent"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "OpenCV": ["opencv"],
    "MediaPipe": ["mediapipe"],
    "React": ["react"],
    "Next.js": ["next.js"],
    "Flutter": ["flutter"],
    "PostgreSQL": ["postgresql"],
    "MongoDB": ["mongodb"],
    "MySQL": ["mysql"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes"],
    "AWS": ["amazon web services", "aws"],
    "Azure": ["microsoft azure", "azure"],
    "GitHub Actions": ["github actions"],
}


class GitHubAPIError(Exception):
    pass


async def _github_get(
    client: httpx.AsyncClient,
    url: str,
    params: dict | None = None,
    optional: bool = False,
):
    response = await client.get(url, params=params)

    if optional and response.status_code == 404:
        return None

    if response.status_code == 403:
        remaining = response.headers.get("X-RateLimit-Remaining")

        if remaining == "0":
            raise GitHubAPIError(
                "GitHub API rate limit reached. Try syncing again later."
            )

    if response.status_code >= 400:
        raise GitHubAPIError(
            f"GitHub API request failed with status {response.status_code}."
        )

    return response


def _decode_github_content(data: dict | None) -> str:
    if not data:
        return ""

    content = data.get("content", "")
    encoding = data.get("encoding")

    if encoding == "base64" and content:
        try:
            return base64.b64decode(content).decode(
                "utf-8", errors="replace"
            )
        except Exception:
            return ""

    return content or ""


def _extract_dependency_names(
    filename: str,
    content: str,
) -> list[str]:
    filename = filename.lower()
    names: set[str] = set()

    try:
        if filename == "package.json":
            data = json.loads(content)

            for section in ("dependencies", "devDependencies"):
                names.update(data.get(section, {}).keys())

        elif filename == "pyproject.toml":
            data = tomllib.loads(content)

            project = data.get("project", {})
            for dependency in project.get("dependencies", []):
                match = re.match(
                    r"\s*([A-Za-z0-9_.-]+)", dependency
                )
                if match:
                    names.add(match.group(1))

            poetry = (
                data.get("tool", {})
                .get("poetry", {})
                .get("dependencies", {})
            )
            names.update(poetry.keys())

        elif filename == "composer.json":
            data = json.loads(content)
            names.update(data.get("require", {}).keys())
            names.update(data.get("require-dev", {}).keys())

        elif filename == "requirements.txt":
            for line in content.splitlines():
                line = line.split("#", 1)[0].strip()
                match = re.match(
                    r"([A-Za-z0-9_.-]+)", line
                )
                if match:
                    names.add(match.group(1))

        else:
            patterns = [
                r"^\s*([A-Za-z0-9_.-]+)\s*[=<>~!]",
                r'^\s*([A-Za-z0-9_.-]+)\s*=',
                r'<artifactId>([^<]+)</artifactId>',
            ]

            for line in content.splitlines():
                for pattern in patterns:
                    match = re.search(pattern, line)
                    if match:
                        names.add(match.group(1))

    except (ValueError, TypeError, KeyError):
        pass

    return sorted(names, key=str.lower)


def _normalize_dependency(name: str) -> str:
    return name.lower().replace("_", "-").strip()


def _analyze_repository(
    repo: dict,
    languages: dict[str, int],
    readme: str,
    dependencies: list[str],
    manifest_names: list[str],
) -> tuple[list[str], dict[str, Any]]:
    evidence: dict[str, set[str]] = {}

    def add_technology(name: str, source: str):
        evidence.setdefault(name, set()).add(source)

    # GitHub language statistics
    for language in languages:
        add_technology(language, "GitHub language statistics")

    # Dependency manifests
    for dependency in dependencies:
        normalized = _normalize_dependency(dependency)
        technology = PACKAGE_ALIASES.get(normalized)

        if technology:
            add_technology(technology, "Dependency manifest")

    # README keyword evidence
    readme_lower = readme.lower()

    for technology, keywords in README_ALIASES.items():
        for keyword in keywords:
            pattern = r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])"

            if re.search(pattern, readme_lower):
                add_technology(technology, "README")

    technologies = sorted(evidence.keys(), key=str.lower)

    analysis = {
        "analysis_method": "rule_based_v1",
        "repository": {
            "full_name": repo.get("full_name"),
            "private": repo.get("private", False),
            "fork": repo.get("fork", False),
            "archived": repo.get("archived", False),
            "stars": repo.get("stargazers_count", 0),
            "default_branch": repo.get("default_branch"),
            "updated_at": repo.get("updated_at"),
            "topics": repo.get("topics", []),
        },
        "languages": languages,
        "dependencies": dependencies,
        "manifests_inspected": manifest_names,
        "readme_excerpt": readme[:1500] if readme else None,
        "technology_evidence": {
            name: sorted(sources)
            for name, sources in evidence.items()
        },
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }

    return technologies, analysis


async def _enrich_repository(
    client: httpx.AsyncClient,
    repo: dict,
    semaphore: asyncio.Semaphore,
) -> dict:
    async with semaphore:
        owner = repo["owner"]["login"]
        name = repo["name"]

        base_url = f"{GITHUB_API}/repos/{owner}/{name}"

        languages_response, contents_response, readme_response = (
            await asyncio.gather(
                _github_get(
                    client, f"{base_url}/languages", optional=True
                ),
                _github_get(
                    client, f"{base_url}/contents", optional=True
                ),
                _github_get(
                    client, f"{base_url}/readme", optional=True
                ),
            )
        )

        languages = (
            languages_response.json()
            if languages_response is not None
            else {}
        )

        root_contents = (
            contents_response.json()
            if contents_response is not None
            else []
        )

        readme_data = (
            readme_response.json()
            if readme_response is not None
            else None
        )

        readme = _decode_github_content(readme_data)

        if isinstance(root_contents, dict):
            root_contents = []

        manifest_items = [
            item for item in root_contents
            if item.get("type") == "file"
            and item.get("name", "").lower() in MANIFEST_FILES
        ]

        manifest_items = manifest_items[:MAX_MANIFESTS_PER_REPOSITORY]

        manifest_results = await asyncio.gather(
            *[
                _github_get(
                    client,
                    item["url"],
                    optional=True,
                )
                for item in manifest_items
            ]
        )

        dependencies: set[str] = set()
        manifest_names = []

        for item, response in zip(manifest_items, manifest_results):
            if response is None:
                continue

            content = _decode_github_content(response.json())

            if content:
                manifest_names.append(item["name"])
                dependencies.update(
                    _extract_dependency_names(
                        item["name"], content
                    )
                )

        technologies, analysis = _analyze_repository(
            repo=repo,
            languages=languages,
            readme=readme,
            dependencies=sorted(dependencies),
            manifest_names=manifest_names,
        )

        return {
            "repository_name": repo["full_name"],
            "repository_url": repo["html_url"],
            "description": repo.get("description"),
            "technologies": technologies,
            "analysis": analysis,
        }


async def _fetch_all_repositories(
    client: httpx.AsyncClient,
) -> list[dict]:
    repositories = []
    page = 1

    while True:
        response = await _github_get(
            client,
            f"{GITHUB_API}/user/repos",
            params={
                "visibility": "all",
                "affiliation": "owner,collaborator,organization_member",
                "per_page": 100,
                "page": page,
                "sort": "updated",
            },
        )

        batch = response.json()
        repositories.extend(batch)

        if len(batch) < 100:
            break

        page += 1

    return repositories


async def sync_github_repositories(
    db: Session,
    user_id,
) -> dict:
    account = get_github_account(db, user_id)

    if account is None:
        raise GitHubAPIError("GitHub account is not connected.")

    access_token = await get_valid_github_access_token(
        db, user_id
    )

    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {access_token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    async with httpx.AsyncClient(
        headers=headers,
        timeout=30.0,
        follow_redirects=True,
    ) as client:
        repositories = await _fetch_all_repositories(client)

        semaphore = asyncio.Semaphore(
            MAX_CONCURRENT_REPOSITORIES
        )

        analyzed = await asyncio.gather(
            *[
                _enrich_repository(client, repo, semaphore)
                for repo in repositories
            ]
        )

    existing_records = db.scalars(
        select(GitHubRepository).where(
            GitHubRepository.account_id == account.id
        )
    ).all()

    existing_by_url = {
        item.repository_url: item for item in existing_records
    }

    try:
        for item in analyzed:
            existing = existing_by_url.get(item["repository_url"])

            if existing is None:
                existing = GitHubRepository(
                    account_id=account.id,
                    repository_name=item["repository_name"],
                    repository_url=item["repository_url"],
                )
                db.add(existing)

            existing.repository_name = item["repository_name"]
            existing.repository_url = item["repository_url"]
            existing.description = item["description"]
            existing.technologies = item["technologies"]
            existing.analysis = item["analysis"]
            existing.analyzed_at = datetime.now(timezone.utc)

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "total_repositories": len(repositories),
        "analyzed_repositories": len(analyzed),
        "message": "GitHub repositories synchronized successfully.",
    }


def list_github_repositories(
    db: Session,
    user_id,
) -> list[GitHubRepository]:
    account = get_github_account(db, user_id)

    if account is None:
        raise GitHubAPIError("GitHub account is not connected.")

    return db.scalars(
        select(GitHubRepository)
        .where(GitHubRepository.account_id == account.id)
        .order_by(GitHubRepository.analyzed_at.desc())
    ).all()
