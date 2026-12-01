from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Comment, Like, Post, Repost
from app.routers.users import get_user, serialize_post
from app.schemas import CommentCreate, CommentOut, LikeCreate, PostCreate, PostOut, RepostCreate

router = APIRouter(prefix="/posts", tags=["posts"])


def get_post(db: Session, post_id: int) -> Post:
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="post not found")
    return post


def serialize_comment(comment: Comment) -> CommentOut:
    return CommentOut(
        id=comment.id,
        post_id=comment.post_id,
        author=comment.author.username,
        body=comment.body,
        created_at=comment.created_at,
    )


@router.post("", response_model=PostOut, status_code=201)
def create_post(payload: PostCreate, db: Session = Depends(get_db)):
    author = get_user(db, payload.username)
    post = Post(author_id=author.id, body=payload.body)
    db.add(post)
    db.commit()
    db.refresh(post)
    return serialize_post(db, post)


@router.get("/{post_id}", response_model=PostOut)
def read_post(post_id: int, db: Session = Depends(get_db)):
    return serialize_post(db, get_post(db, post_id))


@router.post("/{post_id}/comments", response_model=CommentOut, status_code=201)
def create_comment(post_id: int, payload: CommentCreate, db: Session = Depends(get_db)):
    user = get_user(db, payload.username)
    post = get_post(db, post_id)
    comment = Comment(post_id=post.id, author_id=user.id, body=payload.body)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return serialize_comment(comment)


@router.get("/{post_id}/comments", response_model=list[CommentOut])
def list_comments(post_id: int, db: Session = Depends(get_db)):
    get_post(db, post_id)
    comments = db.scalars(
        select(Comment)
        .where(Comment.post_id == post_id)
        .order_by(Comment.created_at.asc(), Comment.id.asc())
    ).all()
    return [serialize_comment(comment) for comment in comments]


@router.delete("/{post_id}/comments/{comment_id}", status_code=204)
def delete_comment(post_id: int, comment_id: int, username: str, db: Session = Depends(get_db)):
    user = get_user(db, username)
    comment = db.scalar(select(Comment).where(Comment.id == comment_id, Comment.post_id == post_id))
    if comment is None:
        raise HTTPException(status_code=404, detail="comment not found")
    if comment.author_id != user.id:
        raise HTTPException(status_code=403, detail="cannot delete this comment")
    db.delete(comment)
    db.commit()


@router.post("/{post_id}/reposts", status_code=201)
def repost_post(post_id: int, payload: RepostCreate, db: Session = Depends(get_db)):
    user = get_user(db, payload.username)
    post = get_post(db, post_id)
    if post.author_id == user.id:
        raise HTTPException(status_code=400, detail="cannot repost your own post")
    db.add(Repost(user_id=user.id, post_id=post.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="already reposted")
    return {"post_id": post.id, "username": user.username}


@router.delete("/{post_id}/reposts", status_code=204)
def unrepost_post(post_id: int, username: str, db: Session = Depends(get_db)):
    user = get_user(db, username)
    repost = db.scalar(select(Repost).where(Repost.user_id == user.id, Repost.post_id == post_id))
    if repost is None:
        raise HTTPException(status_code=404, detail="repost not found")
    db.delete(repost)
    db.commit()


@router.post("/{post_id}/likes", status_code=201)
def like_post(post_id: int, payload: LikeCreate, db: Session = Depends(get_db)):
    user = get_user(db, payload.username)
    post = get_post(db, post_id)
    db.add(Like(user_id=user.id, post_id=post.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="already liked")
    return {"post_id": post.id, "username": user.username}


@router.delete("/{post_id}/likes", status_code=204)
def unlike_post(post_id: int, username: str, db: Session = Depends(get_db)):
    user = get_user(db, username)
    like = db.scalar(select(Like).where(Like.user_id == user.id, Like.post_id == post_id))
    if like is None:
        raise HTTPException(status_code=404, detail="like not found")
    db.delete(like)
    db.commit()
