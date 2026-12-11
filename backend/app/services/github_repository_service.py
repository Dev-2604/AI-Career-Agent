
import asyncio
import base64
import json
import re
import tomllib
from datetime import datetime, timezone
from urllib.parse import quote
from typing import Any
from xml.etree import ElementTree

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
MAX_MANIFESTS_PER_REPOSITORY = 12
MAX_README_LENGTH = 1500

IGNORED_PATH_PARTS = {
    "node_modules", "vendor", ".venv", "venv", "__pycache__",
    "dist", "build", ".next", "coverage", ".git",
}

LANGUAGE_ALLOWLIST = {
    "Python", "JavaScript", "TypeScript", "Java", "C", "C++", "C#",
    "Go", "Rust", "Ruby", "PHP", "Kotlin", "Swift", "Dart",
    "HTML", "CSS", "SCSS", "Shell", "PowerShell", "SQL",
    "R", "Julia", "Scala", "Elixir", "Erlang", "Haskell",
    "Lua", "Perl", "Objective-C", "MATLAB", "Jupyter Notebook",
}

MANIFEST_NAMES = {
    "pyproject.toml", "package.json", "pubspec.yaml", "cargo.toml",
    "go.mod", "gemfile", "pom.xml", "build.gradle",
    "build.gradle.kts", "composer.json", "pipfile",
    "pipfile.lock", "environment.yml", "environment.yaml",
    "mix.exs", "dockerfile",
}

PACKAGE_ALIASES = {
    "fastapi": ("FastAPI", "frameworks"),
    "flask": ("Flask", "frameworks"),
    "django": ("Django", "frameworks"),
    "langchain": ("LangChain", "libraries"),
    "langchain-community": ("LangChain", "libraries"),
    "langgraph": ("LangGraph", "libraries"),
    "llama-index": ("LlamaIndex", "libraries"),
    "openai": ("OpenAI", "libraries"),
    "anthropic": ("Anthropic", "libraries"),
    "transformers": ("Hugging Face Transformers", "libraries"),
    "torch": ("PyTorch", "libraries"),
    "pytorch": ("PyTorch", "libraries"),
    "tensorflow": ("TensorFlow", "libraries"),
    "scikit-learn": ("Scikit-learn", "libraries"),
    "sklearn": ("Scikit-learn", "libraries"),
    "pandas": ("Pandas", "libraries"),
    "numpy": ("NumPy", "libraries"),
    "opencv-python": ("OpenCV", "libraries"),
    "opencv-python-headless": ("OpenCV", "libraries"),
    "mediapipe": ("MediaPipe", "libraries"),
    "streamlit": ("Streamlit", "frameworks"),
    "gradio": ("Gradio", "frameworks"),
    "chromadb": ("ChromaDB", "databases"),
    "faiss-cpu": ("FAISS", "libraries"),
    "faiss-gpu": ("FAISS", "libraries"),
    "pgvector": ("pgvector", "databases"),
    "psycopg": ("PostgreSQL", "databases"),
    "psycopg2": ("PostgreSQL", "databases"),
    "sqlalchemy": ("SQLAlchemy", "libraries"),
    "alembic": ("Alembic", "developer_tools"),
    "redis": ("Redis", "databases"),
    "celery": ("Celery", "libraries"),
    "react": ("React", "frameworks"),
    "next": ("Next.js", "frameworks"),
    "next.js": ("Next.js", "frameworks"),
    "vue": ("Vue.js", "frameworks"),
    "angular": ("Angular", "frameworks"),
    "express": ("Express.js", "frameworks"),
    "tailwindcss": ("Tailwind CSS", "libraries"),
    "flutter": ("Flutter", "frameworks"),
    "firebase": ("Firebase", "cloud_platforms"),
    "supabase": ("Supabase", "cloud_platforms"),
    "pydantic": ("Pydantic", "libraries"),
    "httpx": ("HTTPX", "libraries"),
    "pytest": ("Pytest", "developer_tools"),
    "docker": ("Docker", "developer_tools"),
    "boto3": ("AWS SDK (boto3)", "cloud_platforms"),
    "azure-identity": ("Microsoft Azure", "cloud_platforms"),
    "pymongo": ("MongoDB", "databases"),
    "motor": ("MongoDB", "databases"),
    "mysql-connector-python": ("MySQL", "databases"),
}

