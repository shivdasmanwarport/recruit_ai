import logging
import os
from collections import Counter
from urllib.parse import quote

import requests
from langchain_core.tools import tool
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
logger.debug("Environment variables loaded from .env")

GITHUB_API_BASE = "https://api.github.com"

# Keep the tool result small enough for the model to read in full.
MAX_REPOSITORIES = 10
README_REPOSITORIES = 3
README_MAX_CHARS = 1200


def _fetch_repositories(username: str, headers: dict) -> list[dict]:
    response = requests.get(
        f"{GITHUB_API_BASE}/users/{quote(username, safe='')}/repos",
        headers=headers,
        params={"per_page": 100, "sort": "pushed", "type": "owner"},
        timeout=10,
    )
    response.raise_for_status()

    repos = response.json()

    # Original work first, then most starred; sort is stable so recency breaks ties.
    repos.sort(
        key=lambda r: (
            bool(r.get("fork")),
            -(r.get("stargazers_count") or 0),
        )
    )

    return repos


def _fetch_readme(username: str, repo: str, headers: dict) -> str | None:
    response = requests.get(
        f"{GITHUB_API_BASE}/repos/{quote(username, safe='')}/{quote(repo, safe='')}/readme",
        headers={**headers, "Accept": "application/vnd.github.raw+json"},
        timeout=10,
    )

    if response.status_code != 200:
        return None

    return response.text.strip()[:README_MAX_CHARS] or None


def _summarize_repository(repo: dict) -> dict:
    return {
        "name": repo.get("name"),
        "description": repo.get("description"),
        "language": repo.get("language"),
        "stars": repo.get("stargazers_count", 0),
        "forks": repo.get("forks_count", 0),
        "topics": repo.get("topics", []),
        "is_fork": bool(repo.get("fork")),
        "last_pushed": (repo.get("pushed_at") or "")[:10],
        "url": repo.get("html_url"),
    }


@tool
def get_github_user(username: str) -> dict:
    """
    Retrieve public GitHub information for a candidate: profile details
    plus their repositories (description, language, stars, topics, last
    activity, and README excerpts for the top original projects).
    Use this when the recruiter asks about GitHub profile, repositories,
    projects, followers, or public GitHub presence.
    """

    logger.info("[get_github_user] Step 1: Starting lookup for username: %s", username)

    headers = {
        "Accept": "application/vnd.github+json"
    }
    logger.info("[get_github_user] Step 2: Base request headers set")

    github_token = os.getenv("GITHUB_TOKEN")

    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"
        logger.info("[get_github_user] Step 3: GITHUB_TOKEN found, using authenticated request")
    else:
        logger.info("[get_github_user] Step 3: GITHUB_TOKEN not set, using unauthenticated request")

    url = f"{GITHUB_API_BASE}/users/{quote(username, safe='')}"
    logger.info("[get_github_user] Step 4: Requesting %s", url)

    response = requests.get(
        url,
        headers=headers,
        timeout=10,
    )
    logger.info("[get_github_user] Step 5: Response status: %s", response.status_code)

    if response.status_code == 404:
        logger.warning("[get_github_user] Step 6: User not found on GitHub: %s", username)
        raise ValueError(f"GitHub user not found: {username}")

    if response.status_code == 403:
        logger.warning("[get_github_user] Step 6: Forbidden, likely rate limited")
        raise ValueError(
            "GitHub API rate limit exceeded. "
            "Configure GITHUB_TOKEN in the environment."
        )

    response.raise_for_status()
    logger.info("[get_github_user] Step 6: Response OK, parsing JSON")

    data = response.json()
    logger.info("[get_github_user] Step 7: Parsed profile for login: %s", data.get("login"))

    logger.info("[get_github_user] Step 8: Fetching repositories")

    repositories = []
    languages = {}
    repositories_error = None

    try:
        repos = _fetch_repositories(username, headers)

        originals = [r for r in repos if not r.get("fork")]
        languages = dict(
            Counter(r["language"] for r in originals if r.get("language")).most_common(8)
        )

        repositories = [_summarize_repository(r) for r in repos[:MAX_REPOSITORIES]]

        # Keep trying until enough READMEs are found; many repos have none.
        found = 0
        for repo in repositories:
            if found >= README_REPOSITORIES:
                break
            if repo["is_fork"]:
                continue

            repo["readme_excerpt"] = _fetch_readme(username, repo["name"], headers)
            found += bool(repo["readme_excerpt"])

    except requests.RequestException as e:
        logger.warning("[get_github_user] Could not fetch repositories: %s", e)
        repositories_error = (
            "Repository details could not be retrieved "
            "(possibly rate limited; configure GITHUB_TOKEN)."
        )

    logger.info("[get_github_user] Step 9: Returning profile with %d repositories", len(repositories))
    return {
        "username": data.get("login"),
        "name": data.get("name"),
        "bio": data.get("bio"),
        "company": data.get("company"),
        "location": data.get("location"),
        "public_repositories": data.get("public_repos", 0),
        "followers": data.get("followers", 0),
        "following": data.get("following", 0),
        "profile_url": data.get("html_url"),
        "top_languages": languages,
        "repositories": repositories,
        "repositories_error": repositories_error,
    }