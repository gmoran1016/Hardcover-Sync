import unittest
from unittest.mock import Mock, patch

import requests

from hardcover import (
    HardcoverAPIError,
    HardcoverDeferredError,
    get_book_statuses,
    get_currently_reading,
)


class HardcoverTests(unittest.TestCase):
    def response_with(self, payload):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = payload
        session = Mock()
        session.post.return_value = response
        return patch("hardcover._session", return_value=session)

    def test_non_object_payload_raises_controlled_error(self):
        with self.response_with([]):
            with self.assertRaisesRegex(HardcoverAPIError, "JSON object"):
                get_currently_reading("token")

    def test_non_object_book_entry_raises_controlled_error(self):
        payload = {"data": {"me": [{"user_books": [None]}]}}
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "book entry"):
                get_currently_reading("token")

    def test_non_object_book_raises_controlled_error(self):
        payload = {"data": {"me": [{"user_books": [{"book": []}]}]}}
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "book object"):
                get_currently_reading("token")

    def test_current_book_requires_stable_ids_title_and_author_types(self):
        malformed = (
            {"id": "1", "book": {"id": 2, "title": "Dune"}},
            {"id": 1, "book": {"id": True, "title": "Dune"}},
            {"id": 1, "book": {"id": 2, "title": 123}},
            {
                "id": 1,
                "book": {
                    "id": 2,
                    "title": "Dune",
                    "contributions": [{"author": {"name": 123}}],
                },
            },
        )
        for user_book in malformed:
            with self.subTest(user_book=user_book):
                payload = {"data": {"me": [{"user_books": [user_book]}]}}
                with self.response_with(payload):
                    with self.assertRaises(HardcoverAPIError):
                        get_currently_reading("token")

    def test_malformed_reading_progress_raises_controlled_error(self):
        payload = {
            "data": {"me": [{"user_books": [{"book": {}, "user_book_reads": [None]}]}]}
        }
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "reading progress"):
                get_currently_reading("token")

    def test_malformed_edition_raises_controlled_error(self):
        payload = {
            "data": {
                "me": [
                    {
                        "user_books": [
                            {
                                "id": 1,
                                "book": {"id": 2, "title": "Dune"},
                                "user_book_reads": [{"edition": []}],
                            }
                        ]
                    }
                ]
            }
        }
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "edition object"):
                get_currently_reading("token")

    def test_malformed_author_raises_controlled_error(self):
        payload = {
            "data": {
                "me": [
                    {
                        "user_books": [
                            {
                                "id": 1,
                                "book": {
                                    "id": 2,
                                    "title": "Dune",
                                    "contributions": [{"author": []}],
                                },
                            }
                        ]
                    }
                ]
            }
        }
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "author object"):
                get_currently_reading("token")

    def test_non_object_status_entry_raises_controlled_error(self):
        payload = {"data": {"me": [{"user_books": [None]}]}}
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "book entry"):
                get_book_statuses("token", [1])

    def test_non_object_status_book_raises_controlled_error(self):
        payload = {"data": {"me": [{"user_books": [{"id": 1, "book": []}]}]}}
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "book object"):
                get_book_statuses("token", [1])

    def test_status_book_requires_stable_ids_and_non_empty_string_title(self):
        malformed = (
            {"id": None, "book": {"id": 2, "title": "Dune"}},
            {"id": 1, "book": {"id": None, "title": "Dune"}},
            {"id": 1, "book": {"id": 2, "title": ""}},
            {"id": 1, "book": {"id": 2, "title": "   "}},
            {"id": 1, "book": {"id": 2, "title": 123}},
        )
        for user_book in malformed:
            with self.subTest(user_book=user_book):
                payload = {"data": {"me": [{"user_books": [user_book]}]}}
                with self.response_with(payload):
                    with self.assertRaisesRegex(
                        HardcoverAPIError, "stable IDs or title"
                    ):
                        get_book_statuses("token", [1])

    def test_non_object_me_entry_raises_controlled_error(self):
        payload = {"data": {"me": [None]}}
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "account entry"):
                get_currently_reading("token")

    def test_non_list_contributions_raise_controlled_error(self):
        payload = {
            "data": {
                "me": [
                    {
                        "user_books": [
                            {
                                "id": 1,
                                "book": {"id": 2, "title": "Dune", "contributions": {}},
                            }
                        ]
                    }
                ]
            }
        }
        with self.response_with(payload):
            with self.assertRaisesRegex(HardcoverAPIError, "contributions"):
                get_currently_reading("token")

    def test_successful_empty_library_is_distinct_from_failure(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"data": {"me": [{"user_books": []}]}}
        session = Mock()
        session.post.return_value = response
        with patch("hardcover._session", return_value=session):
            self.assertEqual(get_currently_reading("token"), [])

    def test_current_book_preserves_all_author_contributions(self):
        payload = {
            "data": {
                "me": [
                    {
                        "user_books": [
                            {
                                "id": 1,
                                "book": {
                                    "id": 2,
                                    "title": "The Gathering Storm",
                                    "contributions": [
                                        {"author": {"name": "Brandon Sanderson"}},
                                        {"author": {"name": "Robert Jordan"}},
                                    ],
                                },
                            }
                        ]
                    }
                ]
            }
        }
        with self.response_with(payload):
            books = get_currently_reading("token")

        self.assertEqual(books[0]["author"], "Brandon Sanderson")
        self.assertEqual(books[0]["authors"], ["Brandon Sanderson", "Robert Jordan"])

    def test_current_book_preserves_hardcover_series_identity(self):
        payload = {
            "data": {
                "me": [
                    {
                        "user_books": [
                            {
                                "id": 1,
                                "book": {
                                    "id": 2,
                                    "title": "Towers of Midnight",
                                    "book_series": [
                                        {
                                            "position": 13,
                                            "series": {"name": "The Wheel of Time"},
                                        }
                                    ],
                                },
                            }
                        ]
                    }
                ]
            }
        }
        with self.response_with(payload):
            books = get_currently_reading("token")

        self.assertEqual(
            books[0]["series"], [{"name": "The Wheel of Time", "position": 13}]
        )

    def test_request_failure_raises(self):
        session = Mock()
        session.post.side_effect = requests.Timeout("offline")
        with patch("hardcover._session", return_value=session):
            with self.assertRaises(HardcoverAPIError):
                get_currently_reading("token")

    def test_rate_limit_becomes_deferred_cooldown_without_sleeping(self):
        response = Mock(status_code=429)
        response.headers = {"Retry-After": "86400"}
        session = Mock()
        session.post.return_value = response
        with patch("hardcover._session", return_value=session):
            with self.assertRaises(HardcoverDeferredError) as deferred:
                get_currently_reading("token")
        self.assertEqual(deferred.exception.retry_after_seconds, 86400)
        session.post.assert_called_once()

    def test_graphql_error_raises(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"errors": [{"message": "denied"}]}
        session = Mock()
        session.post.return_value = response
        with patch("hardcover._session", return_value=session):
            with self.assertRaises(HardcoverAPIError):
                get_currently_reading("token")

    def test_malformed_response_raises(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"data": {"me": None}}
        session = Mock()
        session.post.return_value = response
        with patch("hardcover._session", return_value=session):
            with self.assertRaises(HardcoverAPIError):
                get_currently_reading("token")


if __name__ == "__main__":
    unittest.main()
