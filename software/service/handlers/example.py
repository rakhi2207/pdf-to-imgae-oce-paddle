from fastapi import Request

from dependencies.memstore import get_memstore
from schemas.example import ItemDetail


class ExampleHandler:
    @staticmethod
    def set_item(request: Request, item_id: int, item_data: ItemDetail):
        memstore = get_memstore(request.app)
        memstore.set_key(f'item:{item_id}', item_data.model_dump_json())
