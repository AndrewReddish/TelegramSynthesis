from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime


@dataclass
class RawPost:
    post_id: int
    channel: str
    url: str
    date: str  # ISO-8601
    text_html: str
    text_plain: str
    images: list[str] = field(default_factory=list)
    external_links: list[str] = field(default_factory=list)
    is_forwarded: bool = False
    forwarded_from: str | None = None
    views: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> RawPost:
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class PostGroup:
    group_id: str
    posts: list[RawPost]
    combined_text: str
    combined_html: str
    all_images: list[str]
    all_links: list[str]
    date: str
    url: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d["posts"] = [p.to_dict() for p in self.posts]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> PostGroup:
        posts = [RawPost.from_dict(p) for p in d.get("posts", [])]
        return cls(
            group_id=d["group_id"],
            posts=posts,
            combined_text=d["combined_text"],
            combined_html=d["combined_html"],
            all_images=d["all_images"],
            all_links=d["all_links"],
            date=d["date"],
            url=d["url"],
        )


@dataclass
class AnalyzedPost:
    group: PostGroup
    title: str
    topic: str
    summary: str
    retelling: str
    external_resources: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "group": self.group.to_dict(),
            "title": self.title,
            "topic": self.topic,
            "summary": self.summary,
            "retelling": self.retelling,
            "external_resources": self.external_resources,
        }

    @classmethod
    def from_dict(cls, d: dict) -> AnalyzedPost:
        return cls(
            group=PostGroup.from_dict(d["group"]),
            title=d["title"],
            topic=d["topic"],
            summary=d["summary"],
            retelling=d["retelling"],
            external_resources=d.get("external_resources", []),
        )
