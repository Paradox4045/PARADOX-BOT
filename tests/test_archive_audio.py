import ast
import logging
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import quote

import requests


with open("bot.py", "r", encoding="utf-8") as source_file:
    module = ast.parse(source_file.read(), filename="bot.py")

wanted = {"_archive_license_allowed", "_search_archive_audio"}
functions = [
    node for node in module.body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in wanted
]
namespace = {
    "re": re,
    "tempfile": tempfile,
    "Path": Path,
    "requests": requests,
    "logger": logging.getLogger("archive-audio-tests"),
}
exec(compile(ast.Module(body=functions, type_ignores=[]), "bot.py", "exec"), namespace)

archive_license_allowed = namespace["_archive_license_allowed"]
search_archive_audio = namespace["_search_archive_audio"]


class ArchiveLicenseTests(unittest.TestCase):
    def test_allows_redistribution_friendly_licenses(self):
        allowed = [
            "https://creativecommons.org/licenses/by/4.0/",
            "http://creativecommons.org/licenses/by-sa/3.0/",
            "https://creativecommons.org/publicdomain/zero/1.0/",
            "https://creativecommons.org/publicdomain/mark/1.0/",
        ]
        for license_url in allowed:
            with self.subTest(license_url=license_url):
                self.assertTrue(archive_license_allowed(license_url))

    def test_rejects_noncommercial_nd_and_unknown_licenses(self):
        denied = [
            "https://creativecommons.org/licenses/by-nc/4.0/",
            "https://creativecommons.org/licenses/by-nd/4.0/",
            "https://creativecommons.org/licenses/by-nc-sa/4.0/",
            "",
            "https://example.com/license",
        ]
        for license_url in denied:
            with self.subTest(license_url=license_url):
                self.assertFalse(archive_license_allowed(license_url))


class ArchiveDownloadTests(unittest.TestCase):
    def response(self, payload=None, url="https://archive.org", content=b"audio-bytes"):
        response = Mock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        response.url = url
        response.headers = {"Content-Length": str(len(content))}
        response.iter_content.return_value = [content]
        response.close.return_value = None
        return response

    @patch.dict(namespace, {}, clear=False)
    @patch("requests.get")
    def test_downloads_full_original_mp3_with_allowed_license(self, get):
        search = self.response({
            "response": {"docs": [{"identifier": "legal-track", "title": "Track"}]}
        })
        metadata = self.response({
            "metadata": {
                "title": "Track",
                "creator": "Artist",
                "licenseurl": "https://creativecommons.org/licenses/by/4.0/",
            },
            "files": [
                {"name": "track.mp3", "size": "10", "source": "original"}
            ],
        })
        download = self.response(content=b"complete-audio-file")
        get.side_effect = [search, metadata, download]

        result = search_archive_audio("Track")
        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "Track")
        self.assertEqual(result["artist"], "Artist")
        with open(result["path"], "rb") as audio_file:
            self.assertEqual(audio_file.read(), b"complete-audio-file")
        self.assertEqual(get.call_count, 3)
        Path(result["path"]).unlink()

    @patch("requests.get")
    def test_never_downloads_item_without_explicit_allowed_license(self, get):
        search = self.response({
            "response": {"docs": [{"identifier": "restricted-track"}]}
        })
        metadata = self.response({
            "metadata": {
                "licenseurl": "https://creativecommons.org/licenses/by-nc/4.0/"
            },
            "files": [{"name": "track.mp3", "size": "10", "source": "original"}],
        })
        get.side_effect = [search, metadata]

        result = search_archive_audio("Track")
        self.assertIsNone(result)
        self.assertEqual(get.call_count, 2)


if __name__ == "__main__":
    unittest.main()
