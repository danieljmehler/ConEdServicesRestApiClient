#!/usr/bin/env python3
"""Example script to demonstrate ConEdServicesRestApiClient usage."""

import sys
import os
import argparse
import logging
import csv
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../src'))

from coned import ConEdServicesRestApiClient, APIError, ServiceNotFoundError


def main():
    """Get and print list of services or layer data for a specific service."""
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser(description="Con Edison Services API Client")
    parser.add_argument("--service", help="Service name to get layer data for")
    args = parser.parse_args()
    
    client = ConEdServicesRestApiClient()
    
    try:
        if args.service:
            # Get layer data for specific service
            print(f"Getting layer data for service: {args.service}")
            service_data = client.get_layer_data(args.service)
            print(f"Service: {service_data.get('name', 'Unknown')}")
            print(f"Layers: {len(service_data.get('layers', []))}")
            print("-" * 50)
            
            for layer in service_data.get('layers', []):
                print(f"Layer: {layer['name']} (ID: {layer['id']})")
                if 'data' in layer:
                    print(f"  Features: {len(layer['data'])}")
                    # Create CSV file for layer data
                    filename = f"{args.service}_{layer['name']}.csv"
                    with open(filename, 'w', newline='') as csvfile:
                        if layer['data']:
                            fieldnames = layer['data'][0]['attributes'].keys()
                            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                            writer.writeheader()
                            for feature in layer['data']:
                                writer.writerow(feature['attributes'])
                    print(f"  Saved to: {filename}")
                print("-" * 30)
        else:
            # Get and print list of services
            services = client.get_services()
            print(f"Found {len(services)} services:")
            print("-" * 50)
            
            for service in services:
                print(f"Name: {service['name']}")
                print(f"URL:  {service['url']}")
                print("-" * 50)
            
            print("\nUse --service <name> to get layer data for a specific service")
            
    except ServiceNotFoundError as e:
        print(f"Service Error: {e}")
        sys.exit(1)
    except APIError as e:
        print(f"API Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()