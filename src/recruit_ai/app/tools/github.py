import requests
from langchain_core.tools import tool


GITHUB_API_BASE = "https://api.github.com"


@tool
def get_github_user(username: str) -> dict:
    """
    Retrieve public GitHub profile information for a candidate.
    Use this when the recruiter asks about GitHub profile,
    repositories, followers, or public GitHub presence.
    """

    url = f"{GITHUB_API_BASE}/users/{username}"

    response = requests.get(
        url,
        timeout=10,
    )

    if response.status_code == 404:
        raise ValueError(
            f"GitHub user not found: {username}"
        )

    response.raise_for_status()

    data = response.json()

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
    }