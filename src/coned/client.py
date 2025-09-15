"""Con Edison Services REST API Client.

This module provides a client for querying the Con Edison Hosting Capacity Web Application.
"""

import requests
import logging
from typing import List, Dict, Optional


class ServiceNotFoundError(Exception):
    """Raised when a service is not found."""
    pass


class APIError(Exception):
    """Raised when API request fails."""
    pass


class ConEdServicesRestApiClient:
    """Client for accessing Con Edison Services REST API."""

    get_services_url = (
        "https://services.arcgis.com/ciPnsNFi1JLWVjva/ArcGIS/rest/services?f=pjson"
    )

    def __init__(self) -> None:
        """Initialize the API client."""
        self.logger = logging.getLogger(__name__)
        self.logger.debug("Initializing ConEdServicesRestApiClient")
        self.services: List[Dict] = []
        self.service_descriptors: Dict[str, Dict] = {}

    def get_services(self) -> List[Dict]:
        """Get list of available services.
        
        Returns:
            List of service dictionaries containing name and url.
        """
        self.logger.debug("Getting services list")
        if len(self.services) > 0:
            return self.services
        self.logger.info(f"Fetching services from {self.get_services_url}")
        try:
            response = requests.get(self.get_services_url, timeout=30)
            response.raise_for_status()
            self.services = response.json()["services"]
            self.logger.info(f"Retrieved {len(self.services)} services")
            return self.services
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Failed to fetch services: {e}")
            raise APIError(f"Failed to fetch services: {e}")
        except (KeyError, ValueError) as e:
            self.logger.error(f"Invalid response format: {e}")
            raise APIError(f"Invalid response format: {e}")

    def get_service_descriptor(self, service_name: str) -> Dict:
        """Get service descriptor for a specific service.
        
        Args:
            service_name: Name of the service to get descriptor for.
            
        Returns:
            Service descriptor dictionary containing layers and metadata.
            
        Raises:
            ServiceNotFoundError: If service is not found.
            APIError: If API request fails.
        """
        self.logger.debug(f"Getting service descriptor for {service_name}")
        # Get cached service descriptor
        if service_name in self.service_descriptors:
            return self.service_descriptors[service_name]

        # Get cached services list
        if len(self.services) == 0:
            self.get_services()

        # Iterate through to get service url
        service_url = None
        for service in self.services:
            if service["name"] == service_name:
                service_url = service["url"]
        if service_url is None:
            self.logger.warning(f"Service '{service_name}' not found")
            raise ServiceNotFoundError(f"Service '{service_name}' not found")

        self.logger.info(f"Fetching descriptor for {service_name} from {service_url}")
        # Get service descriptor
        try:
            service_descriptor_response = requests.get(f"{service_url}?f=pjson", timeout=30)
            service_descriptor_response.raise_for_status()
            self.service_descriptors[service_name] = service_descriptor_response.json()
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Failed to fetch service descriptor: {e}")
            raise APIError(f"Failed to fetch service descriptor: {e}")
        except (KeyError, ValueError) as e:
            self.logger.error(f"Invalid service descriptor format: {e}")
            raise APIError(f"Invalid service descriptor format: {e}")

        # Add service url to descriptor dict
        self.service_descriptors[service_name]["url"] = service_url

        # Return service descriptor
        return self.service_descriptors[service_name]

    def get_layer_data(
        self,
        service_name: str,
        layer_name: Optional[str] = None,
        where: Optional[str] = None,
        outFields: Optional[List[str]] = None,
    ) -> Dict:
        """Get data from service layers.
        
        Args:
            service_name: Name of the service.
            layer_name: Specific layer name to query (queries all if None).
            where: SQL where clause for filtering.
            outFields: List of field names to return.
            
        Returns:
            Service descriptor with layer data populated.
        """
        self.logger.debug(
            f"Getting layer data for service {service_name}, layer {layer_name}"
        )
        # Get service descriptor, which lists layers
        service_descriptor = self.get_service_descriptor(service_name)

        # Only query layer that is specified, or all layers if None
        for layer in service_descriptor["layers"]:
            if layer_name is None or layer["name"] == layer_name:
                # Do not query again if data already exists for layer
                if "data" in layer:
                    continue
                # Get layer query URL
                layer_url = f"{service_descriptor['url']}/{layer['id']}"
                query_url = self.get_layer_query_url(
                    layer_url, where=where, outFields=outFields
                )
                self.logger.info(f"Querying layer {layer['name']} (ID: {layer['id']})")
                # Get layer data
                layer_data = self.query_layer(query_url)
                layer["data"] = layer_data
        return service_descriptor

    def get_layer_query_url(
        self, 
        layer_url: str, 
        where: Optional[str] = None, 
        outFields: Optional[List[str]] = None
    ) -> str:
        """Build query URL for layer data request.
        
        Args:
            layer_url: Base URL for the layer.
            where: SQL where clause.
            outFields: List of field names to return.
            
        Returns:
            Complete query URL.
        """
        if where is None:
            where = "1=1"
        if outFields is None:
            outFields = "*"
        else:
            outFields = ",".join(outFields)
        query_url = f"{layer_url}/query?f=pjson&where={where}&outFields={outFields}&returnGeometry=false"
        return query_url

    def query_layer(
        self,
        query_url: str,
        data: Optional[List] = None,
        resultRecordCount: int = 1000,
        resultOffset: int = 0,
    ) -> List[Dict]:
        """Query layer data with pagination support.
        
        Args:
            query_url: URL to query.
            data: Existing data list to append to.
            resultRecordCount: Number of records per request.
            resultOffset: Starting offset for pagination.
            
        Returns:
            List of feature dictionaries.
        """
        if data is None:
            data = []
        self.logger.debug(
            f"Querying layer with offset {resultOffset}, count {resultRecordCount}."
        )
        try:
            response = requests.get(
                f"{query_url}&resultRecordCount={resultRecordCount}&resultOffset={resultOffset}",
                timeout=30
            )
            response.raise_for_status()
            features = response.json()["features"]
            self.logger.debug(f"Query returned {len(features)} features")
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Failed to query layer: {e}")
            raise APIError(f"Failed to query layer: {e}")
        except (KeyError, ValueError) as e:
            self.logger.error(f"Invalid query response format: {e}")
            raise APIError(f"Invalid query response format: {e}")

        if len(features) > 0:
            data.extend(features)
            return self.query_layer(
                query_url,
                data=data,
                resultRecordCount=resultRecordCount,
                resultOffset=resultOffset + resultRecordCount,
            )
        else:
            self.logger.info(f"Query complete. Total features retrieved: {len(data)}")
            return data