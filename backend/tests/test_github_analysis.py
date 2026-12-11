
import asyncio
import base64
import json

import pytest

from app.services import github_repository_service as github


# --------------------------------------------------
# Fake GitHub HTTP responses
# --------------------------------------------------

class FakeResponse:
    def __init__(self, status_code, data=None, headers=None):
        self.status_code = status_code
        self._data = data or {}
        self.headers = headers or {}

    def json(self):
        return self._data


class FakeClient:
    def __init__(self, response):
        self.response = response

    async def get(self, url, params=None):
        return self.response


# --------------------------------------------------
# GitHub content decoding
# --------------------------------------------------

def test_decode_base64_github_content():
    original = "Python, FastAPI, LangChain"
    encoded = base64.b64encode(original.encode()).decode()

    result = github._decode_github_content({
        "content": encoded,
        "encoding": "base64",
    })

    assert result == original


def test_decode_plain_github_content():
    result = github._decode_github_content({
        "content": "Simple README",
        "encoding": "utf-8",
    })

    assert result == "Simple README"


def test_decode_empty_github_content():
    assert github._decode_github_content(None) == ""
    assert github._decode_github_content({}) == ""


# --------------------------------------------------
# Dependency extraction
# --------------------------------------------------

def test_extract_package_json_dependencies():
    content = json.dumps({
        "dependencies": {
            "react": "^18.0.0",
            "fastapi": "^0.1.0",
        },
        "devDependencies": {
            "pytest": "^8.0.0",
        },
    })

    result = github._extract_dependency_names(
        "package.json",
        content,
    )

    assert set(result) == {"react", "fastapi", "pytest"}


def test_extract_pyproject_dependencies():
    content = """
[project]
dependencies = [
    "fastapi>=0.100",
    "langchain",
    "pandas>=2.0"
]
"""

    result = github._extract_dependency_names(
        "pyproject.toml",
        content,
    )

    assert set(result) == {"fastapi", "langchain", "pandas"}


def test_extract_requirements_txt_dependencies():
    content = """
fastapi==0.115
langchain>=0.2
pandas
# comment
numpy>=1.0
"""

    result = github._extract_dependency_names(
        "requirements.txt",
        content,
    )

    assert set(result) == {
        "fastapi",
        "langchain",
        "pandas",
        "numpy",
    }


def test_extract_cargo_toml_dependencies():
    content = """
[dependencies]
serde = "1.0"
tokio = "1.0"

[dev-dependencies]
mockall = "0.12"
"""

    result = github._extract_dependency_names(
        "Cargo.toml",
        content,
    )

    assert set(result) == {"serde", "tokio", "mockall"}


def test_extract_invalid_manifest_returns_empty_list():
    result = github._extract_dependency_names(
        "package.json",
        "{ invalid json",
    )

    assert result == []


# --------------------------------------------------
# Manifest and ignored-path filtering
# --------------------------------------------------

def test_manifest_match_nested_requirements_file():
    assert github._manifest_match(
        "backend/requirements-dev.txt"
    )


def test_manifest_match_package_json():
    assert github._manifest_match(
        "frontend/package.json"
    )


def test_non_manifest_file_is_rejected():
    assert not github._manifest_match(
        "backend/main.py"
    )


def test_ignored_node_modules_path():
    assert github._ignored_path(
        "frontend/node_modules/react/package.json"
    )


def test_ignored_virtual_environment_path():
    assert github._ignored_path(
        "backend/.venv/lib/package.json"
    )


def test_normal_project_path_is_not_ignored():
    assert not github._ignored_path(
        "backend/requirements.txt"
    )


# --------------------------------------------------
# Repository technology analysis
# --------------------------------------------------

def test_analyze_repository_detects_languages_and_dependencies():
    repo = {
        "full_name": "developer/ai-project",
        "private": False,
        "fork": False,
        "archived": False,
        "stargazers_count": 5,
        "default_branch": "main",
        "updated_at": "2026-12-01T00:00:00Z",
        "topics": ["ai", "python"],
    }

    technologies, analysis = github._analyze_repository(
        repo=repo,
        languages={
            "Python": 10000,
            "Dockerfile": 100,
        },
        readme="",
        dependencies=["fastapi", "langchain", "pandas"],
        manifest_names=["requirements.txt"],
    )

    assert "Python" in technologies
    assert "FastAPI" in technologies
    assert "LangChain" in technologies
    assert "Pandas" in technologies

    assert "Dockerfile" not in technologies

    categories = analysis["technology_categories"]

    assert "Python" in categories["programming_languages"]
    assert "FastAPI" in categories["frameworks"]
    assert "LangChain" in categories["libraries"]


