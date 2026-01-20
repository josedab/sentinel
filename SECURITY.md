# Security Policy

## Supported Versions

We release patches for security vulnerabilities in the following versions:

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Reporting a Vulnerability

We take the security of Sentinel seriously. If you have discovered a security vulnerability, we appreciate your help in disclosing it to us responsibly.

### How to Report

**Please do NOT report security vulnerabilities through public GitHub issues.**

Instead, please report them via one of the following methods:

1. **GitHub Security Advisories**: Use [GitHub's private vulnerability reporting](https://github.com/sentinel-ml/sentinel/security/advisories/new) to report the issue directly.

2. **Email**: Send an email to security@sentinel-ml.io (if available) with:
   - A description of the vulnerability
   - Steps to reproduce the issue
   - Potential impact of the vulnerability
   - Any suggested fixes (optional)

### What to Include

When reporting a vulnerability, please include:

- Type of vulnerability (e.g., SQL injection, XSS, authentication bypass)
- Full paths of source file(s) related to the vulnerability
- Location of the affected source code (tag/branch/commit or direct URL)
- Step-by-step instructions to reproduce the issue
- Proof-of-concept or exploit code (if possible)
- Impact assessment of the vulnerability

### Response Timeline

- **Initial Response**: Within 48 hours of receiving your report
- **Status Update**: Within 7 days with our assessment
- **Resolution Target**: Critical vulnerabilities within 30 days

### What to Expect

1. **Acknowledgment**: We will acknowledge receipt of your vulnerability report
2. **Communication**: We will keep you informed of our progress
3. **Credit**: We will credit you in our security advisory (unless you prefer to remain anonymous)
4. **Disclosure**: We will coordinate with you on public disclosure timing

## Security Best Practices

When using Sentinel in production:

### API Security

- Always use HTTPS in production
- Configure `SENTINEL_API_KEY` for authentication
- Use rate limiting to prevent abuse
- Keep the API server behind a reverse proxy

### Configuration

- Never commit secrets to version control
- Use environment variables for sensitive configuration
- Rotate API keys regularly
- Limit database access to the Sentinel service only

### Monitoring

- Enable audit logging for compliance
- Monitor for unusual API access patterns
- Set up alerts for authentication failures
- Regularly review access logs

### Dependencies

- Keep dependencies up to date
- Subscribe to security advisories for dependencies
- Use Dependabot or similar tools for automated updates
- Run `pip-audit` regularly to check for vulnerable packages

## Security Features

Sentinel includes several security features:

- **Input Validation**: All API inputs are validated using Pydantic
- **SQL Injection Prevention**: Parameterized queries for database operations
- **Audit Logging**: Optional logging of all API operations
- **Rate Limiting**: Configurable rate limits for API endpoints
- **Authentication**: API key-based authentication support

## Automated Security Scanning

This repository uses automated security scanning:

- **CodeQL**: Static analysis for security vulnerabilities
- **Dependabot**: Automated dependency updates
- **Bandit**: Python security linter
- **Trivy**: Container and dependency vulnerability scanning
- **TruffleHog**: Secret detection in commits
- **Semgrep**: SAST analysis with security rules

## Security Updates

Security updates are released as patch versions. Subscribe to:

- GitHub Releases for new versions
- Security Advisories for vulnerability announcements

## Acknowledgments

We thank the following individuals for responsibly disclosing vulnerabilities:

*No vulnerabilities have been reported yet.*
