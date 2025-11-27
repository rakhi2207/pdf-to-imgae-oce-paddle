#!/usr/bin/env python
from constructs import Construct
from ipidp.ecs_stack import EcsStack, EcsStackArgs
from ipidp.ecs_main_service import EcsMainService
from ipidp.ecs_app import EcsApp
from ipidp.environments import Environments
from cdktf_cdktf_provider_aws.dynamodb_table import DynamodbTable
from cdktf_cdktf_provider_aws.iam_policy import  IamPolicy
from cdktf_cdktf_provider_aws.iam_role_policy_attachment import  IamRolePolicyAttachment
import json
from imports.tf_service import TfService
from ipidp.utils import  Utils



class EcsServiceStack(EcsStack):
    def __init__(self, scope: Construct, args: EcsStackArgs):
        super().__init__(scope, **args._values)

        # The following code demonstrates how to include a local Terraform module (located at ./terraform/service) into
        # the service application. Remote terraform modules are also supported.
        # Instructions for including terraform modules are at https://developer.hashicorp.com/terraform/cdktf/concepts/modules.
        # This local terraform module creates an s3 bucket as an example.
        #
        # UNLESS YOU PLAN TO USE THE TERRAFORM MODULE FUNCTIONALITY, PLEASE REMOVE THE FOLLOWING CODE BEFORE COMMENCING WITH DEVELOPMENT!
        #
        tf_service = TfService(self,"tf-service",
                               bucket_name=Utils.truncate_with_hash_length63(f"{stack_args.ecs_stack_config.stack}-demo-bucket"),
                               tags=self.stack_tags
                               )

        # The following DynamoDB table is shown here for illustration purposes only. Notice how the name of the table
        # is provided as an environment variable to the ECS container instance.
        #
        # PLEASE REMOVE THE TABLE BEFORE COMMENCING WITH DEVELOPMENT!
        my_table = DynamodbTable(self,"my-table",
                                name=f'{args.ecs_stack_config.stack}-my-table',
                                attribute=[{
                                    "name": "MyHashKey",
                                    "type": "S"
                                }],
                                hash_key="MyHashKey",
                                billing_mode="PAY_PER_REQUEST")

        web_service = EcsMainService.from_ecs_stack_args(self,"web-service",
                                args,
                                additional_environment={ "MY_TABLE_NAME": my_table.name, "AA": "OO"}
                                )

        # The following IAM Policy is shown here for illustration purposes only. Notice how the ECS task role
        # can be retrieved from the ecsWebService.
        # Additional permissions can be added to the ECS task role by creating new policies and attaching
        # it to the role.
        #
        # PLEASE REMOVE THIS POLICY AND ATTACHMENT BEFORE COMMENCING WITH DEVELOPMENT!
        stack: str = args.ecs_stack_config.stack
        extra_task_policy = IamPolicy(self, "ecs-extra-task-policy",
                                      name=f"{stack}-ecs-extra-task-policy",
                                      path="/cl/app/service/",
                                      policy=json.dumps(
                                          {
                                              "Version": "2012-10-17",
                                              "Statement": [
                                                  {
                                                      "Effect": "Allow",
                                                      "Action": [
                                                          "dynamodb:*Item",
                                                          "dynamodb:Describe*"
                                                      ],
                                                      "Resource": f"arn:aws:dynamodb:{args.ecs_stack_config.aws_region}:{args.ecs_stack_config.aws_env.account_id}:table/{my_table.name}"
                                                  }
                                              ]
                                          })
                                      )
        IamRolePolicyAttachment(self,"ecs-extra-task-policy-attach",
                                policy_arn=extra_task_policy.arn,
                                role=web_service.headless_service.service_roles.task_role.name)


ecs_app = EcsApp()
for environment in Environments.all_environments():
    args = ecs_app.resolve_ecs_stack_args(environment)
    for stack_args in args:
        EcsServiceStack(ecs_app, stack_args)

ecs_app.synth()

