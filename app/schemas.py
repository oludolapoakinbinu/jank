from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{1,32}$")
    display_name: str = Field(default="", max_length=64)
    bio: str = Field(default="", max_length=160)


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    bio: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=160)


class FollowCreate(BaseModel):
    follower: str = Field(pattern=r"^[A-Za-z0-9_]{1,32}$")
    following: str = Field(pattern=r"^[A-Za-z0-9_]{1,32}$")


class PostCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{1,32}$")
    body: str = Field(min_length=1, max_length=280)


class LikeCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{1,32}$")


class RepostCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{1,32}$")


class CommentCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{1,32}$")
    body: str = Field(min_length=1, max_length=280)


class CommentOut(BaseModel):
    id: int
    post_id: int
    author: str
    body: str
    created_at: datetime


class PostOut(BaseModel):
    id: int
    author: str
    body: str
    like_count: int
    comment_count: int
    repost_count: int
    created_at: datetime


class FeedItem(PostOut):
    reposted_by: list[str]


class SearchOut(BaseModel):
    users: list[UserOut]
    posts: list[PostOut]
