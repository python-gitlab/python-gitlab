import pytest
import responses

from gitlab import exceptions


@pytest.mark.parametrize("asset_path", ["bin/my file?#%.zip", "/bin/my file?#%.zip"])
@responses.activate
def test_download_release_asset_encoded_paths(gl, asset_path):
    release = gl.projects.get("group/project", lazy=True).releases.get(
        "release/1.0", lazy=True
    )
    responses.add(
        responses.GET,
        "http://localhost/api/v4/projects/group%2Fproject/releases/release%2F1.0/downloads/bin/my%20file%3F%23%25.zip",
        body=b"archive",
        content_type="application/octet-stream",
        match=[responses.matchers.query_param_matcher({"sudo": "123"})],
    )
    assert release.download(asset_path, sudo=123) == b"archive"


@responses.activate
def test_download_release_json_asset(release):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/projects/1/releases/v1.0.0/downloads/manifest.json",
        body=b'{"version": "1"}',
        content_type="application/json",
    )
    assert release.download("manifest.json") == b'{"version": "1"}'


@responses.activate
def test_download_release_asset_stream(release):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/projects/1/releases/v1.0.0/downloads/asset",
        body=b"abcdefg",
    )
    chunks = []
    assert (
        release.download("asset", streamed=True, action=chunks.append, chunk_size=3)
        is None
    )
    assert chunks == [b"abc", b"def", b"g"]


@responses.activate
def test_download_release_asset_iterator(release):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/projects/1/releases/v1.0.0/downloads/asset",
        body=b"abcdefg",
    )
    assert list(release.download("asset", iterator=True, chunk_size=3)) == [
        b"abc",
        b"def",
        b"g",
    ]


@responses.activate
def test_download_release_asset_redirect(release):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/projects/1/releases/v1.0.0/downloads/asset",
        status=302,
        headers={"Location": "http://localhost/asset"},
    )
    responses.add(responses.GET, "http://localhost/asset", body=b"archive")
    assert release.download("asset") == b"archive"


@responses.activate
def test_download_release_asset_error(release):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/projects/1/releases/v1.0.0/downloads/missing",
        status=404,
    )
    with pytest.raises(exceptions.GitlabGetError):
        release.download("missing")
