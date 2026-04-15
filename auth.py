"""
GitHub OAuth authentication for Streamlit.
Single-user mode: only ALLOWED_GITHUB_USER can access the app.

Required env vars:
  GITHUB_CLIENT_ID     - from GitHub OAuth App
  GITHUB_CLIENT_SECRET - from GitHub OAuth App
  ALLOWED_GITHUB_USER  - your GitHub username (e.g., "fposse")
  APP_SECRET_KEY       - random string for session encryption
"""
import os
import streamlit as st
import requests
import hashlib
import hmac
import json
from urllib.parse import urlencode

GITHUB_CLIENT_ID = os.environ.get("GITHUB_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.environ.get("GITHUB_CLIENT_SECRET", "")
ALLOWED_GITHUB_USER = os.environ.get("ALLOWED_GITHUB_USER", "")
APP_SECRET_KEY = os.environ.get("APP_SECRET_KEY", "change-me-in-production")

GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"


def _get_redirect_uri():
    """Build redirect URI from the current Streamlit URL."""
    # In Cloud Run, use the service URL
    base_url = os.environ.get("APP_URL", "http://localhost:8080")
    return base_url


def is_auth_configured():
    """Check if GitHub OAuth is configured."""
    return bool(GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET and ALLOWED_GITHUB_USER)


def get_login_url():
    """Generate GitHub OAuth login URL."""
    params = {
        "client_id": GITHUB_CLIENT_ID,
        "scope": "read:user",
        "redirect_uri": _get_redirect_uri(),
    }
    return f"{GITHUB_AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code_for_token(code):
    """Exchange OAuth code for access token."""
    resp = requests.post(
        GITHUB_TOKEN_URL,
        headers={"Accept": "application/json"},
        data={
            "client_id": GITHUB_CLIENT_ID,
            "client_secret": GITHUB_CLIENT_SECRET,
            "code": code,
        },
        timeout=10,
    )
    if resp.status_code == 200:
        data = resp.json()
        return data.get("access_token")
    return None


def get_github_user(token):
    """Get GitHub user info from token."""
    resp = requests.get(
        GITHUB_USER_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        },
        timeout=10,
    )
    if resp.status_code == 200:
        return resp.json()
    return None


def check_auth():
    """
    Main auth check. Call at the top of your Streamlit app.
    Returns True if authenticated, False + renders login page if not.

    If auth is not configured (no env vars), bypasses auth entirely (local dev).
    """
    # Skip auth if not configured (local development)
    if not is_auth_configured():
        st.session_state["authenticated"] = True
        st.session_state["github_user"] = {"login": "local-dev", "name": "Local Developer", "avatar_url": ""}
        return True

    # Already authenticated this session
    if st.session_state.get("authenticated"):
        return True

    # Check for OAuth callback code in query params
    query_params = st.query_params
    code = query_params.get("code")

    if code:
        token = exchange_code_for_token(code)
        if token:
            user = get_github_user(token)
            if user and user.get("login", "").lower() == ALLOWED_GITHUB_USER.lower():
                st.session_state["authenticated"] = True
                st.session_state["github_user"] = user
                st.session_state["github_token"] = token
                # Clear the code from URL
                st.query_params.clear()
                st.rerun()
            else:
                username = user.get("login", "unknown") if user else "unknown"
                st.error(f"Acceso denegado. Usuario '{username}' no autorizado.")
                st.stop()
        else:
            st.error("Error al obtener token de GitHub.")
            st.stop()

    # Show login page
    _render_login_page()
    st.stop()
    return False


def _render_login_page():
    """Render the GitHub login page."""
    st.set_page_config(page_title="Login — Consultoría 2026", page_icon="🔐", layout="centered")

    st.markdown("""
    <div style="text-align: center; padding: 60px 20px;">
        <h1 style="color: #1a5276;">📊 Tablero de Seguimiento</h1>
        <h3 style="color: #666;">Consultoría Worms Group 2026</h3>
        <p style="color: #888; margin-top: 20px;">Iniciá sesión con tu cuenta de GitHub para acceder.</p>
    </div>
    """, unsafe_allow_html=True)

    login_url = get_login_url()
    st.markdown(f"""
    <div style="text-align: center; margin-top: 30px;">
        <a href="{login_url}" style="
            display: inline-block;
            padding: 12px 32px;
            background: #24292e;
            color: white;
            text-decoration: none;
            border-radius: 6px;
            font-size: 16px;
            font-weight: 600;
        ">
            🐙 Iniciar sesión con GitHub
        </a>
    </div>
    """, unsafe_allow_html=True)


def get_current_user():
    """Get the current authenticated user info."""
    return st.session_state.get("github_user", {})


def logout():
    """Clear session state."""
    for key in ["authenticated", "github_user", "github_token"]:
        st.session_state.pop(key, None)
    st.rerun()
