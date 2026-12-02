import logging

import requests

from langchain_core.tools import tool

logger = logging.getLogger(__name__)


LEETCODE_API_URL = "https://leetcode.com/graphql"


@tool
def get_leetcode_user(username: str) -> dict:
    """
    Retrieve public LeetCode profile information for a candidate.

    Use this when the recruiter asks about:
    - LeetCode profile
    - problems solved
    - contest rating
    - ranking
    - programming activity
    """

    query = """
    query userProfile($username: String!) {
        matchedUser(username: $username) {
            username
            profile {
                realName
                aboutMe
                ranking
                reputation
            }
            submitStats {
                acSubmissionNum {
                    difficulty
                    count
                }
            }
        }
    }
    """

    logger.info("Fetching LeetCode profile for %s", username)

    response = requests.post(
        LEETCODE_API_URL,
        json={
            "query": query,
            "variables": {
                "username": username,
            },
        },
        timeout=10,
    )

    response.raise_for_status()

    data = response.json()

    user = data.get("data", {}).get("matchedUser")

    if not user:
        logger.warning("LeetCode user not found: %s", username)
        raise ValueError(
            f"LeetCode user not found: {username}"
        )

    profile = user.get("profile") or {}

    submissions = (
        user.get("submitStats", {})
        .get("acSubmissionNum", [])
    )

    solved = {}

    for item in submissions:
        difficulty = item.get("difficulty")
        count = item.get("count", 0)

        if difficulty:
            solved[difficulty.lower()] = count

    logger.info("LeetCode profile fetched for %s", username)

    return {
        "username": user.get("username"),
        "real_name": profile.get("realName"),
        "ranking": profile.get("ranking"),
        "reputation": profile.get("reputation"),
        "problems_solved": solved,
        "profile_url": (
            f"https://leetcode.com/u/{username}/"
        ),
    }