from setuptools import setup, find_packages

setup(
    name="coned-services-rest-api-client",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    install_requires=["requests>=2.25.0"],
    author="Daniel Mehler",
    description="REST API client for querying the Con Edison Hosting Capacity Web Application",
    python_requires=">=3.7",
)
