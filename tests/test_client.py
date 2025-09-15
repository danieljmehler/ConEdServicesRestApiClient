import unittest
from unittest.mock import patch, Mock
import sys
import os
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from coned import ConEdServicesRestApiClient


class TestConEdServicesRestApiClient(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=logging.DEBUG)
        self.client = ConEdServicesRestApiClient()

    @patch("coned.client.requests.get")
    def test_get_services(self, mock_get):
        # Mock response
        mock_response = Mock()
        mock_response.json.return_value = {
            "services": [
                {"name": "TestService1", "url": "http://test1.com"},
                {"name": "TestService2", "url": "http://test2.com"},
            ]
        }
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        # Test first call
        services = self.client.get_services()

        self.assertEqual(len(services), 2)
        self.assertEqual(services[0]["name"], "TestService1")
        mock_get.assert_called_once_with(self.client.get_services_url, timeout=30)

        # Test cached call
        services_cached = self.client.get_services()
        self.assertEqual(services, services_cached)
        # Should still be called only once due to caching
        mock_get.assert_called_once()

    @patch("coned.client.requests.get")
    def test_get_service_descriptor(self, mock_get):
        # Mock services response
        services_response = Mock()
        services_response.json.return_value = {
            "services": [{"name": "TestService", "url": "http://test.com"}]
        }

        # Mock descriptor response
        descriptor_response = Mock()
        descriptor_response.json.return_value = {
            "layers": [{"id": 1, "name": "TestLayer"}]
        }

        mock_get.side_effect = [services_response, descriptor_response]

        descriptor = self.client.get_service_descriptor("TestService")

        self.assertIn("layers", descriptor)
        self.assertIn("url", descriptor)
        self.assertEqual(descriptor["url"], "http://test.com")
        self.assertEqual(mock_get.call_count, 2)

        # Test cached call
        descriptor_cached = self.client.get_service_descriptor("TestService")
        self.assertEqual(descriptor, descriptor_cached)
        # Should still be 2 calls due to caching
        self.assertEqual(mock_get.call_count, 2)

    @patch("coned.client.requests.get")
    def test_get_service_descriptor_not_found(self, mock_get):
        # Mock services response with no matching service
        services_response = Mock()
        services_response.json.return_value = {
            "services": [{"name": "OtherService", "url": "http://other.com"}]
        }
        mock_get.return_value = services_response

        with self.assertRaises(Exception) as context:
            self.client.get_service_descriptor("NonExistentService")

        self.assertIn("NonExistentService", str(context.exception))

    @patch("coned.client.requests.get")
    def test_get_layer_data(self, mock_get):
        # Setup client with cached service descriptor
        self.client.service_descriptors = {
            "TestService": {
                "url": "http://test.com",
                "layers": [
                    {"id": 1, "name": "TestLayer1"},
                    {"id": 2, "name": "TestLayer2"},
                ],
            }
        }

        # Mock layer query responses - first with features, second empty to stop recursion
        first_response = Mock()
        first_response.json.return_value = {
            "features": [{"attributes": {"field1": "value1"}}]
        }

        second_response = Mock()
        second_response.json.return_value = {"features": []}  # Empty to stop pagination

        mock_get.side_effect = [first_response, second_response]

        result = self.client.get_layer_data("TestService", "TestLayer1")

        self.assertIn("layers", result)
        self.assertIn("data", result["layers"][0])
        self.assertEqual(len(result["layers"][0]["data"]), 1)

    def test_get_layer_query_url(self):
        # Test with default parameters
        url = self.client.get_layer_query_url("http://test.com/layer/1")
        expected = "http://test.com/layer/1/query?f=pjson&where=1=1&outFields=*&returnGeometry=false"
        self.assertEqual(url, expected)

        # Test with custom parameters
        url = self.client.get_layer_query_url(
            "http://test.com/layer/1",
            where="field1=value1",
            outFields=["field1", "field2"],
        )
        expected = "http://test.com/layer/1/query?f=pjson&where=field1=value1&outFields=field1,field2&returnGeometry=false"
        self.assertEqual(url, expected)

    @patch("coned.client.requests.get")
    def test_query_layer_single_page(self, mock_get):
        # Mock responses - first with features, second empty to stop recursion
        first_response = Mock()
        first_response.json.return_value = {
            "features": [
                {"attributes": {"field1": "value3"}},
                {"attributes": {"field1": "value4"}},
            ]
        }

        second_response = Mock()
        second_response.json.return_value = {"features": []}  # Empty to stop pagination

        mock_get.side_effect = [first_response, second_response]

        result = self.client.query_layer("http://test.com/query")

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["attributes"]["field1"], "value3")

    @patch("coned.client.requests.get")
    def test_query_layer_multiple_pages(self, mock_get):
        # Mock responses for pagination
        first_response = Mock()
        first_response.json.return_value = {
            "features": [{"attributes": {"field1": "value1"}}]
        }

        second_response = Mock()
        second_response.json.return_value = {
            "features": [{"attributes": {"field1": "value2"}}]
        }

        third_response = Mock()
        third_response.json.return_value = {"features": []}  # Empty to stop pagination

        mock_get.side_effect = [first_response, second_response, third_response]

        result = self.client.query_layer("http://test.com/query", resultRecordCount=1)

        self.assertEqual(len(result), 2)
        self.assertEqual(mock_get.call_count, 3)


if __name__ == "__main__":
    unittest.main()