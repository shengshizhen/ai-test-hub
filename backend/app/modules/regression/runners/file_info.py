"""上传文件文件信息（名称、大小、MIME、MD5、Short Hash）。

样例文件目录默认为本模块内置 ``media/``（pictures=图片、video=音频），
可通过配置 ``REGRESSION_MEDIA_DIR`` 覆盖为自定义目录。
"""
from __future__ import annotations

import hashlib
import mimetypes
from dataclasses import asdict, dataclass
from pathlib import Path

from app.config import settings

SHORT_HASH_READ_BYTES = 256 * 1024

MODULE_MEDIA_DIR = Path(__file__).resolve().parent.parent / 'media'

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
AUDIO_EXTENSIONS = {'.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac', '.amr'}

# 扫描上传目录后填充
upload_files_info: list['UploadFileInfo'] = []
upload_files_info_by_name: dict[str, 'UploadFileInfo'] = {}
upload_file_names: list[str] = []


@dataclass
class UploadFileInfo:
    file_name: str
    path: str
    size: int
    mime_type: str
    md5_hash: str
    short_hash: str

    def to_dict(self) -> dict:
        return asdict(self)


def get_media_base() -> Path:
    configured = getattr(settings, 'regression_media_dir', None)
    if configured:
        return Path(configured).resolve()
    return MODULE_MEDIA_DIR


def get_upload_directory(file_format: str = '') -> Path:
    """按文件格式返回本地上传目录：图片 -> pictures，音频 -> video。"""
    normalized_format = (file_format or '').strip()
    if normalized_format == 'audio':
        return get_media_base() / 'video'
    return get_media_base() / 'pictures'


def _calculate_file_md5(file_path: Path) -> tuple[str, str]:
    hasher = hashlib.md5()
    short_hasher = hashlib.md5()
    short_limit = SHORT_HASH_READ_BYTES
    read_for_short = 0

    with file_path.open('rb') as fp:
        while chunk := fp.read(8192):
            hasher.update(chunk)
            if read_for_short < short_limit:
                short_hasher.update(chunk[: short_limit - read_for_short])
                read_for_short += len(chunk)

    return hasher.hexdigest(), short_hasher.hexdigest()


def _get_mime_type(filename: str) -> str:
    mime_type, _ = mimetypes.guess_type(filename)
    return mime_type or 'application/octet-stream'


def get_file_info(file_path: str | Path) -> UploadFileInfo:
    """获取单个文件的元信息。"""
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f'文件不存在: {path}')

    md5_hash, short_hash = _calculate_file_md5(path)
    return UploadFileInfo(
        file_name=path.name,
        path=str(path),
        size=path.stat().st_size,
        mime_type=_get_mime_type(path.name),
        md5_hash=md5_hash,
        short_hash=short_hash,
    )


def load_upload_files_info(*, refresh: bool = False, directory: Path | None = None) -> list[UploadFileInfo]:
    """扫描指定上传目录下所有文件，写入模块变量。"""
    global upload_files_info, upload_files_info_by_name, upload_file_names

    target_dir = directory or get_upload_directory('image')
    if upload_files_info and not refresh:
        return list(upload_files_info)

    target_dir.mkdir(parents=True, exist_ok=True)

    items: list[UploadFileInfo] = []
    by_name: dict[str, UploadFileInfo] = {}

    for path in sorted(target_dir.iterdir()):
        if not path.is_file() or path.name.startswith('.'):
            continue
        info = get_file_info(path)
        items.append(info)
        by_name[info.file_name] = info

    upload_files_info.clear()
    upload_files_info.extend(items)
    upload_files_info_by_name.clear()
    upload_files_info_by_name.update(by_name)
    upload_file_names.clear()
    upload_file_names.extend(info.file_name for info in items)
    return list(upload_files_info)


def _match_file_format(path: Path, file_format: str) -> bool:
    suffix = path.suffix.lower()
    if file_format == 'image':
        return suffix in IMAGE_EXTENSIONS
    if file_format == 'audio':
        return suffix in AUDIO_EXTENSIONS
    return True


def pick_upload_file_by_format(file_format: str = '') -> UploadFileInfo | None:
    normalized_format = (file_format or '').strip()
    target_dir = get_upload_directory(normalized_format)
    files = load_upload_files_info(refresh=True, directory=target_dir)
    if normalized_format:
        files = [item for item in files if _match_file_format(Path(item.path), normalized_format)]
    return files[0] if files else None


def get_upload_file_info(file_name: str) -> UploadFileInfo | None:
    """按文件名称获取已加载的文件信息。"""
    if not upload_files_info_by_name:
        load_upload_files_info()
    return upload_files_info_by_name.get(file_name)
