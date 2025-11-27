import logging
import os
import time

import boto3
import urllib3

logger = logging.getLogger()
logger.setLevel("INFO")


def check_service():
    client = urllib3.PoolManager()
    hostname = os.environ.get("SERVICE_HOSTNAME")
    test_traffic_port = os.environ.get("TEST_TRAFFIC_PORT")
    url = f"https://{hostname}:{test_traffic_port}/hello-world?name=joe"
    logger.info(f"URL={url}")
    try:
        response = client.request("GET", url, timeout=20)
        logger.info(f"response={response.data}")
    except Exception as e:
        logger.error(f"Failed with {str(e)}")
        return False
    if response.status >= 400:
        logger.error(f"Failed with {response.status}")
        return False
    logger.info("All traffic tests passed")
    return True


def report_traffic_status(deployment_id, execution_id, status):
    client = boto3.client("codedeploy")
    client.put_lifecycle_event_hook_execution_status(
        deploymentId=deployment_id,
        lifecycleEventHookExecutionId=execution_id,
        status=status,
    )


def lambda_handler(event, context):
    logger.info(f"Event: {str(event)}")
    logger.info(f"Context: {str(context)}")
    deployment_id = event.get("DeploymentId")
    execution_id = event.get("LifecycleEventHookExecutionId")
    result = "Failed"
    for it in range(3):
        if check_service():
            result = "Succeeded"
            break
        else:
            time.sleep(20)

    report_traffic_status(deployment_id, execution_id, result)
