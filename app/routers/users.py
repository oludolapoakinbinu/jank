from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Comment, Follow, Like, Post, Repost, User
from app.schemas import FeedItem, FollowCreate, PostOut, ProfileUpdate, UserCreate, UserOut

router = APIRouter(prefix="/users", tags=["users"])


def clean_text(value: str | None) -> str:
    return (value or "").strip()


def get_user(db: Session, username: str) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    return user


def serialize_post(db: Session, post: Post) -> PostOut:
    like_count = db.scalar(select(func.count()).select_from(Like).where(Like.post_id == post.id)) or 0
    comment_count = db.scalar(select(func.count()).select_from(Comment).where(Comment.post_id == post.id)) or 0
    repost_count = db.scalar(select(func.count()).select_from(Repost).where(Repost.post_id == post.id)) or 0
    return PostOut(
        id=post.id,
        author=post.author.username,
        body=post.body,
        like_count=like_count,
        comment_count=comment_count,
        repost_count=repost_count,
        created_at=post.created_at,
    )


@router.post("", response_model=UserOut, status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    user = User(
        username=payload.username,
        display_name=clean_text(payload.display_name),
        bio=clean_text(payload.bio),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="username taken")
    db.refresh(user)
    return user


@router.get("/{username}", response_model=UserOut)
def read_user(username: str, db: Session = Depends(get_db)):
    return get_user(db, username)


@router.patch("/{username}", response_model=UserOut)
def update_profile(username: str, payload: ProfileUpdate, db: Session = Depends(get_db)):
    user = get_user(db, username)
    changes = payload.model_dump(exclude_unset=True)
    if "display_name" in changes:
        user.display_name = clean_text(changes["display_name"])
    if "bio" in changes:
        user.bio = clean_text(changes["bio"])
    db.commit()
    db.refresh(user)
    return user


@router.post("/follows", response_model=FollowCreate, status_code=201)
def follow_user(payload: FollowCreate, db: Session = Depends(get_db)):
    if payload.follower == payload.following:
        raise HTTPException(status_code=400, detail="cannot follow yourself")
    follower = get_user(db, payload.follower)
    following = get_user(db, payload.following)
    db.add(Follow(follower_id=follower.id, following_id=following.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="already following")
    return payload


@router.delete("/follows", status_code=204)
def unfollow_user(follower: str, following: str, db: Session = Depends(get_db)):
    follower_user = get_user(db, follower)
    following_user = get_user(db, following)
    follow = db.scalar(
        select(Follow).where(
            Follow.follower_id == follower_user.id,
            Follow.following_id == following_user.id,
        )
    )
    if follow is None:
        raise HTTPException(status_code=404, detail="follow not found")
    db.delete(follow)
    db.commit()


@router.get("/{username}/feed", response_model=list[FeedItem])
def read_feed(username: str, db: Session = Depends(get_db)):
    user = get_user(db, username)
    following_ids = list(
        db.scalars(select(Follow.following_id).where(Follow.follower_id == user.id)).all()
    )
    circle_ids = following_ids + [user.id]
    authored = db.scalars(select(Post).where(Post.author_id.in_(circle_ids))).all()
    repost_rows = db.execute(
        select(Repost, User.username)
        .join(User, User.id == Repost.user_id)
        .where(Repost.user_id.in_(circle_ids))
        .order_by(Repost.created_at.asc(), Repost.id.asc())
    ).all()
    posts = {post.id: post for post in authored}
    reposted_by: dict[int, list[str]] = {}
    latest_repost = {}
    for repost, name in repost_rows:
        posts[repost.post_id] = repost.post
        reposted_by.setdefault(repost.post_id, []).append(name)
        latest_repost[repost.post_id] = repost.created_at
    circle = set(circle_ids)

    def activity(post: Post):
        times = []
        if post.author_id in circle:
            times.append(post.created_at)
        if post.id in latest_repost:
            times.append(latest_repost[post.id])
        return max(times)

    ordered = sorted(posts.values(), key=lambda post: (activity(post), post.id), reverse=True)
    items = []
    for post in ordered:
        items.append(FeedItem(**serialize_post(db, post).model_dump(), reposted_by=reposted_by.get(post.id, [])))
    return items
