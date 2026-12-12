import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import UserCreate, UserRead, UserUpdate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/users", tags=["Users"])


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _check_unique_conflict(
    db: Session,
    username: str | None,
    email: str | None,
    exclude_id: int | None = None,
) -> None:
    conditions = []
    if username:
        conditions.append(User.username == username)
    if email:
        conditions.append(User.email == email)
    if conditions:
        query = select(User).where(or_(*conditions))
        if exclude_id is not None:
            query = query.where(User.id != exclude_id)
        if db.scalar(query):
            raise HTTPException(
                status_code=409,
                detail="Username or email already exists",
            )


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user",
)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    _check_unique_conflict(db, payload.username, str(payload.email))
    user = User(**payload.model_dump())
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Unique constraint conflict while creating user")
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists",
        ) from exc
    logger.info("Created user id=%s", user.id)
    return user


@router.get("", response_model=list[UserRead], summary="List users")
def list_users(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = select(User).order_by(User.id).offset(skip).limit(limit)
    if active is not None:
        query = query.where(User.active == active)
    return list(db.scalars(query).all())


@router.get("/{user_id}", response_model=UserRead, summary="Get a user by ID")
def get_user(user_id: int, db: Session = Depends(get_db)):
    return _get_user_or_404(db, user_id)


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    summary="Partially update a user",
)
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db)):
    user = _get_user_or_404(db, user_id)
    changes = payload.model_dump(exclude_unset=True)
    _check_unique_conflict(
        db,
        changes.get("username"),
        str(changes["email"]) if changes.get("email") else None,
        user_id,
    )
    for field, value in changes.items():
        setattr(user, field, value)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists",
        ) from exc
    logger.info("Updated user id=%s", user.id)
    return user


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a user",
)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = _get_user_or_404(db, user_id)
    db.delete(user)
    db.commit()
    logger.info("Deleted user id=%s", user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)