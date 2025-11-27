import os
import subprocess
import requests
import pytest


@pytest.fixture
def service_url():
    return f"https://{os.environ.get('SERVICE_HOSTNAME')}"


def test_main_page(service_url):
    result = requests.get(service_url, timeout=1)
    assert result.status_code == 200


def test_message_storage(service_url):
    message = "Secret message"
    url = f"{service_url}/item/key1"
    result = requests.put(url, data=message, timeout=1)
    assert result.status_code == 200
    result = requests.get(url, timeout=1)
    assert result.status_code == 200
    assert result.text == message