def test_dependency_evidence_has_high_confidence():
    repo = {
        "full_name": "developer/test",
        "default_branch": "main",
    }

    technologies, analysis = github._analyze_repository(
        repo=repo,
        languages={"Python": 1000},
        readme="",
        dependencies=["fastapi"],
        manifest_names=["requirements.txt"],
    )

    evidence = analysis["technology_evidence"]

    assert "FastAPI" in technologies
    assert evidence["FastAPI"]["confidence"] == "high"
    assert "Dependency manifest" in evidence["FastAPI"]["sources"]


def test_readme_only_evidence_has_low_confidence():
    repo = {
        "full_name": "developer/readme-project",
        "default_branch": "main",
    }

    technologies, analysis = github._analyze_repository(
        repo=repo,
        languages={},
        readme="This project uses RAG and Generative AI.",
        dependencies=[],
        manifest_names=[],
    )

    evidence = analysis["technology_evidence"]

    assert "RAG" in technologies
    assert evidence["RAG"]["confidence"] == "low"
    assert "README mention" in evidence["RAG"]["sources"]


def test_dependency_evidence_overrides_readme_low_confidence():
    repo = {
        "full_name": "developer/project",
        "default_branch": "main",
    }

    _, analysis = github._analyze_repository(
        repo=repo,
        languages={"Python": 100},
        readme="This project uses FastAPI.",
        dependencies=["fastapi"],
        manifest_names=["requirements.txt"],
    )

    evidence = analysis["technology_evidence"]

    assert evidence["FastAPI"]["confidence"] == "high"
    assert "Dependency manifest" in evidence["FastAPI"]["sources"]
    assert "README mention" in evidence["FastAPI"]["sources"]


def test_fork_uses_parent_as_project_identity():
    repo = {
        "full_name": "developer/forked-project",
        "fork": True,
        "parent": {
            "full_name": "original-owner/original-project",
        },
        "default_branch": "main",
    }

    _, analysis = github._analyze_repository(
        repo=repo,
        languages={},
        readme="",
        dependencies=[],
        manifest_names=[],
    )

    assert (
        analysis["repository"]["project_identity"]
        == "original-owner/original-project"
    )


def test_readme_excerpt_is_limited():
    repo = {
        "full_name": "developer/large-readme",
        "default_branch": "main",
    }

    long_readme = "A" * 3000

    _, analysis = github._analyze_repository(
        repo=repo,
        languages={},
        readme=long_readme,
        dependencies=[],
        manifest_names=[],
    )

    assert len(analysis["readme_excerpt"]) == github.MAX_README_LENGTH


# --------------------------------------------------
# GitHub API error handling
# --------------------------------------------------

def test_optional_github_404_returns_none():
    client = FakeClient(FakeResponse(404))

    result = asyncio.run(
        github._github_get(
            client,
            "https://api.github.com/repos/test/missing",
            optional=True,
        )
    )

    assert result is None


def test_github_401_raises_authorization_error():
    client = FakeClient(FakeResponse(401))

    with pytest.raises(
        github.GitHubAPIError,
        match="authorization failed",
    ):
        asyncio.run(
            github._github_get(
                client,
                "https://api.github.com/user/repos",
            )
        )


def test_github_429_raises_rate_limit_error():
    client = FakeClient(FakeResponse(429))

    with pytest.raises(
        github.GitHubAPIError,
        match="rate limit",
    ):
        asyncio.run(
            github._github_get(
                client,
                "https://api.github.com/user/repos",
            )
        )


def test_github_403_rate_limit_raises_error():
    client = FakeClient(
        FakeResponse(
            403,
            headers={"X-RateLimit-Remaining": "0"},
        )
    )

    with pytest.raises(
        github.GitHubAPIError,
        match="rate limit",
    ):
        asyncio.run(
            github._github_get(
                client,
                "https://api.github.com/user/repos",
            )
        )


def test_github_500_raises_api_error():
    client = FakeClient(FakeResponse(500))

    with pytest.raises(
        github.GitHubAPIError,
        match="status 500",
    ):
        asyncio.run(
            github._github_get(
                client,
                "https://api.github.com/user/repos",
            )
        )


def test_github_200_returns_response():
    response = FakeResponse(
        200,
        data={"login": "developer"},
    )
    client = FakeClient(response)

    result = asyncio.run(
        github._github_get(
            client,
            "https://api.github.com/user",
        )
    )

    assert result.json()["login"] == "developer"
