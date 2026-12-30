
# RiskLens — Security Design

## 1. Overview

This document describes the security controls implemented in RiskLens during Phase 11 — Security & Access Control.

RiskLens is a local batch-based fraud investigation system intended to help analysts prioritize customer accounts for human review.

The implemented security controls provide basic protection for the development and assessment environment. They do not represent a production-ready security architecture.

## 2. Authentication

### 2.1 Analyst Account

RiskLens uses a simple single-analyst authentication model.

The analyst credentials are configured through environment variables:

- `RISK_LENS_ANALYST_USERNAME`
- `RISK_LENS_ANALYST_PASSWORD_HASH`

The application does not store the analyst's plaintext password.

### 2.2 Password Hashing

Passwords are hashed using PBKDF2-HMAC-SHA256.

Configuration:

- Algorithm: PBKDF2-HMAC-SHA256
- Iterations: 600,000
- Salt length: 16 bytes
- Salt: Cryptographically random for each generated password hash
- Comparison: Constant-time comparison using `hmac.compare_digest`

The stored hash contains the algorithm identifier, iteration count, salt, and derived password hash.

Password verification is performed without storing or comparing plaintext passwords.

## 3. Session Management

RiskLens uses Starlette SessionMiddleware to manage authenticated analyst sessions.

Session configuration:

- Cookie name: `risklens_session`
- Maximum session age: 3,600 seconds by default
- HttpOnly: Enabled
- SameSite: Lax
- Secure: Configurable through `RISK_LENS_COOKIE_SECURE`

The session cookie is cryptographically signed to protect its integrity.

The cookie is signed, not encrypted. Therefore, sensitive information must not be stored in the session payload.

The application stores the analyst username and CSRF token in the session.

## 4. CSRF Protection

RiskLens implements Cross-Site Request Forgery (CSRF) protection for state-changing POST actions, including logout and investigation review submission.

The application:

1. Generates a cryptographically random CSRF token.
2. Stores the token in the authenticated session.
3. Provides the token to the frontend through a template meta tag.
4. Sends the token through the `X-CSRF-Token` request header.
5. Validates the submitted token against the session token.

Invalid or missing CSRF tokens are rejected with HTTP 403. Login is the unauthenticated entry point; authenticated state-changing actions use the session CSRF token.

SameSite=Lax provides an additional browser-level protection but is not treated as a replacement for CSRF token validation.

## 5. Access Control

### 5.1 Protected Web Pages

The following pages require analyst authentication:

- `GET /dashboard`
- `GET /customers/{customer_id}`

Unauthenticated browser requests are redirected to `/login`.

### 5.2 Protected API Endpoints

The following API endpoint groups require analyst authentication:

- Customer list and customer detail
- Customer risk details
- Review queue
- Investigation review submission
- Method comparison
- Data quality report

Unauthenticated API requests receive HTTP 401.

Investigation review submission additionally requires a valid CSRF token.

### 5.3 Public Endpoints

The following endpoints remain accessible without analyst authentication:

- `GET /`
- `GET /health`
- `GET /api/health`
- `GET /login`
- Login submission
- Static frontend assets

These endpoints are intentionally public to support application availability, authentication, and frontend rendering.

## 6. API Input Validation

RiskLens uses Pydantic validation for API request data.

Investigation review validation includes:

- Outcome restricted to `confirmed_fraud`, `confirmed_legitimate`, or `inconclusive`.
- Analyst note limited to 1,000 characters.
- Leading and trailing whitespace is removed.
- Empty or whitespace-only notes are normalized to `None`.

Existing query parameter validation is preserved, including pagination constraints and `top_n >= 1`.

Invalid request data is rejected with HTTP 422.

## 7. Error Handling

RiskLens implements centralized handling for unexpected internal errors and request validation errors.

### 7.1 Unexpected Internal Errors

Unexpected exceptions:

- Are logged internally with request method and URL path.
- Return HTTP 500.
- Use a generic response message.
- Do not expose exception details or stack traces in the API response.

### 7.2 Request Validation Errors

HTTP 422 responses retain useful validation information:

- Error type
- Field location
- Validation message

Raw submitted input and internal validation context are omitted from the response.

## 8. Configuration and Secret Management

Application configuration is loaded from environment variables using `python-dotenv`.

The local `.env` file contains environment-specific configuration and secrets.

The `.env.example` file provides a template for developers and must contain placeholders rather than actual secrets.

Git ignore rules are configured to:

- Exclude `.env`.
- Exclude other `.env.*` files by default.
- Allow `.env.example` to be included in version control.

Important configuration variables:

| Variable | Purpose |
|---|---|
| `RISK_LENS_ENV` | Application environment |
| `RISK_LENS_SECRET_KEY` | Session cookie signing key |
| `RISK_LENS_ANALYST_USERNAME` | Analyst username |
| `RISK_LENS_ANALYST_PASSWORD_HASH` | Analyst password hash |
| `RISK_LENS_SESSION_MAX_AGE` | Session lifetime in seconds |
| `RISK_LENS_COOKIE_SECURE` | Enables Secure cookie attribute |
| `DATABASE_URL` | Database connection configuration |

The session signing key and analyst password hash serve different purposes and must be generated independently.

## 9. Security Limitations

The implemented controls are intended for a local assessment environment.

Known limitations include:

- Only a single analyst account is supported.
- No multi-role authorization or role hierarchy is implemented.
- No multi-factor authentication is implemented.
- No login rate limiting or account lockout mechanism is implemented.
- No dedicated security audit trail for authentication events is implemented.
- Session cookies are signed but not encrypted.
- HTTPS and Secure cookie configuration depend on deployment infrastructure.
- No production-grade encryption at rest is implemented.
- Synthetic dataset records are used and must not be treated as real customer data.

## 10. Production Security Recommendations

Before production deployment, the following improvements should be considered:

1. Use a stronger authentication and authorization architecture.
2. Implement multi-factor authentication where appropriate.
3. Add login rate limiting and account lockout protection.
4. Introduce security audit logging and monitoring.
5. Enforce HTTPS and Secure cookie settings.
6. Protect database and dataset files through appropriate operating-system permissions.
7. Evaluate encryption at rest and backup protection.
8. Add security testing and deployment hardening.
9. Establish session revocation and credential rotation procedures.

These recommendations are future improvements and are not claimed as implemented features.

## 11. Security Design Summary

Phase 11 introduces basic analyst authentication, session management, CSRF protection, access control for investigation features, API input validation, safe error responses, and environment-based secret management.

These controls reduce common application-level security risks within the project's intended scope.

Risk scores remain decision-support indicators for human investigation and must not be interpreted as proof of fraud.


## 12. Verification Evidence

Security-related tests cover password hashing/verification, authentication dependencies, session middleware, CSRF validation, protected API routes, review schema validation, and safe error handling.

The focused Phase 11 security suite reported 70 passed after test fixtures were updated to include the session middleware where required.

The final full regression run after Phase 12 reported **300 passed, 0 failed, 0 skipped**, with one non-blocking Starlette TestClient/AnyIO deprecation warning. The warning concerns the `anyio.abc.BlockingPortal` alias and did not cause test failures.

The controls described here are implementation evidence for the assessment prototype. They do not replace an independent security audit or production threat model.
