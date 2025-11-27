#!/usr/bin/env python
from constructs import Construct
from ipidp.pipeline_stack import PipelineStackArgs, PipelineStack
from ipidp.pipeline_end_to_end import PipelineEndToEnd
from ipidp.pipeline_app import PipelineApp
from ipidp.environments import Environments


class PipelineDeliveryStack(PipelineStack):
    def __init__(self, scope: Construct, args: PipelineStackArgs):
        super().__init__(scope, **args._values)

        PipelineEndToEnd(self, "pipeline", stack_args=args, aws_providers=self.pipeline_service_providers.aws_providers)


pipeline_app = PipelineApp()

for environment in Environments.all_environments():
    all_args = pipeline_app.resolve_pipeline_stack_args(environment)
    for stack_args in all_args:
        stack = PipelineDeliveryStack(pipeline_app, stack_args)

pipeline_app.synth()