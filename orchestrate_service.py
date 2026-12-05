
"""
LearnEase AI - IBM watsonx Orchestrate connection
Uses IBM Cloud IAM authentication and the Orchestrate Chat Completions API.
"""

import os
import logging
import uuid

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class OrchestrateNotConfiguredError(RuntimeError):
    pass


class OrchestrateAPIError(RuntimeError):
    pass


class OrchestrateService:

    IAM_TOKEN_URL = "https://iam.cloud.ibm.com/identity/token"

    def __init__(self):
        self._ibm_api_key = os.getenv("IBM_CLOUD_API_KEY")
        self._base_url = os.getenv("ORCHESTRATE_URL", "").rstrip("/")
        self._agent_id = os.getenv("AGENT_UUID")
        self._iam_url = (
            os.getenv("IBM_CLOUD_REGION_URL")
            or self.IAM_TOKEN_URL
        )

        self._bearer_token = None
        self._thread_id = str(uuid.uuid4())

    def is_configured(self):
        """Check whether the required connection details exist."""

        return bool(
            self._ibm_api_key
            and self._base_url
            and self._agent_id
        )

    def send_message(self, user_message):
        """
        Send a message to the deployed LearnEase AI agent.

        Returns:
            (response_text, None) on success
            ("", error_message) on failure
        """

        if not self.is_configured():
            return "", (
                "IBM watsonx Orchestrate is not configured. "
                "Please check IBM_CLOUD_API_KEY, "
                "ORCHESTRATE_URL and AGENT_UUID in your .env file."
            )

        if not user_message or not user_message.strip():
            return "", "Please enter a question."

        try:
            token = self._get_bearer_token()
            answer = self._call_agent(user_message, token)

            return answer, None

        except OrchestrateAPIError as exc:
            logger.error("Orchestrate API error: %s", exc)
            return "", str(exc)

        except requests.exceptions.Timeout:
            return "", "IBM request timed out. Please try again."

        except requests.exceptions.ConnectionError:
            return "", (
                "Could not connect to IBM watsonx Orchestrate. "
                "Please check your internet connection and service URL."
            )

        except Exception:
            logger.exception("Unexpected Orchestrate error")
            return "", "An unexpected error occurred while contacting IBM."

    def _get_bearer_token(self):
        """Exchange IBM Cloud API key for an IAM access token."""

        if self._bearer_token:
            return self._bearer_token

        response = requests.post(
            self._iam_url,
            data={
                "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                "apikey": self._ibm_api_key,
            },
            headers={
                "Content-Type": "application/x-www-form-urlencoded"
            },
            timeout=30,
        )

        if response.status_code != 200:
            raise OrchestrateAPIError(
                f"IAM authentication failed: HTTP {response.status_code}. "
                "Check your IBM Cloud API key."
            )

        token = response.json().get("access_token")

        if not token:
            raise OrchestrateAPIError(
                "IBM IAM did not return an access token."
            )

        self._bearer_token = token
        return token

    def _call_agent(self, message, token):
        """Call the deployed watsonx Orchestrate agent."""

        url = (
            f"{self._base_url}/v1/orchestrate/"
            f"{self._agent_id}/chat/completions"
        )

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-IBM-THREAD-ID": self._thread_id,
        }

        payload = {
            "messages": [
                {
                    "role": "user",
                    "content": message,
                }
            ],
            "stream": False,
        }

        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=90,
        )

        if response.status_code not in (200, 201):
            raise OrchestrateAPIError(
                f"Agent request failed: HTTP {response.status_code}. "
                f"IBM response: {response.text[:500]}"
            )

        return self._extract_response(response.json())

    @staticmethod
    def _extract_response(data):
        """Extract the assistant's reply from the API response."""

        choices = data.get("choices", [])

        if choices:
            message = choices[0].get("message", {})
            content = message.get("content", "")

            if isinstance(content, str) and content.strip():
                return content

            if isinstance(content, list):
                parts = []

                for item in content:
                    if isinstance(item, dict) and item.get("text"):
                        parts.append(item["text"])

                if parts:
                    return "\n".join(parts)

        raise OrchestrateAPIError(
            "IBM returned a response, but no answer text was found."
        )
