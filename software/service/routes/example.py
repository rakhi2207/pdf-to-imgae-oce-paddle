from fastapi import APIRouter, Body, Path, Request

from handlers.example import ExampleHandler
from schemas.example import ItemDetail
from schemas.generic import SuccessResponse

router = APIRouter(tags=['example'])


@router.put('/example/{item_id}')
def put_item(
    request: Request,
    item_id: int = Path(..., gt=0),
    item_data: ItemDetail = Body(...),  # noqa: B008
) -> SuccessResponse[None]:
    return SuccessResponse(data=ExampleHandler.set_item(request, item_id, item_data))
