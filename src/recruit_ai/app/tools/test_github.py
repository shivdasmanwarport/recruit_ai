from app.tools.github import get_github_user


if __name__ == "__main__":
    username = input("GitHub username: ")

    profile = get_github_user(username)

    print("\nGitHub Profile")
    print("=" * 50)

    for key, value in profile.items():
        print(f"{key}: {value}")