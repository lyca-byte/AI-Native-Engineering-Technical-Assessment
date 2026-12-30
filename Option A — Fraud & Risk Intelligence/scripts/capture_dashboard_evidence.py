
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import hash_password
from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parent.parent

EVIDENCE_DIR = (
    PROJECT_ROOT
    / "reports"
    / "execution_evidence"
    / "09_dashboard"
)

EVIDENCE_FILE = EVIDENCE_DIR / "dashboard_page_smoke_test.txt"


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    original_username = settings.ANALYST_USERNAME
    original_password_hash = settings.ANALYST_PASSWORD_HASH

    results = []

    def record_check(name, passed, detail=""):
        status = "PASS" if passed else "FAIL"
        results.append((name, passed, detail))
        print(f"[{status}] {name}")

        if detail:
            print(f"       {detail}")

    try:
        # Configure temporary credentials for this test process.
        settings.ANALYST_USERNAME = "dashboard_test_analyst"
        settings.ANALYST_PASSWORD_HASH = hash_password(
            "Dashboard-Test-Password123!"
        )

        with TestClient(app, follow_redirects=False) as client:

            # 1. Dashboard must reject unauthenticated access.
            response = client.get("/dashboard")

            record_check(
                "Unauthenticated dashboard access is redirected",
                response.status_code == 303
                and response.headers.get("location") == "/login",
                f"HTTP {response.status_code}",
            )

            # 2. Open login page and obtain CSRF token.
            login_page = client.get("/login")

            csrf_match = re.search(
                r'name="csrf_token"\s+value="([^"]+)"',
                login_page.text,
            )

            record_check(
                "Login page is available and contains CSRF token",
                login_page.status_code == 200
                and csrf_match is not None,
                f"HTTP {login_page.status_code}",
            )

            if csrf_match is None:
                raise RuntimeError(
                    "Cannot continue: login CSRF token was not found."
                )

            csrf_token = csrf_match.group(1)

            # 3. Login using temporary credentials.
            login_response = client.post(
                "/login",
                data={
                    "username": "dashboard_test_analyst",
                    "password": "Dashboard-Test-Password123!",
                    "csrf_token": csrf_token,
                },
            )

            record_check(
                "Analyst login establishes session",
                login_response.status_code == 303
                and login_response.headers.get("location") == "/dashboard",
                f"HTTP {login_response.status_code}",
            )

            # 4. Authenticated dashboard page.
            dashboard_response = client.get("/dashboard")

            record_check(
                "Authenticated dashboard page loads",
                dashboard_response.status_code == 200
                and "text/html" in dashboard_response.headers.get(
                    "content-type", ""
                ),
                f"HTTP {dashboard_response.status_code}",
            )

            record_check(
                "Dashboard response disables caching",
                dashboard_response.headers.get("cache-control") == "no-store",
                dashboard_response.headers.get("cache-control", "Missing"),
            )

            # 5. Customer detail page.
            detail_response = client.get("/customers/CUST0001")

            record_check(
                "Authenticated customer detail page loads",
                detail_response.status_code == 200
                and "text/html" in detail_response.headers.get(
                    "content-type", ""
                ),
                f"HTTP {detail_response.status_code}",
            )

            # 6. Dashboard JavaScript.
            dashboard_js = client.get("/static/js/dashboard.js")

            record_check(
                "Dashboard JavaScript is served",
                dashboard_js.status_code == 200
                and "initializeDashboard" in dashboard_js.text,
                f"HTTP {dashboard_js.status_code}",
            )

            # 7. Customer detail JavaScript.
            detail_js = client.get("/static/js/customer-detail.js")

            record_check(
                "Customer detail JavaScript is served",
                detail_js.status_code == 200
                and "submitInvestigationReview" in detail_js.text,
                f"HTTP {detail_js.status_code}",
            )

            # 8. Dashboard CSS.
            dashboard_css = client.get("/static/css/dashboard.css")

            record_check(
                "Dashboard stylesheet is served",
                dashboard_css.status_code == 200
                and len(dashboard_css.text) > 0,
                f"HTTP {dashboard_css.status_code}",
            )

    finally:
        # Restore original settings after the checks.
        settings.ANALYST_USERNAME = original_username
        settings.ANALYST_PASSWORD_HASH = original_password_hash

    passed_count = sum(1 for _, passed, _ in results if passed)
    failed_count = len(results) - passed_count

    lines = [
        "RISKLENS DASHBOARD EXECUTION EVIDENCE",
        "=" * 60,
        f"Executed at (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"Total checks: {len(results)}",
        f"Passed: {passed_count}",
        f"Failed: {failed_count}",
        "",
        "CHECK RESULTS",
        "=" * 60,
    ]

    for name, passed, detail in results:
        status = "PASS" if passed else "FAIL"
        lines.append(f"[{status}] {name}")

        if detail:
            lines.append(f"    {detail}")

    EVIDENCE_FILE.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print(f"Evidence saved: {EVIDENCE_FILE}")
    print(f"Passed: {passed_count}/{len(results)}")
    print(f"Failed: {failed_count}")

    if failed_count:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
