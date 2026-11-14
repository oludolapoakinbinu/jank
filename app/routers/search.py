from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Post, User
from app.routers.users import serialize_post
from app.schemas import SearchOut, UserOut

router = APIRouter(prefix="/search", tags=["search"])


def like_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@router.get("", response_model=SearchOut)
def search(q: str = Query(min_length=1, max_length=64), db: Session = Depends(get_db)):
    term = q.strip()
    if not term:
        raise HTTPException(status_code=400, detail="query required")
    pattern = like_pattern(term)
    users = db.scalars(
        select(User)
        .where(
            or_(
                User.username.ilike(pattern, escape="\\"),
                User.display_name.ilike(pattern, escape="\\"),
                User.bio.ilike(pattern, escape="\\"),
            )
        )
        .order_by(User.username.asc())
        .limit(20)
    ).all()
    posts = db.scalars(
        select(Post)
        .join(Post.author)
        .where(
            or_(
                Post.body.ilike(pattern, escape="\\"),
                User.username.ilike(pattern, escape="\\"),
                User.display_name.ilike(pattern, escape="\\"),
            )
        )
        .order_by(Post.created_at.desc())
        .limit(20)
    ).all()
    return SearchOut(
        users=[UserOut.model_validate(user) for user in users],
        posts=[serialize_post(db, post) for post in posts],
    )
