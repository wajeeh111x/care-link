from typing import Annotated

from argon2.exceptions import HashingError
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.schemas.registration import RegistrationRequest, RegistrationResponse
from app.services.registration import DuplicateEmailError, register_user


class PrivateValidationRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def private_handler(request: Request):
            try:
                return await handler(request)
            except RequestValidationError:
                # Errors can contain raw passwords in input, message, context or location.
                return JSONResponse(
                    status_code=422, content={"detail": "Invalid registration data"}
                )

        return private_handler


router = APIRouter(prefix="/auth", tags=["Registration"], route_class=PrivateValidationRoute)


@router.post("/register", response_model=RegistrationResponse, status_code=201)
def register(
    data: RegistrationRequest, session: Annotated[Session, Depends(get_session)]
) -> RegistrationResponse:
    try:
        return register_user(session, data)
    except DuplicateEmailError:
        raise HTTPException(status_code=409, detail="Email already registered") from None
    except (SQLAlchemyError, HashingError):
        raise HTTPException(status_code=503, detail="Registration unavailable") from None
