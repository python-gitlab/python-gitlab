import urllib.parse

import pytest
import requests
import responses
from requests_toolbelt.multipart.encoder import MultipartEncoder  # type: ignore

import gitlab
from gitlab._backends import requests_backend


class TestSendData:
    def test_senddata_json(self) -> None:
        result = requests_backend.SendData(
            json={"a": 1}, content_type="application/json"
        )
        assert result.data is None

    def test_senddata_data(self) -> None:
        result = requests_backend.SendData(
            data={"b": 2}, content_type="application/octet-stream"
        )
        assert result.json is None

    def test_senddata_json_and_data(self) -> None:
        with pytest.raises(ValueError, match=r"json={'a': 1}  data={'b': 2}"):
            requests_backend.SendData(
                json={"a": 1}, data={"b": 2}, content_type="application/json"
            )


TOKEN_CASES = [
    ({"private_token": "private-secret"}, "PRIVATE-TOKEN", "private-secret"),
    ({"job_token": "job-secret"}, "JOB-TOKEN", "job-secret"),
]
# `requests` already removes the Authorization header. Used as a control.
OAUTH_CASE = ({"oauth_token": "oauth-secret"}, "Authorization", "Bearer oauth-secret")


class TestGitlabRequestsSession:
    ORIGIN = "https://gitlab.example.com"

    @staticmethod
    def _get_with_redirect(
        source: str, target: str, **auth: str
    ) -> tuple[requests.PreparedRequest, requests.PreparedRequest]:
        """GET `source`, which redirects to `target`, and return the request
        that was sent to `source` and the one that was sent to `target`."""
        with responses.RequestsMock() as rsps:
            rsps.add(
                method=responses.GET,
                url=source,
                status=302,
                headers={"Location": target},
            )
            rsps.add(method=responses.GET, url=target, json={"ok": True}, status=200)

            origin = urllib.parse.urlsplit(url=source)
            gl = gitlab.Gitlab(url=f"{origin.scheme}://{origin.netloc}", **auth)
            gl.http_get(path=source)

            assert len(rsps.calls) == 2
            original = rsps.calls[0].request
            redirected = rsps.calls[1].request
            assert original.url == source
            assert redirected.url == target
            return original, redirected

    def test_default_session_is_gitlab_requests_session(self) -> None:
        backend = requests_backend.RequestsBackend()
        assert isinstance(backend.client, requests_backend.GitlabRequestsSession)

    @pytest.mark.parametrize("auth,header,value", [*TOKEN_CASES, OAUTH_CASE])
    @pytest.mark.parametrize(
        "target",
        [
            "https://storage.example.net/artifacts.zip",
            "https://gitlab.example.com:8443/artifacts.zip",
            "http://gitlab.example.com/artifacts.zip",
        ],
        ids=["other-host", "other-port", "https-to-http"],
    )
    def test_token_removed_on_cross_origin_redirect(
        self, auth: dict[str, str], header: str, value: str, target: str
    ) -> None:
        source = f"{self.ORIGIN}/api/v4/projects/1/jobs/2/artifacts"
        original, redirected = self._get_with_redirect(
            source=source, target=target, **auth
        )
        assert original.headers[header] == value
        assert header not in redirected.headers

    @pytest.mark.parametrize("auth,header,value", TOKEN_CASES)
    def test_token_kept_on_same_origin_redirect(
        self, auth: dict[str, str], header: str, value: str
    ) -> None:
        source = f"{self.ORIGIN}/api/v4/projects/old%2Fname"
        target = f"{self.ORIGIN}/api/v4/projects/new%2Fname"
        original, redirected = self._get_with_redirect(
            source=source, target=target, **auth
        )
        assert original.headers[header] == value
        assert redirected.headers[header] == value

    @pytest.mark.parametrize("auth,header,value", TOKEN_CASES)
    def test_token_kept_on_http_to_https_upgrade(
        self, auth: dict[str, str], header: str, value: str
    ) -> None:
        source = "http://gitlab.example.com/api/v4/version"
        target = "https://gitlab.example.com/api/v4/version"
        original, redirected = self._get_with_redirect(
            source=source, target=target, **auth
        )
        assert original.headers[header] == value
        assert redirected.headers[header] == value

    def test_session_header_token_removed_on_cross_origin_redirect(self) -> None:
        source = f"{self.ORIGIN}/api/v4/projects/1/jobs/2/artifacts"
        target = "https://storage.example.net/artifacts.zip"
        with responses.RequestsMock() as rsps:
            rsps.add(
                method=responses.GET,
                url=source,
                status=302,
                headers={"Location": target},
            )
            rsps.add(method=responses.GET, url=target, body=b"data", status=200)

            session = requests_backend.GitlabRequestsSession()
            session.headers["PRIVATE-TOKEN"] = "session-secret"
            session.get(url=source)

            original = rsps.calls[0].request
            redirected = rsps.calls[1].request
            assert original.headers["PRIVATE-TOKEN"] == "session-secret"
            assert "PRIVATE-TOKEN" not in redirected.headers


class TestRequestsBackend:
    @pytest.mark.parametrize(
        "test_data,expected",
        [
            (False, "0"),
            (True, "1"),
            ("12", "12"),
            (12, "12"),
            (12.0, "12.0"),
            (complex(-2, 7), "(-2+7j)"),
        ],
    )
    def test_prepare_send_data_non_strings(self, test_data, expected) -> None:
        assert isinstance(expected, str)
        files = {"file": ("file.tar.gz", "12345", "application/octet-stream")}
        post_data = {"test_data": test_data}

        result = requests_backend.RequestsBackend.prepare_send_data(
            files=files, post_data=post_data, raw=False
        )
        assert result.json is None
        assert result.content_type.startswith("multipart/form-data")
        assert isinstance(result.data, MultipartEncoder)
        assert isinstance(result.data.fields["test_data"], str)
        assert result.data.fields["test_data"] == expected
