from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal, Optional, Sequence, Union

from ..utils.url import join_url


@dataclass
class Pod:
    """Represents a video or audio podcast.

    Attributes:
        feed_id: Unique identifier for the podcast.
        update_at: Unix timestamp representing the last update time.
        data_dir: Directory where podcast data is stored.
        base_url: Base URL of the podcast.
        uid: User ID of the podcast creator.
        sid: Series ID of the podcast. Use one of uid, sid, or fid.
        fid: Favorite-list ID used for favorite-based feeds.
        title: Title of the podcast.
        description: Description of the podcast.
        cover_art: URL of the cover art.
        author: Author of the podcast.
        link: Link to the original media source.
        category: Category of the podcast.
        subcategories: Subcategories of the podcast.
        explicit: Whether the podcast is explicit ('yes' or 'no').
        lang: Language of the podcast.
        page_size: Number of episodes per page.
        update_period: Frequency of podcast updates (e.g., '12h').
        format: Format of the podcast ('audio' or 'video').
        playlist_sort: Sorting order of the playlist ('asc' or 'desc').
        quality: Quality of the podcast ('low' or 'high').
        opml: Whether the podcast is an OPML podcast.
        keep_last: Deprecated, unused; page_size sets how many episodes are kept.
        private_feed: Whether the podcast is a private feed.
        endorse: Endorsement information ('triple' or a list of strings).
        keyword: Keyword associated with the podcast.
        episodes: List of episode dictionaries (each representing an Episode object).
        xml_url: URL of the podcast's XML file (automatically generated).
    """

    feed_id: str
    base_url: str
    update_at: float = 0  # unix timestamp
    data_dir: Union[Path, str, None] = None
    uid: Optional[int] = None
    sid: Optional[int] = None
    fid: Optional[int] = None
    playlist_type: Literal["season", "series"] = None
    title: Optional[str] = None
    description: Optional[str] = None
    cover_art: Optional[str] = None
    author: Optional[str] = None
    link: Optional[str] = None
    category: Optional[str] = None
    subcategories: Optional[Sequence[str]] = None
    explicit: Optional[Literal["yes", "no"]] = None
    lang: Optional[str] = None
    page_size: int = 10
    update_period: str = "12h"
    format: Literal["audio", "video"] = "audio"
    playlist_sort: Literal["asc", "desc"] = "asc"
    quality: Literal["low", "high"] = "low"
    opml: Optional[bool] = None
    keep_last: int = 10
    private_feed: bool = True
    endorse: Union[Literal["triple"], Sequence[str], None] = None
    keyword: Optional[str] = None
    episodes: Sequence[dict] = None
    xml_url: Optional[str] = field(default=None, init=False)

    @classmethod
    def from_dict(cls, data: dict):
        if not data.get("base_url"):
            raise ValueError("Pod base_url is required.")

        # Create a new instance without calling __post_init__
        obj = cls.__new__(cls)
        for field_name, field_type in cls.__annotations__.items():
            value = data.get(field_name, None)
            if isinstance(value, str) and "Path" in str(field_type):
                value = Path(value)
            setattr(obj, field_name, value)
        if obj.xml_url is None:
            obj.xml_url = obj._build_xml_url()
        return obj

    def __post_init__(self):
        if not self.base_url:
            raise ValueError("Pod base_url is required.")

        self.xml_url = self._build_xml_url()
        if self.data_dir is not None:
            self.data_dir = Path(self.data_dir)

    def _build_xml_url(self) -> str:
        feed_name = self.feed_id.replace("feed.", "", 1)
        return join_url(self.base_url, f"{feed_name}.xml")

    def to_dict(self) -> dict:
        data = asdict(self)
        data["data_dir"] = str(self.data_dir) if self.data_dir is not None else None
        return data

    def update(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)