README_ALIASES = {
    "RAG": ["retrieval augmented generation", "rag"],
    "LLM": ["large language model", "llm"],
    "Generative AI": ["generative ai", "genai"],
    "Agentic AI": ["agentic ai", "ai agent"],
    "Kubernetes": ["kubernetes"],
    "AWS": ["amazon web services", "aws"],
    "Azure": ["microsoft azure", "azure"],
    "GitHub Actions": ["github actions"],
    "MongoDB": ["mongodb"],
    "MySQL": ["mysql"],
    "PostgreSQL": ["postgresql"],
    "FastAPI": ["fastapi"],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "OpenCV": ["opencv"],
    "MediaPipe": ["mediapipe"],
    "React": ["react"],
    "Next.js": ["next.js"],
    "Flutter": ["flutter"],
    "Docker": ["docker"],
}

README_CATEGORIES = {
    "RAG": "ai_concepts",
    "LLM": "ai_concepts",
    "Generative AI": "ai_concepts",
    "Agentic AI": "ai_concepts",
    "Kubernetes": "developer_tools",
    "AWS": "cloud_platforms",
    "Azure": "cloud_platforms",
    "GitHub Actions": "developer_tools",
    "MongoDB": "databases",
    "MySQL": "databases",
    "PostgreSQL": "databases",
    "FastAPI": "frameworks",
    "LangChain": "libraries",
    "LangGraph": "libraries",
    "TensorFlow": "libraries",
    "PyTorch": "libraries",
    "OpenCV": "libraries",
    "MediaPipe": "libraries",
    "React": "frameworks",
    "Next.js": "frameworks",
    "Flutter": "frameworks",
    "Docker": "developer_tools",
}


