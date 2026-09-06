from recruit_ai.app.tools.leetcode import get_leetcode_user


if __name__ == "__main__":

    result = get_leetcode_user.invoke(
        {
            "username": "vOUOYwhgLG"
        }
    )

    print("\nLeetCode Result")
    print("=" * 60)

    for key, value in result.items():
        print(f"{key}: {value}")