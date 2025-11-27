import json

import boto3


def get_parameter_from_ssm(param_name: str, region_name: str):
    client = boto3.client('ssm', region_name=region_name)

    response = client.get_parameter(Name=param_name, WithDecryption=True)
    if 'Parameter' in response:
        parameter_value = response['Parameter']['Value']
        params = json.loads(parameter_value)

        return params
    else:
        raise ValueError(f'Parameter {param_name} not found in SSM Parameter Store.')


def get_ssm_config(key: str, param_name: str, region: str, dict_type: type) -> dict:
    """function for getting specific configuration from ssm store"""

    parameter = get_parameter_from_ssm(param_name, region)
    if not parameter:
        raise RuntimeError(f'{key} parameters not found')

    keys = dict_type.__annotations__.keys()
    missing = [key for key in keys if key not in parameter]
    if missing:
        raise KeyError(f'Missing required keys in {key} parameters: {missing}')
    return parameter
