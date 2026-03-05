"""Configuration for MatrixOrigin Intelligence API testing."""

# MatrixOrigin Auth API
# Derived from frontend JS: auth.moi. + hostname (without www.)
MOI_AUTH_BASE_URL = "https://auth.moi.matrixorigin.cn"

# Endpoints
ENDPOINTS = {
    "login": f"{MOI_AUTH_BASE_URL}/login",
    "signup": f"{MOI_AUTH_BASE_URL}/trial/signup",
    "resend": f"{MOI_AUTH_BASE_URL}/resend",
    "verification_code_image": f"{MOI_AUTH_BASE_URL}/verification_code_image",
    "verification_code_v2": f"{MOI_AUTH_BASE_URL}/verification_code_v2",
    "account_describe": f"{MOI_AUTH_BASE_URL}/account/describe",
}

# Mail.tm free temp email API
MAIL_TM_API_BASE = "https://api.mail.tm"

# Request defaults
REQUEST_TIMEOUT = 15
DEFAULT_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
}
