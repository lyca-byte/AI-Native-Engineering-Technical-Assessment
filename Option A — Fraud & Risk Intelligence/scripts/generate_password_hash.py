
import getpass

from app.core.security import hash_password


def main():
    print("RiskLens - Analyst Password Hash Generator")
    print("-------------------------------------------")

    password = getpass.getpass("Enter analyst password: ")
    confirmation = getpass.getpass("Confirm analyst password: ")

    if not password:
        print("Error: Password must not be empty.")
        return

    if password != confirmation:
        print("Error: Passwords do not match.")
        return

    password_hash = hash_password(password)

    print("\nPassword hash generated successfully:")
    print(password_hash)
    print("\nStore this hash in your local .env file.")
    print("Do not share or commit your .env file.")


if __name__ == "__main__":
    main()
