import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import col, func, select

from app.api.deps import CurrentUser, SessionDep
from app.models import (
    Item,
    ItemPublic,
    ItemTagsUpdate,
    Message,
    Tag,
    TagCreate,
    TagPublic,
    TagsPublic,
)

router = APIRouter(tags=["tags"])


@router.get("/tags/", response_model=TagsPublic)
def read_tags(
    session: SessionDep, current_user: CurrentUser, skip: int = 0, limit: int = 100
) -> Any:
    """
    Retrieve the current user's tags.
    """
    count = session.exec(
        select(func.count()).select_from(Tag).where(Tag.owner_id == current_user.id)
    ).one()
    tags = session.exec(
        select(Tag)
        .where(Tag.owner_id == current_user.id)
        .order_by(col(Tag.name))
        .offset(skip)
        .limit(limit)
    ).all()
    return TagsPublic(data=[TagPublic.model_validate(tag) for tag in tags], count=count)


@router.post("/tags/", response_model=TagPublic)
def create_tag(
    *, session: SessionDep, current_user: CurrentUser, tag_in: TagCreate
) -> Any:
    """
    Create a tag. Names are unique for each user.
    """
    existing = session.exec(
        select(Tag).where(Tag.owner_id == current_user.id, Tag.name == tag_in.name)
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="You already have this tag")
    tag = Tag.model_validate(tag_in, update={"owner_id": current_user.id})
    session.add(tag)
    session.commit()
    session.refresh(tag)
    return tag


@router.delete("/tags/{id}")
def delete_tag(
    session: SessionDep, current_user: CurrentUser, id: uuid.UUID
) -> Message:
    """
    Delete a tag. Items keep everything else; the tag is just removed from them.
    """
    tag = session.get(Tag, id)
    if not tag or tag.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Tag not found")
    session.delete(tag)
    session.commit()
    return Message(message="Tag deleted successfully")


@router.put("/items/{id}/tags", response_model=ItemPublic)
def set_item_tags(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    id: uuid.UUID,
    tags_in: ItemTagsUpdate,
) -> Any:
    """
    Set an item's tags, replacing the ones it has. Only the item's owner's tags can be used.
    """
    item = session.get(Item, id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    if not current_user.is_superuser and (item.owner_id != current_user.id):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    wanted = set(tags_in.tag_ids)
    tags = (
        session.exec(
            select(Tag).where(col(Tag.id).in_(wanted), Tag.owner_id == item.owner_id)
        ).all()
        if wanted
        else []
    )
    if len(tags) != len(wanted):
        raise HTTPException(status_code=404, detail="Tag not found")
    item.tags = list(tags)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item