class GitHubAPIError(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _github_get(
    client: httpx.AsyncClient,
    url: str,
    params: dict | None = None,
    optional: bool = False,
):
    response = await client.get(url, params=params)

    if optional and response.status_code == 404:
        return None

    if response.status_code == 401:
        raise GitHubAPIError(
            "GitHub authorization failed. Reconnect your GitHub account."
        )

    if response.status_code in (403, 429):
        remaining = response.headers.get("X-RateLimit-Remaining")
        if remaining == "0" or response.status_code == 429:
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
    if data.get("encoding") == "base64" and content:
        try:
            return base64.b64decode(content).decode(
                "utf-8", errors="replace"
            )
        except Exception:
            return ""

    return content or ""


def _normalize_dependency(name: str) -> str:
    return name.lower().replace("_", "-").strip()


def _parse_xml_dependencies(content: str) -> set[str]:
    names = set()
    try:
        root = ElementTree.fromstring(content)
        for element in root.iter():
            if element.tag.endswith("PackageReference"):
                name = element.attrib.get("Include") or element.attrib.get("Update")
                if name:
                    names.add(name)
            elif element.tag.endswith("artifactId") and element.text:
                names.add(element.text.strip())
    except ElementTree.ParseError:
        pass
    return names


def _extract_dependency_names(filename: str, content: str) -> list[str]:
    filename = filename.lower().split("/")[-1]
    names: set[str] = set()

    try:
        if filename == "package.json":
            data = json.loads(content)
            for section in ("dependencies", "devDependencies"):
                names.update(data.get(section, {}).keys())

        elif filename in {"pyproject.toml", "pipfile", "pipfile.lock"}:
            data = tomllib.loads(content)
            project = data.get("project", {})
            for dependency in project.get("dependencies", []):
                match = re.match(r"\s*([A-Za-z0-9_.-]+)", dependency)
                if match:
                    names.add(match.group(1))

            poetry = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
            names.update(poetry.keys())

            for section in ("packages", "dev-packages"):
                names.update(data.get(section, {}).keys())

        elif filename == "composer.json":
            data = json.loads(content)
            names.update(data.get("require", {}).keys())
            names.update(data.get("require-dev", {}).keys())

        elif filename.startswith("requirements") and filename.endswith(".txt"):
            for line in content.splitlines():
                line = line.split("#", 1)[0].strip()
                match = re.match(r"([A-Za-z0-9_.-]+)", line)
                if match:
                    names.add(match.group(1))

        elif filename == "pubspec.yaml":
            in_dependencies = False
            for line in content.splitlines():
                if re.match(r"^(dependencies|dev_dependencies):", line):
                    in_dependencies = True
                    continue
                if in_dependencies:
                    match = re.match(r"^\s{2}([A-Za-z0-9_-]+):", line)
                    if match:
                        names.add(match.group(1))
                    elif line and not line.startswith((" ", "\t", "#")):
                        in_dependencies = False

        elif filename == "go.mod":
            for match in re.finditer(r"^\s*([A-Za-z0-9._/-]+)\s+v[0-9]", content, re.M):
                names.add(match.group(1).split("/")[-1])

        elif filename == "cargo.toml":
            data = tomllib.loads(content)
            for section in ("dependencies", "dev-dependencies", "build-dependencies"):
                names.update(data.get(section, {}).keys())

        elif filename in {"environment.yml", "environment.yaml"}:
            for line in content.splitlines():
                match = re.match(r"^\s*-\s*([A-Za-z0-9_.-]+)", line)
                if match:
                    names.add(match.group(1))

        elif filename == "pom.xml" or filename.endswith((".csproj", ".fsproj")):
            names.update(_parse_xml_dependencies(content))

        elif filename in {"build.gradle", "build.gradle.kts", "gemfile", "mix.exs"}:
            patterns = [
                r"""(?:implementation|api|testImplementation|runtimeOnly)\s*\(?\s*["']([^:"']+)""",
                r"""gem\s+["']([^"']+)""",
                r"""\{:\s*([^,\s]+)\s*,""",
            ]
            for pattern in patterns:
                names.update(re.findall(pattern, content))

    except (ValueError, TypeError, KeyError):
        pass

    return sorted(names, key=str.lower)


def _manifest_match(path: str) -> bool:
    basename = path.rsplit("/", 1)[-1].lower()

    if basename in MANIFEST_NAMES:
        return True
    if basename.startswith("requirements") and basename.endswith(".txt"):
        return True
    if basename.endswith((".csproj", ".fsproj")):
        return True
    return False


def _ignored_path(path: str) -> bool:
    return any(part.lower() in IGNORED_PATH_PARTS for part in path.split("/"))


async def _find_manifests(
    client: httpx.AsyncClient,
    base_url: str,
    default_branch: str,
) -> tuple[list[dict], bool]:
    tree_url = f"{base_url}/git/trees/{quote(default_branch, safe='')}"
    response = await _github_get(
        client, tree_url, params={"recursive": "1"}, optional=True
    )

    if response is not None:
        data = response.json()
        entries = data.get("tree", [])
        matches = [
            item for item in entries
            if item.get("type") == "blob"
            and _manifest_match(item.get("path", ""))
            and not _ignored_path(item.get("path", ""))
        ]
        return matches[:MAX_MANIFESTS_PER_REPOSITORY], bool(data.get("truncated"))

    # Fallback for repositories where the tree endpoint is unavailable.
    root = await _github_get(client, f"{base_url}/contents", optional=True)
    if root is None:
        return [], False

    items = root.json()
    if not isinstance(items, list):
        return [], False

    matches = [
        item for item in items
        if item.get("type") == "file"
        and _manifest_match(item.get("path", item.get("name", "")))
    ]
    return matches[:MAX_MANIFESTS_PER_REPOSITORY], False


def _analyze_repository(
    repo: dict,
    languages: dict[str, int],
    readme: str,
    dependencies: list[str],
    manifest_names: list[str],
) -> tuple[list[str], dict[str, Any]]:
    evidence: dict[str, dict[str, str]] = {}

    def add(name: str, category: str, source: str, confidence: str):
        item = evidence.setdefault(
            name,
            {"category": category, "confidence": confidence, "sources": []},
        )
        if source not in item["sources"]:
            item["sources"].append(source)

        if confidence == "high":
            item["confidence"] = "high"

    # Only recognized programming languages are included.
    for language in languages:
        if language in LANGUAGE_ALLOWLIST:
            add(
                language, "programming_languages",
                "GitHub language statistics", "high"
            )

    for dependency in dependencies:
        mapped = PACKAGE_ALIASES.get(_normalize_dependency(dependency))
        if mapped:
            technology, category = mapped
            add(technology, category, "Dependency manifest", "high")

    readme_lower = readme.lower()
    for technology, keywords in README_ALIASES.items():
        for keyword in keywords:
            pattern = (
                r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])"
            )
            if re.search(pattern, readme_lower):
                add(
                    technology,
                    README_CATEGORIES.get(technology, "libraries"),
                    "README mention",
                    "low",
                )
                break

    categories = {
        "programming_languages": [],
        "frameworks": [],
        "libraries": [],
        "databases": [],
        "developer_tools": [],
        "cloud_platforms": [],
        "ai_concepts": [],
    }

    for technology, item in evidence.items():
        category = item["category"]
        categories.setdefault(category, []).append(technology)

    for values in categories.values():
        values.sort(key=str.lower)

    technologies = sorted(evidence.keys(), key=str.lower)

    parent = repo.get("parent") or repo.get("source") or {}
    canonical_identity = parent.get("full_name") or repo.get("full_name")

    analysis = {
        "analysis_method": "rule_based_v2",
        "repository": {
            "full_name": repo.get("full_name"),
            "project_identity": canonical_identity,
            "private": repo.get("private", False),
            "fork": repo.get("fork", False),
            "fork_parent": parent.get("full_name"),
            "archived": repo.get("archived", False),
            "stars": repo.get("stargazers_count", 0),
            "default_branch": repo.get("default_branch"),
            "updated_at": repo.get("updated_at"),
            "topics": repo.get("topics", []),
        },
        "languages": languages,
        "dependencies": dependencies,
        "manifests_inspected": manifest_names,
        "readme_excerpt": readme[:MAX_README_LENGTH] if readme else None,
        "technology_categories": categories,
        "technology_evidence": {
            name: {
                "category": item["category"],
                "confidence": item["confidence"],
                "sources": sorted(item["sources"]),
            }
            for name, item in sorted(evidence.items())
        },
        "skill_evidence_note": (
            "Repository signals indicate project usage, not independently "
            "verified personal proficiency. README-only matches are low confidence."
        ),
        "analyzed_at": _now().isoformat(),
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

        languages_response, readme_response = await asyncio.gather(
            _github_get(client, f"{base_url}/languages", optional=True),
            _github_get(client, f"{base_url}/readme", optional=True),
        )

        languages = (
            languages_response.json() if languages_response is not None else {}
        )
        readme_data = (
            readme_response.json() if readme_response is not None else None
        )
        readme = _decode_github_content(readme_data)

        manifests, tree_truncated = await _find_manifests(
            client, base_url, repo.get("default_branch") or "main"
        )

        manifest_results = await asyncio.gather(
            *[
                _github_get(client, item["url"], optional=True)
                for item in manifests
            ]
        )

        dependencies: set[str] = set()
        manifest_names = []

        for item, response in zip(manifests, manifest_results):
            if response is None:
                continue

            content = _decode_github_content(response.json())
            if not content:
                continue

            path = item.get("path", item.get("name", ""))
            manifest_names.append(path)
            dependencies.update(_extract_dependency_names(path, content))

        technologies, analysis = _analyze_repository(
            repo=repo,
            languages=languages,
            readme=readme,
            dependencies=sorted(dependencies),
            manifest_names=manifest_names,
        )

        analysis["manifest_tree_truncated"] = tree_truncated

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


async def sync_github_repositories(db: Session, user_id) -> dict:
    account = get_github_account(db, user_id)
    if account is None:
        raise GitHubAPIError("GitHub account is not connected.")

    access_token = await get_valid_github_access_token(db, user_id)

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
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_REPOSITORIES)

        results = await asyncio.gather(
            *[
                _enrich_repository(client, repo, semaphore)
                for repo in repositories
            ],
            return_exceptions=True,
        )

    analyzed = []
    warnings = []

    for repo, result in zip(repositories, results):
        if isinstance(result, Exception):
            # Authorization and rate-limit failures should stop the sync.
            if isinstance(result, GitHubAPIError):
                message = str(result)
                if (
                    "authorization failed" in message.lower()
                    or "rate limit" in message.lower()
                ):
                    raise result

            warnings.append(
                f"{repo.get('full_name', 'Unknown repository')}: "
                "analysis failed; other repositories were still processed."
            )
            continue

        analyzed.append(result)

    if repositories and not analyzed:
        raise GitHubAPIError(
            "All repositories failed analysis. Check GitHub access and try again."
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
            existing.analyzed_at = _now()

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "total_repositories": len(repositories),
        "analyzed_repositories": len(analyzed),
        "failed_repositories": len(warnings),
        "warnings": warnings[:20],
        "message": (
            "GitHub repositories synchronized successfully."
            if not warnings
            else "GitHub synchronization completed with some repository warnings."
        ),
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
